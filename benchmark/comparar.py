"""Banco de pruebas, capa 2: qué método de imputación acierta más con series reales.

Uso (desde la raíz del proyecto):
    python benchmark/comparar.py                    # todo, 30 repeticiones por escenario
    python benchmark/comparar.py --repeticiones 5   # prueba rápida
    python benchmark/comparar.py --sin-rivales      # solo los métodos de la herramienta (sin statsmodels)

Con las series de Eurostat (benchmark/datos, ver descargar_eurostat.py): la explicada es el comercio minorista y las
explicativas, la producción industrial, el paro, los precios y la confianza del consumidor. Como la serie está completa,
se le quitan datos a propósito siguiendo varios patrones (los escenarios), se imputa con cada método y se compara lo
imputado con el valor real. Los escenarios al azar se repiten con semillas distintas; los tramos fijos, una vez.

Métodos: los 17 de la herramienta, llamados con `imputar()` (exactamente igual que la app, con sus parámetros por
defecto), y dos rivales externos de referencia para series temporales: el filtro de Kalman con un modelo estructural
(tendencia + estacionalidad, el equivalente de `imputeTS::na_kalman` de R), sin y con las explicativas.

Guarda en benchmark/resultados/:
- detalle.csv: una fila por escenario, repetición y método;
- resumen.csv: por escenario y método, el error medio, la posición media en el ranking y cuántas veces gana.
"""
import argparse
import csv
import os
import sys
import time
import warnings

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from senales.imputacion import METODOS, imputar  # noqa: E402
from senales.imputacion.metricas import d_r_de_willmott, mae, razon_varianzas, rmse  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(CARPETA, "datos", "eurostat_es_mensual.csv")
RESULTADOS = os.path.join(CARPETA, "resultados")
EXPLICADA = "comercio_minorista"
PERIODO = 12
MARGEN = 12          # los escenarios al azar no tocan el primer ni el último año (los extremos tienen su escenario)
PROPORCION = 0.10    # en los escenarios de puntos sueltos, qué parte de la serie se quita


# ---------------------------------------------------------------- datos

