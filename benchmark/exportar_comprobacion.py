"""Prepara los archivos para comprobar a mano (en MATLAB, R...) lo que imputa la herramienta.

Uso (desde la raíz del proyecto):  python benchmark/exportar_comprobacion.py

Para cada caso escribe en benchmark/comprobacion/:
- <caso>_entrada.csv: fecha, original (el dato real), con_huecos (vacío donde se ha quitado) y las explicativas.
  Esto es lo que se usa para imputar a mano, sin mirar lo del programa.
- <caso>_programa.csv: fecha, original, con_huecos y una columna por método con lo que imputa la herramienta.
- <caso>_programa_aleatorios.csv: para los dos métodos aleatorios (regresión estocástica e imputación múltiple),
  200 extracciones de cada hueco (fecha, metodo, extraccion, valor), para comparar su distribución con la de R.
- <caso>_kalman.csv: fecha, original, con_huecos y lo que imputa el Kalman de statsmodels (el rival del banco de
  pruebas, sin explicativas), para compararlo con imputeTS::na_kalman de R (comprobar_kalman.R).

Los casos son fijos, siempre los mismos huecos: unos meses sueltos, un bloque de 6 meses y la crisis de 2008.
"""
import csv
import os
import sys

import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(CARPETA))
sys.path.insert(0, CARPETA)

from comparar import _kalman, cargar, pedidos_de_la_herramienta  # noqa: E402

from senales.imputacion import con_explicativas, imputar, multiple  # noqa: E402
from senales.imputacion.preparar import preparar  # noqa: E402

SALIDA = os.path.join(CARPETA, "comprobacion")
PAIS, EXPLICADA = "ES", "comercio_minorista"
EXTRACCIONES = 200     # de los métodos aleatorios, para comparar su distribución (no punto a punto)

CASOS = {
    "meses_sueltos": ["2006-03", "2007-11", "2009-06", "2011-01", "2012-08", "2014-04", "2015-12", "2017-07",
                      "2019-02", "2020-10", "2022-05", "2023-09"],
    "bloque_6": [("2016-09", "2017-02")],
    "crisis_2008": [("2008-09", "2009-08")],
}


def _texto(v):
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else repr(round(float(v), 4))


def main():
    os.makedirs(SALIDA, exist_ok=True)
    fechas, series = cargar(PAIS)
    y = series[EXPLICADA]
    nombres_x = [c for c in series if c != EXPLICADA]
    indice = fechas.index
    for caso, huecos in CASOS.items():
        tramos = [(indice(h), indice(h)) if isinstance(h, str) else (indice(h[0]), indice(h[1]))
                  for h in huecos]
        quitado = np.zeros(len(y), dtype=bool)
        for a, b in tramos:
            quitado[a:b + 1] = True
        con_huecos = np.where(quitado, np.nan, y)

        with open(os.path.join(SALIDA, f"{caso}_entrada.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fecha", "original", "con_huecos", *nombres_x])
            for i, fecha in enumerate(fechas):
                w.writerow([fecha, _texto(y[i]), _texto(con_huecos[i]), *(_texto(series[c][i]) for c in nombres_x)])

        salida = imputar(list(y), tramos, [list(series[c]) for c in nombres_x], pedidos_de_la_herramienta(42))
        metodos = [r for r in salida["resultados"] if not r["error"]]
        with open(os.path.join(SALIDA, f"{caso}_programa.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fecha", "original", "con_huecos", *(r["metodo"] for r in metodos)])
            for i, fecha in enumerate(fechas):
                w.writerow([fecha, _texto(y[i]), _texto(con_huecos[i]), *(_texto(r["imputado"][i]) for r in metodos)])

        # los aleatorios: muchas extracciones con semillas distintas (la imputación múltiple, en tandas de 50)
        p = preparar(list(y), tramos, [list(series[c]) for c in nombres_x])
        huecos_i = np.flatnonzero(quitado)
        extracciones = {
            "regresion_estocastica": [con_explicativas.regresion_estocastica(p, {"semilla": s})[0] for s in range(EXTRACCIONES)],
            "imputacion_multiple": [m for s in range(EXTRACCIONES // 50)
                                    for m in multiple.imputacion_multiple(p, {"n": 50, "iteraciones": 100, "semilla": s})[2]],
        }
        with open(os.path.join(SALIDA, f"{caso}_programa_aleatorios.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fecha", "metodo", "extraccion", "valor"])
            for metodo, series_completadas in extracciones.items():
                for k, completa in enumerate(series_completadas, 1):
                    for i in huecos_i:
                        w.writerow([fechas[i], metodo, k, _texto(completa[i])])

        # el Kalman de statsmodels (tendencia lineal local + estacionalidad de 12 meses), el rival del banco de pruebas
        kalman = _kalman(con_huecos)
        with open(os.path.join(SALIDA, f"{caso}_kalman.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fecha", "original", "con_huecos", "statsmodels"])
            for i, fecha in enumerate(fechas):
                w.writerow([fecha, _texto(y[i]), _texto(con_huecos[i]), _texto(kalman[i])])
        print(f"{caso:14s} {int(quitado.sum()):3d} meses quitados")
    print(f"Guardado en {SALIDA}")


if __name__ == "__main__":
    main()
