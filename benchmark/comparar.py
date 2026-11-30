"""Banco de pruebas, capa 2: qué método de imputación acierta más con series reales.

Uso (desde la raíz del proyecto):
    python benchmark/comparar.py                                  # España, comercio minorista, 30 repeticiones
    python benchmark/comparar.py --todo                           # 6 países x 3 explicadas, 20 repeticiones
    python benchmark/comparar.py --paises ES FR --explicadas paro --repeticiones 10
    python benchmark/comparar.py --sin-rivales                    # solo la herramienta (sin statsmodels)
    C:bScriptspython.exe benchmark/comparar.py --todo --pygrinder --rivales kalman hyperimpute --etiqueta hyperimpute

Con las series de Eurostat (benchmark/datos, ver descargar_eurostat.py). Para cada país y explicada, las demás series
del país son las explicativas. Como las series están (casi) completas, se les quitan datos a propósito siguiendo varios
patrones (los escenarios), se imputa con cada método y se compara lo imputado con el valor real. Solo se quitan datos
que existen (p. ej. el paro de Alemania empieza en 2007). Los escenarios al azar se repiten con semillas distintas; los
tramos fijos, una vez.

Métodos: los 17 de la herramienta, llamados con `imputar()` (exactamente igual que la app, con sus parámetros por
defecto), y dos rivales externos de referencia para series temporales: el filtro de Kalman con un modelo estructural
(tendencia + estacionalidad, el equivalente de `imputeTS::na_kalman` de R), sin y con las explicativas.

Guarda en benchmark/resultados/:
- detalle.csv: una fila por país, explicada, escenario, repetición y método;
- resumen.csv: por país, explicada, escenario y método: error medio, posición media en el ranking y % de victorias;
- resumen_global.csv: lo mismo por escenario y método, juntando todas las series.
"""
import os

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(variable, "1")             # un hilo por proceso: el reparto lo hacen los procesos

import argparse  # noqa: E402
import json  # noqa: E402
import csv  # noqa: E402
import functools  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import warnings  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, as_completed  # noqa: E402

import numpy as np  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from senales.imputacion import METODOS, imputar  # noqa: E402
from senales.imputacion.metricas import d_r_de_willmott, mae, razon_varianzas, rmse  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rivales  # noqa: E402  (las librerías externas solo se cargan al usar sus rivales o escenarios)
import conjuntos  # noqa: E402  (los conjuntos ampliados: --conjunto)

CARPETA = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(CARPETA, "datos")
RESULTADOS = os.path.join(CARPETA, "resultados")
PAISES = ["ES", "DE", "FR", "IT", "PT", "NL"]
EXPLICADAS = ["comercio_minorista", "produccion_industrial", "paro"]
PERIODO = 12
MARGEN = 12          # los escenarios al azar no tocan el primer ni el último año (los extremos tienen su escenario)
PROPORCION = 0.10    # en los escenarios de puntos sueltos, qué parte de la serie se quita


# ---------------------------------------------------------------- datos