def cargar():
    with open(DATOS, encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    fechas = [fila["fecha"] for fila in filas]
    series = {c: np.array([float(fila[c]) for fila in filas]) for c in filas[0] if c != "fecha"}
    return fechas, series


def indice(fechas, fecha):
    return fechas.index(fecha)


# ---------------------------------------------------------------- escenarios: qué se quita
# Cada uno devuelve los tramos quitados [(desde, hasta), ...]. Los puntos sueltos son tramos de un solo punto.

def _puntos(rng, n, pesos=None):
    candidatos = np.arange(MARGEN, n - MARGEN)
    p = None if pesos is None else pesos[candidatos] / pesos[candidatos].sum()
    elegidos = np.sort(rng.choice(candidatos, size=int(round(PROPORCION * n)), replace=False, p=p))
    return [(int(i), int(i)) for i in elegidos]


def _bloque(largo):
    def escenario(rng, series, fechas):
        n = len(fechas)
        desde = int(rng.integers(MARGEN, n - MARGEN - largo + 1))
        return [(desde, desde + largo - 1)]
    return escenario


def _fijo(desde, hasta):
    def escenario(rng, series, fechas):
        return [(indice(fechas, desde), indice(fechas, hasta))]
    return escenario


def _estandarizar(x):
    return (x - x.mean()) / x.std()


ESCENARIOS = {
    # nombre: (función, ¿al azar?, explicación)
    "puntos_al_azar": (lambda rng, s, f: _puntos(rng, len(f)), True,
                       "MCAR: un 10 % de meses sueltos, al azar"),
    "puntos_mar_paro": (lambda rng, s, f: _puntos(rng, len(f), np.exp(1.5 * _estandarizar(s["paro"]))), True,
                        "MAR: un 10 % de meses sueltos, más probable cuando el paro es alto"),
    "puntos_mnar_bajos": (lambda rng, s, f: _puntos(rng, len(f), np.exp(-1.5 * _estandarizar(s[EXPLICADA]))), True,
                          "MNAR: un 10 % de meses sueltos, más probable cuando el propio comercio está bajo"),
    "bloque_3": (_bloque(3), True, "un bloque de 3 meses seguidos, en un sitio al azar"),
    "bloque_6": (_bloque(6), True, "un bloque de 6 meses seguidos, en un sitio al azar"),
    "bloque_12": (_bloque(12), True, "un bloque de 12 meses seguidos, en un sitio al azar"),
    "crisis_2008": (_fijo("2008-09", "2009-08"), False, "los 12 meses tras la caída de Lehman Brothers"),
    "confinamiento_2020": (_fijo("2020-03", "2020-08"), False, "de marzo a agosto de 2020"),
    "ultimos_6_meses": (_fijo("2024-07", "2024-12"), False, "el final de la serie (como un nowcasting)"),
}


# ---------------------------------------------------------------- métodos

def pedidos_de_la_herramienta(semilla):
    """Todos los métodos de la herramienta, con sus parámetros por defecto. La media estacional necesita el periodo; los
    aleatorios cambian de semilla en cada repetición."""
    pedidos = []
    for metodo in METODOS:
        parametros = {}
        if metodo == "media_estacional":
            parametros = {"periodo": PERIODO}
        elif metodo in ("regresion_estocastica", "imputacion_multiple"):
            parametros = {"semilla": semilla}
        pedidos.append({"metodo": metodo, "parametros": parametros})
    return pedidos


def _kalman(y, exog=None):
    """Filtro y suavizado de Kalman con un modelo estructural: tendencia lineal local + estacionalidad de 12 meses
    (+ las explicativas como regresoras). Lo imputado es la estimación suavizada de la serie en cada hueco."""
    import statsmodels.api as sm
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modelo = sm.tsa.UnobservedComponents(y, level="local linear trend", seasonal=PERIODO, exog=exog)
        ajuste = modelo.fit(disp=False, maxiter=300)
    return ajuste.smoother_results.smoothed_forecasts[0]


RIVALES = {
    "kalman": ("Kalman estructural (externo)", lambda y, X: _kalman(y)),
    "kalman_explicativas": ("Kalman estructural con explicativas (externo)", lambda y, X: _kalman(y, X)),
}


# ---------------------------------------------------------------- una repetición

def _metricas(real, imputado, conocidos):
    error = rmse(real, imputado)
    return {"rmse": error, "rmse_est": error / float(np.std(conocidos)), "mae": mae(real, imputado),
            "d_r": d_r_de_willmott(real, imputado), "razon_var": razon_varianzas(real, imputado)}


def una_repeticion(series, tramos, semilla, con_rivales):
    y = series[EXPLICADA]
    explicativas = [series[c] for c in series if c != EXPLICADA]
    quitado = np.zeros(len(y), dtype=bool)
    for desde, hasta in tramos:
        quitado[desde:hasta + 1] = True
    real, conocidos = y[quitado], y[~quitado]
    filas = []

    salida = imputar(list(y), tramos, [list(x) for x in explicativas], pedidos_de_la_herramienta(semilla))
    for r in salida["resultados"]:
        fila = {"metodo": r["metodo"], "nombre": r["nombre"], "origen": "herramienta", "error": r["error"]}
        if not r["error"]:
            imputado = np.array([np.nan if v is None else v for v in r["imputado"]])[quitado]
            fila["sin_imputar"] = int(np.isnan(imputado).sum())
            fila["cobertura_95"] = r["metricas"]["cobertura"]
            if not fila["sin_imputar"]:
                fila.update(_metricas(real, imputado, conocidos))
        filas.append(fila)

    if con_rivales:
        y_con_huecos = np.where(quitado, np.nan, y)
        X = np.column_stack(explicativas)
        for metodo, (nombre, funcion) in RIVALES.items():
            fila = {"metodo": metodo, "nombre": nombre, "origen": "externo", "error": None, "sin_imputar": 0}
            try:
                fila.update(_metricas(real, funcion(y_con_huecos, X)[quitado], conocidos))
            except Exception as error:                       # un ajuste que no converge no para el banco de pruebas
                fila["error"] = str(error)
            filas.append(fila)
    return filas


# ---------------------------------------------------------------- resumen

def resumir(detalle):
    """Por escenario y método: error medio, posición media en el ranking de cada repetición y % de victorias. Un método
    que deja algún hueco sin imputar (p. ej. el siguiente valor al final de la serie) no entra en el ranking de esa
    repetición; se cuenta en 'completo_%'."""
    resumen = []
    for escenario in dict.fromkeys(f["escenario"] for f in detalle):
        del_escenario = [f for f in detalle if f["escenario"] == escenario]
        repeticiones = sorted({f["repeticion"] for f in del_escenario})
        posiciones, victorias = {}, {}
        for rep in repeticiones:
            validas = [f for f in del_escenario if f["repeticion"] == rep and f.get("rmse") is not None]
            orden = sorted(validas, key=lambda f: f["rmse"])
            for posicion, f in enumerate(orden, 1):
                posiciones.setdefault(f["metodo"], []).append(posicion)
            if orden:
                victorias[orden[0]["metodo"]] = victorias.get(orden[0]["metodo"], 0) + 1
        for metodo in dict.fromkeys(f["metodo"] for f in del_escenario):
            filas = [f for f in del_escenario if f["metodo"] == metodo]
            validas = [f for f in filas if f.get("rmse") is not None]

            def media(clave):
                valores = [f[clave] for f in validas if f.get(clave) is not None]
                return float(np.mean(valores)) if valores else None
            resumen.append({
                "escenario": escenario, "metodo": metodo, "nombre": filas[0]["nombre"], "origen": filas[0]["origen"],
                "repeticiones": len(repeticiones), "completo_%": 100 * len(validas) / len(filas),
                "rmse": media("rmse"), "rmse_est": media("rmse_est"), "mae": media("mae"), "d_r": media("d_r"),
                "razon_var": media("razon_var"), "cobertura_95": media("cobertura_95"),
                "posicion_media": float(np.mean(posiciones[metodo])) if metodo in posiciones else None,
                "gana_%": 100 * victorias.get(metodo, 0) / len(repeticiones),
            })
    return resumen


def guardar(nombre, filas):
    os.makedirs(RESULTADOS, exist_ok=True)
    columnas = list(dict.fromkeys(clave for fila in filas for clave in fila))
    with open(os.path.join(RESULTADOS, nombre), "w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=columnas)
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in fila.items()})


