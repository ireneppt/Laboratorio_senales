"""Ejecuta varios métodos de imputación sobre el mismo problema y los compara."""
import numpy as np

from ..errores import ErrorDeEntrada
from . import con_explicativas, kalman, multiple, simples
from .metricas import Z_95, evaluar
from .preparar import Problema, alinear, preparar

# id -> (nombre, grupo, necesita explicativas, función)
METODOS = {
    "media": ("Media", "explicito", False, simples.media),
    "mediana": ("Mediana", "explicito", False, simples.mediana),
    "regresion": ("Regresión", "explicito", True, con_explicativas.regresion),
    "regresion_estocastica": ("Regresión estocástica", "explicito", True, con_explicativas.regresion_estocastica),
    "em": ("EM (esperanza-maximización)", "explicito", True, con_explicativas.em),
    "imputacion_multiple": ("Imputación múltiple (MCMC)", "explicito", True, multiple.imputacion_multiple),
    "ultimo_valor": ("Último valor conocido", "referencia", False, simples.ultimo_valor),
    "siguiente_valor": ("Siguiente valor conocido", "referencia", False, simples.siguiente_valor),
    "media_movil": ("Media móvil centrada", "referencia", False, simples.media_movil),
    "media_movil_atras": ("Media móvil (solo anteriores)", "referencia", False, simples.media_movil_anteriores),
    "media_movil_pond": ("Media móvil ponderada centrada", "referencia", False, simples.media_movil_ponderada),
    "media_movil_pond_atras": ("Media móvil ponderada (solo anteriores)", "referencia", False, simples.media_movil_ponderada_anteriores),
    "media_estacional": ("Media estacional", "referencia", False, simples.media_estacional),
    "interpolacion": ("Interpolación lineal", "referencia", False, simples.interpolacion),
    "polinomica": ("Interpolación polinómica (spline cúbica)", "referencia", False, simples.polinomica),
    "pchip": ("Interpolación PCHIP", "referencia", False, simples.pchip),
    "makima": ("Interpolación makima", "referencia", False, simples.makima),
    "kalman": ("Kalman (modelo estructural)", "explicito", False, kalman.kalman),
    "kalman_explicativas": ("Kalman con explicativas", "explicito", True, kalman.kalman_explicativas),
}
REFERENCIA = "interpolacion"  # con qué se compara la mejora de cada método
# Métodos con explicativas que necesitan la serie en su orden temporal: con la dummy en «separar» ven la serie entera
# (con los puntos del otro grupo como si no tuvieran dato), como las interpolaciones, y no solo las filas de su grupo
TEMPORALES = {"kalman_explicativas"}


def como_lista(vector):
    """Un vector de numpy como lista para JSON (NaN -> None)."""
    return [None if np.isnan(v) else round(float(v), 4) for v in vector]


def redondear(valor):
    return None if valor is None else round(float(valor), 6)


def _salida(salida):
    """(completa, desviación o None, N series completadas o None), sea cual sea la forma en que la devuelve el método."""
    completa, desviacion, *resto = salida if isinstance(salida, tuple) else (salida, None)
    return completa, desviacion, (resto[0] if resto else None)


def _por_grupos(funcion, problema, parametros, grupos, por_filas, nombres=None):
    """Aplica el método a cada grupo (cada categoría de las dummy) por separado y junta lo imputado en su sitio.

    Cada grupo solo ve sus propios datos. Los métodos que usan el tiempo (interpolaciones, medias móviles, último
    valor, media estacional...) reciben la serie entera, con los puntos del otro grupo como si no tuvieran dato y sin
    tener que imputarlos: así siguen midiendo las distancias en el tiempo real. Los modelos (`por_filas`: regresión,
    EM, imputación múltiple) reciben solo las filas de su grupo, para que las del otro no entren en sus medias y
    covarianzas. Un punto sin valor en la dummy no es de ningún grupo y se queda sin imputar.
    grupos: el número de grupo de cada punto (NaN = ninguno); nombres: el nombre de cada grupo, para los errores."""
    completa = problema.y.copy()
    desviacion = muestras = None
    for valor in np.unique(grupos[~np.isnan(grupos)]):
        del_grupo = grupos == valor
        if not (del_grupo & problema.objetivo).any():
            continue                                     # este grupo no tiene nada que imputar
        if por_filas:
            filas = np.flatnonzero(del_grupo)
            sub = Problema(y=problema.y[filas], verdad=problema.verdad[filas], quitado=problema.quitado[filas],
                           objetivo=problema.objetivo[filas], tramos=[], X=problema.X[filas])
        else:
            filas = np.arange(problema.n)
            sub = Problema(y=np.where(del_grupo, problema.y, np.nan), verdad=problema.verdad, quitado=problema.quitado & del_grupo,
                           objetivo=problema.objetivo & del_grupo, tramos=problema.tramos, X=problema.X)
        try:
            parcial, desv, varias = _salida(funcion(sub, parametros))
        except ErrorDeEntrada as error:
            nombre = nombres.get(int(valor), int(valor)) if nombres else int(valor)
            raise ErrorDeEntrada(f"En el grupo «{nombre}»: {error}") from error
        destino = filas[sub.objetivo]                      # lo que este grupo tenía que imputar
        origen = np.flatnonzero(sub.objetivo)
        completa[destino] = parcial[origen]
        if desv is not None:
            desviacion = np.full(problema.n, np.nan) if desviacion is None else desviacion
            desviacion[destino] = desv[origen]
        if varias is not None:
            muestras = [completa.copy() for _ in varias] if muestras is None else muestras
            for k, m in enumerate(varias):
                muestras[k][destino] = m[origen]
    if muestras is not None:                               # lo imputado por un grupo sin muestras (no pasa: es el mismo método)
        for m in muestras:
            falta = np.isnan(m) & ~np.isnan(completa)
            m[falta] = completa[falta]
    return completa, desviacion, muestras