@functools.lru_cache(maxsize=None)
def cargar(pais):
    with open(os.path.join(DATOS, f"eurostat_{pais.lower()}_mensual.csv"), encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    fechas = [fila["fecha"] for fila in filas]
    series = {c: np.array([float(fila[c]) if fila[c] else np.nan for fila in filas]) for c in filas[0] if c != "fecha"}
    return fechas, series


def _estandarizar(x):
    z = (x - np.nanmean(x)) / np.nanstd(x)
    return np.where(np.isnan(z), 0.0, z)


# ---------------------------------------------------------------- escenarios: qué se quita
# Cada uno recibe (rng, series, fechas, explicada) y devuelve los tramos quitados [(desde, hasta), ...]. Los puntos
# sueltos son tramos de un solo punto.

def _puntos(rng, y, pesos=None):
    n = len(y)
    candidatos = np.array([i for i in range(MARGEN, n - MARGEN) if not np.isnan(y[i])])
    p = None if pesos is None else pesos[candidatos] / pesos[candidatos].sum()
    elegidos = np.sort(rng.choice(candidatos, size=int(round(PROPORCION * n)), replace=False, p=p))
    return [(int(i), int(i)) for i in elegidos]


def _bloque(largo):
    def escenario(rng, series, fechas, explicada):
        y = series[explicada]
        n = len(y)
        inicios = [i for i in range(MARGEN, n - MARGEN - largo + 1) if not np.isnan(y[i:i + largo]).any()]
        desde = int(rng.choice(inicios))
        return [(desde, desde + largo - 1)]
    return escenario


def _fijo(desde, hasta):
    def escenario(rng, series, fechas, explicada):
        return [(fechas.index(desde), fechas.index(hasta))]
    return escenario


def _mar(rng, series, fechas, explicada):
    """Más probable que falte cuando el paro es alto (si la explicada es el paro, cuando la producción es baja)."""
    otra = _estandarizar(series["paro"]) if explicada != "paro" else -_estandarizar(series["produccion_industrial"])
    return _puntos(rng, series[explicada], np.exp(1.5 * otra))


ESCENARIOS = {
    # nombre: (función, ¿al azar?, explicación)
    "puntos_al_azar": (lambda rng, s, f, e: _puntos(rng, s[e]), True, "MCAR: un 10 % de meses sueltos, al azar"),
    "puntos_mar": (_mar, True, "MAR: un 10 % de meses sueltos, más probable cuando el paro es alto"),
    "puntos_mnar_bajos": (lambda rng, s, f, e: _puntos(rng, s[e], np.exp(-1.5 * _estandarizar(s[e]))), True,
                          "MNAR: un 10 % de meses sueltos, más probable cuando la propia serie está baja"),
    "bloque_3": (_bloque(3), True, "un bloque de 3 meses seguidos, en un sitio al azar"),
    "bloque_6": (_bloque(6), True, "un bloque de 6 meses seguidos, en un sitio al azar"),
    "bloque_12": (_bloque(12), True, "un bloque de 12 meses seguidos, en un sitio al azar"),
    "crisis_2008": (_fijo("2008-09", "2009-08"), False, "los 12 meses tras la caída de Lehman Brothers"),
    "confinamiento_2020": (_fijo("2020-03", "2020-08"), False, "de marzo a agosto de 2020"),
    "ultimos_6_meses": (_fijo("2024-07", "2024-12"), False, "el final de la serie (como un nowcasting)"),
}
PROPIOS = list(ESCENARIOS)
ESCENARIOS.update(rivales.ESCENARIOS_PYGRINDER)            # los de PyGrinder: solo con --pygrinder (necesita C:\vb)
GRUPOS = {"puntos sueltos": ["puntos_al_azar", "puntos_mar", "puntos_mnar_bajos"],
          "bloques": ["bloque_3", "bloque_6", "bloque_12"],
          "crisis 2008": ["crisis_2008"], "confinamiento": ["confinamiento_2020"], "final": ["ultimos_6_meses"],
          "PyGrinder": list(rivales.ESCENARIOS_PYGRINDER)}


@functools.lru_cache(maxsize=None)
def escenarios_de(conjunto):
    """Los escenarios de un conjunto ampliado (conjuntos.CONFIG), con los mismos nombres en todas las frecuencias:
    puntos sueltos (MCAR, MAR, MNAR), tres bloques (corto, medio y largo) y los tramos fijos de fechas."""
    if conjunto == "mensual":
        return ESCENARIOS
    c = conjuntos.CONFIG[conjunto]
    margen = c["margen"]

    def puntos(rng, y, pesos=None):
        n = len(y)
        candidatos = np.array([i for i in range(margen, n - margen) if not np.isnan(y[i])])
        cuantos = min(max(1, int(round(PROPORCION * n))), len(candidatos) - 1)
        if cuantos < 1:
            return []
        prob = None if pesos is None else pesos[candidatos] / pesos[candidatos].sum()
        elegidos = np.sort(rng.choice(candidatos, size=cuantos, replace=False, p=prob))
        return [(int(i), int(i)) for i in elegidos]

    def bloque(largo):
        def escenario(rng, series, fechas, explicada):
            y = series[explicada]
            n = len(y)
            inicios = [i for i in range(margen, n - margen - largo + 1) if not np.isnan(y[i:i + largo]).any()]
            if not inicios:
                return []
            desde = int(rng.choice(inicios))
            return [(desde, desde + largo - 1)]
        return escenario

    def fijo(desde, hasta):
        def escenario(rng, series, fechas, explicada):
            if desde not in fechas or hasta not in fechas:
                return []
            return [(fechas.index(desde), fechas.index(hasta))]
        return escenario

    def mar(rng, series, fechas, explicada):
        """Más probable que falte cuando otra variable (el paro o, si no, la primera explicativa) está alta."""
        otras = [v for v in series if v != explicada]
        guia = "paro" if "paro" in otras else otras[0]
        return puntos(rng, series[explicada], np.exp(1.5 * _estandarizar(series[guia])))

    corto, medio, largo = c["bloques"]
    salida = {
        "puntos_al_azar": (lambda rng, s, f, e: puntos(rng, s[e]), True, "MCAR: un 10 % de puntos sueltos, al azar"),
        "puntos_mar": (mar, True, "MAR: un 10 % de puntos sueltos, más probable cuando otra variable está alta"),
        "puntos_mnar_bajos": (lambda rng, s, f, e: puntos(rng, s[e], np.exp(-1.5 * _estandarizar(s[e]))), True,
                              "MNAR: un 10 % de puntos sueltos, más probable cuando la propia serie está baja"),
        "bloque_corto": (bloque(corto), True, f"un bloque de {corto} puntos seguidos"),
        "bloque_medio": (bloque(medio), True, f"un bloque de {medio} puntos seguidos"),
        "bloque_largo": (bloque(largo), True, f"un bloque de {largo} puntos seguidos"),
    }
    for nombre, (desde, hasta) in c["fijos"].items():
        salida[nombre] = (fijo(desde, hasta), False, f"de {desde} a {hasta}")
    return salida


# ---------------------------------------------------------------- métodos

def pedidos_de_la_herramienta(semilla, periodo=PERIODO):
    """Todos los métodos de la herramienta, con sus parámetros por defecto. La media estacional y Kalman reciben el
    periodo de la serie (como en la pantalla); los aleatorios cambian de semilla en cada repetición."""
    pedidos = []
    for metodo in METODOS:
        parametros = {}
        if metodo in ("media_estacional", "kalman", "kalman_explicativas"):
            parametros = {"periodo": periodo} if periodo else {}
        elif metodo in ("regresion_estocastica", "imputacion_multiple"):
            parametros = {"semilla": semilla}
        pedidos.append({"metodo": metodo, "parametros": parametros})
    return pedidos


def _rellenar(x):
    """Interpolación lineal de los huecos de una explicativa (para el rival con explicativas, que no admite huecos en
    ellas); en los extremos, el valor más cercano."""
    conocido = ~np.isnan(x)
    return np.interp(np.arange(len(x)), np.flatnonzero(conocido), x[conocido])


def _kalman(y, exog=None):
    """Filtro y suavizado de Kalman con un modelo estructural: tendencia lineal local + estacionalidad de 12 meses
    (+ las explicativas como regresoras). Lo imputado es la estimación suavizada de la serie en cada hueco."""
    import statsmodels.api as sm
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modelo = sm.tsa.UnobservedComponents(y, level="local linear trend", seasonal=PERIODO, exog=exog)
        ajuste = modelo.fit(disp=False, maxiter=300)
    return ajuste.smoother_results.smoothed_forecasts[0]


RIVALES_KALMAN = {
    "kalman": ("Kalman estructural (externo)", lambda y, X, semilla=0: _kalman(y)),
    "kalman_explicativas": ("Kalman estructural con explicativas (externo)",
                            lambda y, X, semilla=0: _kalman(y, np.column_stack([_rellenar(x) for x in X.T]))),
}


@functools.lru_cache(maxsize=None)
def catalogo_rivales(familias, modelos):
    """Los rivales elegidos: familias = ('kalman', 'hyperimpute', 'pypots'); modelos = nombres concretos o ()."""
    catalogo = {}
    if "kalman" in familias:
        catalogo.update(RIVALES_KALMAN)
    if "hyperimpute" in familias:
        catalogo.update(rivales.rivales_hyperimpute([m for m in modelos if m in rivales.HYPERIMPUTE] or None))
    if "pypots" in familias:
        catalogo.update(rivales.rivales_pypots([m for m in modelos if not m in rivales.HYPERIMPUTE] or None))
    return catalogo


# ---------------------------------------------------------------- una repetición

def _metricas(real, imputado, conocidos):
    error = rmse(real, imputado)
    return {"rmse": error, "rmse_est": error / float(np.std(conocidos)), "mae": mae(real, imputado),
            "d_r": d_r_de_willmott(real, imputado), "razon_var": razon_varianzas(real, imputado)}


def una_repeticion(series, explicada, tramos, semilla, familias=("kalman",), modelos=(), herramienta=True,
                   periodo=PERIODO):
    y = series[explicada]
    explicativas = [series[c] for c in series if c != explicada]
    quitado = np.zeros(len(y), dtype=bool)
    for desde, hasta in tramos:
        quitado[desde:hasta + 1] = True
    quitado &= ~np.isnan(y)                                  # solo cuenta lo que existía
    real = y[quitado]
    conocidos = y[~quitado & ~np.isnan(y)]
    filas = []

    salida = {"resultados": []}
    if herramienta:
        salida = imputar([None if np.isnan(v) else float(v) for v in y], tramos,
                         [[None if np.isnan(v) else float(v) for v in x] for x in explicativas],
                         pedidos_de_la_herramienta(semilla, periodo))
    for r in salida["resultados"]:
        fila = {"metodo": r["metodo"], "nombre": r["nombre"], "origen": "herramienta", "error": r["error"]}
        if not r["error"]:
            imputado = np.array([np.nan if v is None else v for v in r["imputado"]])[quitado]
            fila["sin_imputar"] = int(np.isnan(imputado).sum())
            fila["cobertura_95"] = r["metricas"]["cobertura"]
            if not fila["sin_imputar"]:
                fila.update(_metricas(real, imputado, conocidos))
        filas.append(fila)

    y_con_huecos = np.where(quitado, np.nan, y)
    X = np.column_stack(explicativas)
    for metodo, (nombre, funcion) in catalogo_rivales(tuple(familias), tuple(modelos)).items():
        fila = {"metodo": metodo, "nombre": nombre, "origen": "externo", "error": None, "sin_imputar": 0}
        inicio = time.time()
        try:
            imputado = np.asarray(funcion(y_con_huecos, X, semilla=semilla), dtype=float)[quitado]
            fila["sin_imputar"] = int(np.isnan(imputado).sum())
            if not fila["sin_imputar"]:
                fila.update(_metricas(real, imputado, conocidos))
        except Exception as error:                           # un modelo que falla no para el banco de pruebas
            fila["error"] = f"{type(error).__name__}: {error}"[:300]
        fila["segundos"] = round(time.time() - inicio, 2)
        filas.append(fila)
    return filas


def tarea(pais, explicada, escenario, rep, familias=("kalman",), modelos=(), herramienta=True, conjunto="mensual"):
    """Una repetición de un escenario en una serie (se ejecuta en un proceso aparte). Con --por-modelo, cada modelo
    externo es una tarea aparte (herramienta=False) sobre los mismos huecos: misma semilla, mismos tramos. Con un
    conjunto ampliado, `pais` es la unidad (país o estación) y las explicativas las elige conjuntos.explicativas_de."""
    periodo = PERIODO
    if conjunto == "mensual":
        fechas, series = cargar(pais)
    else:
        fechas, todas = conjuntos.cargar(conjunto, pais)
        series = {explicada: todas[explicada],
                  **{c: todas[c] for c in conjuntos.explicativas_de(conjunto, todas, explicada)}}
        periodo = conjuntos.CONFIG[conjunto]["periodo"]
    funcion = escenarios_de(conjunto)[escenario][0]
    rng = np.random.default_rng([2026, rep])                 # misma semilla = mismos huecos en cada ejecución
    tramos = funcion(rng, series, fechas, explicada)
    y = series[explicada]
    if not any((~np.isnan(y[a:b + 1])).any() for a, b in tramos):
        return []                                            # el escenario no cabe en esta serie (p. ej. sin datos ahí)
    quitados = ";".join(f"{fechas[a]}..{fechas[b]}" for a, b in tramos)
    extra = {} if conjunto == "mensual" else {"conjunto": conjunto}
    return [{**extra, "pais": pais, "explicada": explicada, "escenario": escenario, "repeticion": rep,
             "quitados": quitados, **fila}
            for fila in una_repeticion(series, explicada, tramos, rep, familias, modelos, herramienta, periodo)]


# ---------------------------------------------------------------- resumen

def _resumir(filas, claves):
    """Agrupa por `claves` + método. Error medio, posición media en el ranking de cada repetición (dentro de su serie y
    escenario) y % de victorias. Un método que deja algún hueco sin imputar (p. ej. el siguiente valor al final de la
    serie) no entra en el ranking de esa repetición; se cuenta en 'completo_%'."""
    posicion, gana = {}, {}
    por_repeticion = {}
    for f in filas:
        por_repeticion.setdefault((f["pais"], f["explicada"], f["escenario"], f["repeticion"]), []).append(f)
    for grupo in por_repeticion.values():
        orden = sorted((f for f in grupo if f.get("rmse") is not None), key=lambda f: f["rmse"])
        for p, f in enumerate(orden, 1):
            posicion[id(f)] = p
        if orden:
            gana[id(orden[0])] = True

    grupos = {}
    for f in filas:
        grupos.setdefault(tuple(f[c] for c in claves) + (f["metodo"],), []).append(f)
    resumen = []
    for clave, grupo in grupos.items():
        validas = [f for f in grupo if f.get("rmse") is not None]

        def media(campo):
            valores = [f[campo] for f in validas if f.get(campo) is not None]
            return float(np.mean(valores)) if valores else None
        resumen.append({
            **dict(zip(claves, clave)), "metodo": clave[-1], "nombre": grupo[0]["nombre"], "origen": grupo[0]["origen"],
            "casos": len(grupo), "completo_%": 100 * len(validas) / len(grupo),
            "rmse": media("rmse"), "rmse_est": media("rmse_est"), "mae": media("mae"), "d_r": media("d_r"),
            "razon_var": media("razon_var"), "cobertura_95": media("cobertura_95"),
            "posicion_media": float(np.mean([posicion[id(f)] for f in validas])) if validas else None,
            "gana_%": 100 * sum(gana.get(id(f), False) for f in grupo) / len(grupo),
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


def imprimir_global(detalle):
    """Una tabla: métodos x grupos de escenarios, con el RMSE estandarizado medio y la posición media."""
    por_grupo = {}
    for grupo, escenarios in GRUPOS.items():
        filas = [f for f in detalle if f["escenario"] in escenarios]
        if filas:
            por_grupo[grupo] = {r["metodo"]: r for r in _resumir(filas, [])}
    if not por_grupo:
        return
    metodos = list(next(iter(por_grupo.values())))
    orden = sorted(metodos, key=lambda m: np.mean([g[m]["posicion_media"] or 99 for g in por_grupo.values() if m in g]))
    series = len({(f["pais"], f["explicada"]) for f in detalle})
    print(f"\nRMSE estandarizado medio (posición media en el ranking), {series} series:")
    print(f"   {'método':46s}" + "".join(f"{g:>18s}" for g in por_grupo))
    for m in orden:
        celdas = []
        for g in por_grupo.values():
            r = g.get(m)
            celdas.append(f"{'—':>18s}" if not r or r["rmse_est"] is None else f"{r['rmse_est']:7.3f} ({r['posicion_media']:4.1f})")
        nombre = next(iter(por_grupo.values()))[m]["nombre"]
        print(f"   {nombre[:46]:46s}" + "".join(f"{c:>18s}" for c in celdas))


LENTOS = ["GPT4TS", "TimeMixerPP", "TimesNet", "FreTS", "HELIX", "LIFTS", "TSICL", "CSDI", "PatchTST", "TKAN", "StemGNN",
          "USGAN", "ImputeFormer", "Crossformer", "sinkhorn"]


def _todos(familia):
    """Todos los modelos de una familia de rivales (los nombres que acepta --modelos)."""
    if familia == "hyperimpute":
        return list(rivales.HYPERIMPUTE)
    if familia == "pypots":
        return rivales.modelos_pypots()
    return []


def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--paises", nargs="*", default=["ES"])
    argumentos.add_argument("--conjunto", default="mensual", choices=["mensual", *conjuntos.CONFIG],
                            help="mensual = los 6 países de siempre; los demás, los de conjuntos.py")
    argumentos.add_argument("--max-series", type=int, default=0,
                            help="con --conjunto: como mucho estas series (muestra fija, repartida entre variables)")
    argumentos.add_argument("--explicadas", nargs="*", default=["comercio_minorista"])
    argumentos.add_argument("--repeticiones", type=int, default=30)
    argumentos.add_argument("--escenarios", nargs="*", default=None)
    argumentos.add_argument("--pygrinder", action="store_true", help="añade los escenarios de PyGrinder")
    argumentos.add_argument("--todo", action="store_true", help="todos los países y explicadas, 20 repeticiones")
    argumentos.add_argument("--rivales", nargs="*", choices=["kalman", "hyperimpute", "pypots"], default=["kalman"],
                            help="familias de rivales externos (hyperimpute y pypots necesitan C:\\vb)")
    argumentos.add_argument("--modelos", nargs="*", default=[], help="solo estos modelos de HyperImpute o PyPOTS")
    argumentos.add_argument("--excluir", nargs="*", default=[], help="modelos de HyperImpute o PyPOTS que no se usan")
    argumentos.add_argument("--por-modelo", action="store_true",
                            help="cada modelo de HyperImpute o PyPOTS, una tarea aparte (reparte mejor los lentos)")
    argumentos.add_argument("--sin-rivales", action="store_true")
    argumentos.add_argument("--etiqueta", default="", help="prefijo de los archivos de resultados (p. ej. pypots)")
    argumentos.add_argument("--trabajos", type=int, default=max(1, (os.cpu_count() or 2) // 2),
                            help="procesos en paralelo (por defecto, la mitad de los núcleos lógicos: los físicos)")
    opciones = argumentos.parse_args()
    catalogo_escenarios = escenarios_de(opciones.conjunto)
    if opciones.escenarios is None:
        opciones.escenarios = PROPIOS if opciones.conjunto == "mensual" else list(catalogo_escenarios)
    if opciones.todo:
        opciones.paises, opciones.explicadas, opciones.repeticiones = PAISES, EXPLICADAS, 20
    if opciones.pygrinder:
        opciones.escenarios = list(dict.fromkeys(opciones.escenarios + list(rivales.ESCENARIOS_PYGRINDER)))
    familias = () if opciones.sin_rivales else tuple(opciones.rivales)
    prefijo = f"{opciones.etiqueta}_" if opciones.etiqueta else ""

    if opciones.conjunto == "mensual":
        pares = [(pais, explicada) for pais in opciones.paises for explicada in opciones.explicadas]
    else:
        pares = [(u, e) for u in conjuntos.unidades(opciones.conjunto) for e in conjuntos.explicadas(opciones.conjunto, u)]
        if opciones.max_series and len(pares) > opciones.max_series:
            # muestra fija y repartida: se barajan las unidades de cada variable y se van tomando por turnos
            por_variable = {}
            for u, e in pares:
                por_variable.setdefault(e, []).append((u, e))
            azar = np.random.default_rng(2026)
            colas = []
            for _, lista in sorted(por_variable.items()):
                orden = azar.permutation(len(lista))
                colas.append([lista[i] for i in orden])
            pares = []
            while len(pares) < opciones.max_series and any(colas):
                for cola in colas:
                    if cola and len(pares) < opciones.max_series:
                        pares.append(cola.pop(0))
    bases = [(pais, explicada, escenario, rep)
             for pais, explicada in pares for escenario in opciones.escenarios
             for rep in range(opciones.repeticiones if catalogo_escenarios[escenario][1] else 1)]
    if not opciones.por_modelo:
        modelos = tuple(m for m in opciones.modelos if m not in opciones.excluir)
        if opciones.excluir and not modelos:                 # sin lista: todos los de la familia menos los excluidos
            modelos = tuple(m for f in familias for m in _todos(f) if m not in opciones.excluir)
        tareas = [(*b, familias, modelos, True, opciones.conjunto) for b in bases]
    else:
        externos = [(f, m) for f in familias if f != "kalman" for m in (
            [m for m in opciones.modelos if m in _todos(f)] or _todos(f)) if m not in opciones.excluir]
        lentos = {m: i for i, m in enumerate(LENTOS)}       # los lentos primero: así no quedan solos al final
        externos.sort(key=lambda fm: lentos.get(fm[1], len(LENTOS)))
        tareas = [(*b, (f,), (m,), False, opciones.conjunto) for f, m in externos for b in bases]
        tareas += [(*b, ("kalman",) if "kalman" in familias else (), (), True, opciones.conjunto) for b in bases]
    # Cada tarea terminada se guarda en el momento en <etiqueta>_parcial.jsonl (una línea por tarea). Si el cálculo se
    # corta (se apaga o se suspende el ordenador), al relanzar el MISMO comando se leen las ya hechas y solo se calculan
    # las que faltan.
    parcial = os.path.join(RESULTADOS, f"{prefijo}parcial.jsonl")
    os.makedirs(RESULTADOS, exist_ok=True)
    clave = lambda t: json.dumps([t[0], t[1], t[2], t[3], list(t[4]), list(t[5]), t[6]]
                                 + ([] if t[7] == "mensual" else [t[7]]))
    detalle, hechas_antes = [], set()
    if os.path.exists(parcial):
        with open(parcial, encoding="utf-8") as f:
            for linea in f:
                try:
                    registro = json.loads(linea)
                except ValueError:                           # la última línea, a medio escribir al cortarse
                    continue
                if registro["clave"] not in hechas_antes:
                    hechas_antes.add(registro["clave"])
                    detalle += registro["filas"]
    pendientes = [t for t in tareas if clave(t) not in hechas_antes]
    print(f"{len(tareas)} tareas en {opciones.trabajos} procesos"
          + (f" ({len(tareas) - len(pendientes)} ya hechas, se siguen desde {parcial})" if hechas_antes else ""), flush=True)
    inicio = time.time()
    with ProcessPoolExecutor(max_workers=opciones.trabajos) as procesos, open(parcial, "a", encoding="utf-8") as guardado:
        futuros = {procesos.submit(tarea, *t): t for t in pendientes}
        for hechas, futuro in enumerate(as_completed(futuros), 1):
            filas = futuro.result()
            detalle += filas
            guardado.write(json.dumps({"clave": clave(futuros[futuro]), "filas": filas}) + "\n")
            guardado.flush()
            if hechas % max(1, len(pendientes) // 20) == 0 or hechas == len(pendientes):
                print(f"   {hechas:5d} / {len(pendientes)}  ({time.time() - inicio:5.0f} s)", flush=True)
    orden_escenarios = list(catalogo_escenarios)
    detalle.sort(key=lambda f: (f["pais"], f["explicada"], orden_escenarios.index(f["escenario"]), f["repeticion"]))

    guardar(f"{prefijo}detalle.csv", detalle)
    guardar(f"{prefijo}resumen.csv", _resumir(detalle, ["pais", "explicada", "escenario"]))
    guardar(f"{prefijo}resumen_global.csv", _resumir(detalle, ["escenario"]))
    if opciones.conjunto != "mensual":
        guardar(f"{prefijo}resumen_variable.csv", _resumir(detalle, ["explicada", "escenario"]))
    imprimir_global(detalle)
    print(f"\nGuardado en {RESULTADOS}")


if __name__ == "__main__":
    main()
