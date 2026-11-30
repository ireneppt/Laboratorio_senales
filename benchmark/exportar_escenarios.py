"""Prepara la comprobación por escenarios: los mismos huecos que el banco de pruebas, para imputarlos también en MATLAB
(comprobacion/comprobar_escenarios.m) y en R (comprobacion/comprobar_escenarios.R) y comparar el RMSE de cada método.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas porque usa PyGrinder):
    C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py
    C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py --repeticiones 2 --paises ES   # más rápido
    C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py --conjunto anual --repeticiones 2   # conjunto ampliado

Para cada serie de Eurostat (6 países x 3 explicadas), cada escenario (los 9 propios y los 5 de PyGrinder) y cada
repetición (5 en los escenarios al azar, 1 en los fijos) escribe en benchmark/comprobacion/escenarios/:
- casos.csv: un caso por fila (caso, pais, explicada, escenario, repeticion, periodo, huecos);
- entrada.csv: para cada caso y cada punto, el dato real, el dato con los huecos y las explicativas (x1, x2...);
- programa.csv: para cada caso y cada punto quitado, el dato real y lo que imputa cada método de la herramienta.
Con --conjunto (los de conjuntos.py), una muestra fija de --max-series series y sus escenarios, en
comprobacion/escenarios_<conjunto>/. El periodo de las series anuales se escribe como 1 (sin estacionalidad).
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
import conjuntos  # noqa: E402

SALIDA = os.path.join(CARPETA, "comprobacion", "escenarios")
PERIODO = 12


def _texto(v):
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else repr(round(float(v), 6))


def un_caso(pais, explicada, escenario, rep, conjunto="mensual"):
    """Los huecos de un caso (los mismos que en comparar.py) y lo que imputa la herramienta."""
    from senales.imputacion import imputar
    periodo = PERIODO
    if conjunto == "mensual":
        fechas, series = comparar.cargar(pais)
    else:
        fechas, todas = conjuntos.cargar(conjunto, pais)
        series = {explicada: todas[explicada],
                  **{c: todas[c] for c in conjuntos.explicativas_de(conjunto, todas, explicada)}}
        periodo = conjuntos.CONFIG[conjunto]["periodo"]
    funcion = comparar.escenarios_de(conjunto)[escenario][0]
    tramos = funcion(np.random.default_rng([2026, rep]), series, fechas, explicada)
    y = series[explicada]
    nombres_x = [c for c in series if c != explicada]
    quitado = np.zeros(len(y), dtype=bool)
    for a, b in tramos:
        quitado[a:b + 1] = True
    quitado &= ~np.isnan(y)
    salida = imputar([None if np.isnan(v) else float(v) for v in y], tramos,
                     [[None if np.isnan(v) else float(v) for v in series[c]] for c in nombres_x],
                     comparar.pedidos_de_la_herramienta(rep, periodo))
    imputados = {}
    for r in salida["resultados"]:
        imputados[r["metodo"]] = (np.full(len(y), np.nan) if r["error"] else
                                  np.array([np.nan if v is None else v for v in r["imputado"]], dtype=float))
    return (pais, explicada, escenario, rep, fechas, y, quitado, [series[c] for c in nombres_x], imputados,
            periodo or 1)


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--paises", nargs="*", default=comparar.PAISES)
    argumentos.add_argument("--explicadas", nargs="*", default=comparar.EXPLICADAS)
    argumentos.add_argument("--repeticiones", type=int, default=5)
    argumentos.add_argument("--conjunto", default="mensual", choices=["mensual", *conjuntos.CONFIG])
    argumentos.add_argument("--max-series", type=int, default=20, help="con --conjunto: cuántas series (muestra fija)")
    argumentos.add_argument("--trabajos", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    opciones = argumentos.parse_args()

    catalogo = comparar.escenarios_de(opciones.conjunto)
    if opciones.conjunto == "mensual":
        escenarios = comparar.PROPIOS + list(comparar.rivales.ESCENARIOS_PYGRINDER)
        pares = [(p, e) for p in opciones.paises for e in opciones.explicadas]
    else:
        escenarios = list(catalogo)
        todos = [(u, e) for u in conjuntos.unidades(opciones.conjunto)
                 for e in conjuntos.explicadas(opciones.conjunto, u)]
        elegidos = np.random.default_rng(2026).permutation(len(todos))[:opciones.max_series]
        pares = [todos[i] for i in sorted(elegidos)]
    tareas = [(p, e, esc, rep, opciones.conjunto) for p, e in pares for esc in escenarios
              for rep in range(opciones.repeticiones if catalogo[esc][1] else 1)]
    print(f"{len(tareas)} casos en {opciones.trabajos} procesos", flush=True)
    resultados = []
    with ProcessPoolExecutor(max_workers=opciones.trabajos) as procesos:
        futuros = [procesos.submit(un_caso, *t) for t in tareas]
        for hechos, futuro in enumerate(as_completed(futuros), 1):
            resultados.append(futuro.result())
            if hechos % max(1, len(tareas) // 10) == 0:
                print(f"   {hechos} / {len(tareas)}", flush=True)
    orden = {t[:4]: i for i, t in enumerate(tareas)}
    resultados.sort(key=lambda r: orden[r[:4]])
    resultados = [r for r in resultados if r[6].any()]          # casos en los que el escenario no quitó nada

    salida = SALIDA if opciones.conjunto == "mensual" else f"{SALIDA}_{opciones.conjunto}"
    os.makedirs(salida, exist_ok=True)
    ancho = max(len(r[7]) for r in resultados)
    metodos = list(resultados[0][8])
    with open(os.path.join(salida, "casos.csv"), "w", newline="", encoding="utf-8") as fc, \
            open(os.path.join(salida, "entrada.csv"), "w", newline="", encoding="utf-8") as fe, \
            open(os.path.join(salida, "programa.csv"), "w", newline="", encoding="utf-8") as fp:
        wc, we, wp = csv.writer(fc), csv.writer(fe), csv.writer(fp)
        wc.writerow(["caso", "pais", "explicada", "escenario", "repeticion", "periodo", "huecos"])
        we.writerow(["caso", "t", "fecha", "original", "con_huecos", *(f"x{k + 1}" for k in range(ancho))])
        wp.writerow(["caso", "t", "original", *metodos])
        for caso, (pais, explicada, escenario, rep, fechas, y, quitado, X, imputados, periodo) in enumerate(resultados, 1):
            X = X + [np.full(len(y), np.nan)] * (ancho - len(X))   # todas las filas con las mismas columnas
            wc.writerow([caso, pais, explicada, escenario, rep, periodo, int(quitado.sum())])
            con_huecos = np.where(quitado, np.nan, y)
            for t in range(len(y)):
                we.writerow([caso, t + 1, fechas[t], _texto(y[t]), _texto(con_huecos[t]), *(_texto(x[t]) for x in X)])
                if quitado[t]:
                    wp.writerow([caso, t + 1, _texto(y[t]), *(_texto(imputados[m][t]) for m in metodos)])
    print(f"{len(resultados)} casos guardados en {salida}")


if __name__ == "__main__":
    main()