def imprimir(resumen):
    for escenario, (_, _, explicacion) in ESCENARIOS.items():
        filas = sorted((f for f in resumen if f["escenario"] == escenario and f["rmse"] is not None),
                       key=lambda f: f["posicion_media"])
        if not filas:
            continue
        print(f"\n== {escenario}: {explicacion} ({filas[0]['repeticiones']} repeticiones)")
        print(f"   {'método':48s} {'RMSE':>7s} {'RMSE est':>8s} {'posición':>8s} {'gana':>6s} {'var':>5s}")
        for f in filas:
            var = "" if f["razon_var"] is None else f"{f['razon_var']:.2f}"
            aviso = "" if f["completo_%"] == 100 else f"  (completo en el {f['completo_%']:.0f} %)"
            print(f"   {f['nombre'][:48]:48s} {f['rmse']:7.2f} {f['rmse_est']:8.3f} {f['posicion_media']:8.1f} "
                  f"{f['gana_%']:5.0f}% {var:>5s}{aviso}")


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--repeticiones", type=int, default=30)
    argumentos.add_argument("--sin-rivales", action="store_true")
    argumentos.add_argument("--escenarios", nargs="*", choices=list(ESCENARIOS), default=list(ESCENARIOS))
    opciones = argumentos.parse_args()

    fechas, series = cargar()
    detalle = []
    inicio = time.time()
    for escenario in opciones.escenarios:
        funcion, al_azar, _ = ESCENARIOS[escenario]
        repeticiones = opciones.repeticiones if al_azar else 1
        for rep in range(repeticiones):
            rng = np.random.default_rng([2026, rep])          # misma semilla = mismos huecos en cada ejecución
            tramos = funcion(rng, series, fechas)
            for fila in una_repeticion(series, tramos, rep, not opciones.sin_rivales):
                detalle.append({"escenario": escenario, "repeticion": rep,
                                "quitados": ";".join(f"{fechas[a]}..{fechas[b]}" for a, b in tramos), **fila})
        print(f"{escenario:22s} {repeticiones:3d} repeticiones  ({time.time() - inicio:5.0f} s)", flush=True)

    resumen = resumir(detalle)
    guardar("detalle.csv", detalle)
    guardar("resumen.csv", resumen)
    imprimir(resumen)
    print(f"\nGuardado en {RESULTADOS}")


if __name__ == "__main__":
    main()