def _resultado(fila, problema, completa, desviacion, muestras, referencia, otras):
    """Lo que se devuelve de un método: lo imputado, su intervalo (si lo da) y sus errores."""
    metricas, por_tramo, sesgos = evaluar(problema, completa, referencia, desviacion, otras, muestras)
    intervalo = None
    if desviacion is not None:
        intervalo = {"inferior": como_lista(completa - Z_95 * desviacion), "superior": como_lista(completa + Z_95 * desviacion)}
    return {
        **fila, "error": None, "imputado": como_lista(completa), "intervalo": intervalo,
        "sesgo_correlacion": [redondear(s) for s in sesgos],
        "sin_imputar": int((problema.objetivo & np.isnan(completa)).sum()),
        "metricas": {clave: (valor if clave == "n" else redondear(valor)) for clave, valor in metricas.items()},
        "por_tramo": [{**t, "mae": redondear(t["mae"]), "rmse": redondear(t["rmse"])} for t in por_tramo],
    }


def _efectos(codigos, conocidos):
    """Columnas de una categórica para los modelos (nivel propio de cada categoría), con codificación de efectos: una
    por cada categoría con datos conocidos menos una (la de referencia): 1 en sus puntos, −1 en los de la referencia y
    0 en los demás. Una categoría sin ningún dato conocido tiene todas a 0 y toma el nivel medio de las demás. Los
    puntos sin categoría quedan sin dato en esas columnas."""
    con_datos = sorted({int(c) for c in codigos[conocidos & ~np.isnan(codigos)]})
    if len(con_datos) < 2:
        return np.empty((len(codigos), 0))
    referencia, otras = con_datos[-1], con_datos[:-1]
    columnas = np.zeros((len(codigos), len(otras)))
    for j, c in enumerate(otras):
        columnas[codigos == c, j] = 1
    columnas[codigos == referencia, :] = -1
    columnas[np.isnan(codigos), :] = np.nan
    return columnas


def _categoricas(categoricas, grupos, modo_dummy, n):
    """Las dummy de la petición como [(códigos, modo, niveles)]; la forma antigua (una dummy 0/1 en grupos, con
    modo_dummy "separar" o "explicativa") se traduce a la nueva."""
    if categoricas is None and grupos is not None:
        categoricas = [{"valores": grupos, "modo": "separar" if modo_dummy == "separar" else "nivel"}]
    lista = []
    for c in categoricas or []:
        if c.get("modo") not in ("nivel", "separar"):
            raise ErrorDeEntrada("El modo de una dummy tiene que ser «nivel» o «separar»")
        lista.append((alinear(c["valores"], n), c["modo"], list(c.get("niveles") or [])))
    return lista


