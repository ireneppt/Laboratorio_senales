"""Prepara la comprobación por escenarios: los mismos huecos que el banco de pruebas, para imputarlos también en MATLAB
(comprobacion/comprobar_escenarios.m) y en R (comprobacion/comprobar_escenarios.R) y comparar el RMSE de cada método.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas porque usa PyGrinder):
    C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py
    C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py --repeticiones 2 --paises ES   # más rápido

Para cada serie de Eurostat (6 países x 3 explicadas), cada escenario (los 9 propios y los 5 de PyGrinder) y cada
repetición (5 en los escenarios al azar, 1 en los fijos) escribe en benchmark/comprobacion/escenarios/:
- casos.csv: un caso por fila (caso, pais, explicada, escenario, repeticion, periodo, huecos);
- entrada.csv: para cada caso y cada punto, el dato real, el dato con los huecos y las 4 explicativas (x1..x4);
- programa.csv: para cada caso y cada punto quitado, el dato real y lo que imputa cada método de la herramienta.
"""
import argparse
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(CARPETA))
sys.path.insert(0, CARPETA)

import comparar  # noqa: E402

SALIDA = os.path.join(CARPETA, "comprobacion", "escenarios")
PERIODO = 12


def _texto(v):
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else repr(round(float(v), 6))


def un_caso(pais, explicada, escenario, rep):
    """Los huecos de un caso (los mismos que en comparar.py) y lo que imputa la herramienta."""
    from senales.imputacion import imputar
    fechas, series = comparar.cargar(pais)
    funcion = comparar.ESCENARIOS[escenario][0]
    tramos = funcion(np.random.default_rng([2026, rep]), series, fechas, explicada)
    y = series[explicada]
    nombres_x = [c for c in series if c != explicada]
    quitado = np.zeros(len(y), dtype=bool)
    for a, b in tramos:
        quitado[a:b + 1] = True
    quitado &= ~np.isnan(y)
    salida = imputar([None if np.isnan(v) else float(v) for v in y], tramos,
                     [[None if np.isnan(v) else float(v) for v in series[c]] for c in nombres_x],
                     comparar.pedidos_de_la_herramienta(rep))
    imputados = {}
    for r in salida["resultados"]:
        imputados[r["metodo"]] = (np.full(len(y), np.nan) if r["error"] else
                                  np.array([np.nan if v is None else v for v in r["imputado"]], dtype=float))
    return pais, explicada, escenario, rep, fechas, y, quitado, [series[c] for c in nombres_x], imputados


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--paises", nargs="*", default=comparar.PAISES)
    argumentos.add_argument("--explicadas", nargs="*", default=comparar.EXPLICADAS)
    argumentos.add_argument("--repeticiones", type=int, default=5)
    argumentos.add_argument("--trabajos", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    opciones = argumentos.parse_args()

    escenarios = comparar.PROPIOS + list(comparar.rivales.ESCENARIOS_PYGRINDER)
    tareas = [(p, e, esc, rep) for p in opciones.paises for e in opciones.explicadas for esc in escenarios
              for rep in range(opciones.repeticiones if comparar.ESCENARIOS[esc][1] else 1)]
    print(f"{len(tareas)} casos en {opciones.trabajos} procesos", flush=True)
    resultados = []
    with ProcessPoolExecutor(max_workers=opciones.trabajos) as procesos:
        futuros = [procesos.submit(un_caso, *t) for t in tareas]
        for hechos, futuro in enumerate(as_completed(futuros), 1):
            resultados.append(futuro.result())
            if hechos % max(1, len(tareas) // 10) == 0:
                print(f"   {hechos} / {len(tareas)}", flush=True)
    orden = {t: i for i, t in enumerate(tareas)}
    resultados.sort(key=lambda r: orden[r[:4]])

    os.makedirs(SALIDA, exist_ok=True)
    metodos = list(resultados[0][8])
    with open(os.path.join(SALIDA, "casos.csv"), "w", newline="", encoding="utf-8") as fc, \
            open(os.path.join(SALIDA, "entrada.csv"), "w", newline="", encoding="utf-8") as fe, \
            open(os.path.join(SALIDA, "programa.csv"), "w", newline="", encoding="utf-8") as fp:
        wc, we, wp = csv.writer(fc), csv.writer(fe), csv.writer(fp)
        wc.writerow(["caso", "pais", "explicada", "escenario", "repeticion", "periodo", "huecos"])
        we.writerow(["caso", "t", "fecha", "original", "con_huecos", "x1", "x2", "x3", "x4"])
        wp.writerow(["caso", "t", "original", *metodos])
        for caso, (pais, explicada, escenario, rep, fechas, y, quitado, X, imputados) in enumerate(resultados, 1):
            wc.writerow([caso, pais, explicada, escenario, rep, PERIODO, int(quitado.sum())])
            con_huecos = np.where(quitado, np.nan, y)
            for t in range(len(y)):
                we.writerow([caso, t + 1, fechas[t], _texto(y[t]), _texto(con_huecos[t]), *(_texto(x[t]) for x in X)])
                if quitado[t]:
                    wp.writerow([caso, t + 1, _texto(y[t]), *(_texto(imputados[m][t]) for m in metodos)])
    print(f"{len(resultados)} casos guardados en {SALIDA}")


if __name__ == "__main__":
    main()