def imputar(y, quitados, explicativas, metodos, comparar_con=(), grupos=None, modo_dummy="separar", categoricas=None):
    """Imputa la explicada con cada método pedido y mide sus errores.

    y: la explicada (None donde le falta). quitados: tramos [desde, hasta] que se le han quitado para probar.
    explicativas: las series elegidas. metodos: lista de {"metodo": id, "parametros": {...}}. comparar_con: series
    con las que se mide el sesgo de correlación (las mismas para todos los métodos, para poder compararlos).
    Un método puede devolver la serie completada, o (serie completada, desviación de cada predicción) para dar su
    intervalo del 95 %, o además (…, N series completadas): la imputación múltiple, cuyas métricas de estructura se
    calculan en cada una de las N series y se promedian.
    categoricas: las variables dummy, cada una {"valores": número de categoría de cada punto (o None), "modo",
    "niveles": sus nombres}. Con modo "nivel", los métodos con explicativas (regresión, EM, imputación múltiple)
    las añaden como explicativas (_efectos): cada categoría con su nivel y la relación con las demás explicativas común
    a todas (por ejemplo, países apilados en una sola serie, o un salto como el de la COVID); los demás métodos no las
    usan. Con modo "separar", todos los métodos imputan cada categoría por separado, solo con sus datos (con varias,
    cada combinación de categorías). grupos y modo_dummy son la forma antigua de pasar una sola dummy de 0 y 1.
    Las métricas se miden siempre sobre la serie entera, y además por categoría (por_categoria).
    """
    if modo_dummy not in ("separar", "explicativa"):
        raise ErrorDeEntrada("El modo de la dummy tiene que ser «separar» o «explicativa»")
    problema = preparar(y, quitados, explicativas)
    otras = [alinear(serie, problema.n) for serie in comparar_con]
    cats = _categoricas(categoricas, grupos, modo_dummy, problema.n)
    # «separar»: el grupo de cada punto es su combinación de categorías (sin grupo si le falta alguna)
    separar = [(c, niveles) for c, modo, niveles in cats if modo == "separar"]
    grupo_de, nombres = None, None
    if separar:
        claves = [None if any(np.isnan(c[i]) for c, _ in separar) else tuple(int(c[i]) for c, _ in separar) for i in range(problema.n)]
        distintas = sorted({k for k in claves if k is not None})
        indice = {k: j for j, k in enumerate(distintas)}
        grupo_de = np.array([np.nan if k is None else indice[k] for k in claves], dtype=float)
        nombre = lambda k: " · ".join(niv[v] if v < len(niv) else str(v) for v, (_, niv) in zip(k, separar))
        nombres = {indice[k]: nombre(k) for k in distintas}
    # «nivel»: las columnas de las categóricas, añadidas a las explicativas de los modelos
    conocidos = ~np.isnan(problema.y)
    columnas = [_efectos(c, conocidos) for c, modo, _ in cats if modo == "nivel"]
    con_niveles = None
    if columnas and sum(x.shape[1] for x in columnas):
        con_niveles = Problema(y=problema.y, verdad=problema.verdad, quitado=problema.quitado, objetivo=problema.objetivo,
                               tramos=problema.tramos, X=np.column_stack([problema.X, *columnas]))

    def aplicar(funcion, parametros, usa_explicativas, temporal=False):
        """temporal: el método necesita la serie en su orden (TEMPORALES): al separar ve la serie entera, no solo sus filas."""
        base = con_niveles if (con_niveles is not None and usa_explicativas) else problema
        if grupo_de is not None:
            return _por_grupos(funcion, base, parametros, grupo_de, usa_explicativas and not temporal, nombres)
        return _salida(funcion(base, parametros))

    def por_categoria(completa):
        """El error en los puntos quitados de cada categoría de cada dummy."""
        salida = []
        for c, _, niveles in cats:
            filas = []
            for v in sorted({int(x) for x in c[~np.isnan(c)]}):
                medibles = problema.quitado & (c == v) & ~np.isnan(completa)
                e = completa[medibles] - problema.verdad[medibles]
                filas.append({"nivel": v, "nombre": niveles[v] if v < len(niveles) else str(v), "n": int(len(e)),
                              "mae": redondear(np.mean(np.abs(e))) if len(e) else None,
                              "rmse": redondear(np.sqrt(np.mean(e ** 2))) if len(e) else None})
            salida.append(filas)
        return salida

    referencia = None
    if not np.all(np.isnan(problema.y)):
        try:
            referencia = aplicar(simples.interpolacion, {}, False)[0]
        except ErrorDeEntrada:
            referencia = None                               # un grupo sin datos: no hay con qué medir la mejora
    resultados = []
    for pedido in metodos:
        identificador = pedido["metodo"]
        if identificador not in METODOS:
            raise ErrorDeEntrada(f"Método de imputación desconocido: {identificador}")
        nombre, grupo, con_explicativas_, funcion = METODOS[identificador]
        fila = {"metodo": identificador, "nombre": nombre, "grupo": grupo}
        try:
            completa, desviacion, muestras = aplicar(funcion, pedido.get("parametros") or {}, con_explicativas_,
                                                     identificador in TEMPORALES)
        except ErrorDeEntrada as error:
            resultados.append({**fila, "error": str(error)})
            continue
        resultados.append({**_resultado(fila, problema, completa, desviacion, muestras, referencia, otras), "por_categoria": por_categoria(completa)})
    return {
        "n": problema.n,
        "a_imputar": int(problema.objetivo.sum()),
        "quitados": int(problema.quitado.sum()),
        "referencia": REFERENCIA,
        "resultados": resultados,
    }
