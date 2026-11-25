"""Ejecuta varios métodos de imputación sobre el mismo problema y los compara."""
import numpy as np

from ..errores import ErrorDeEntrada
from . import con_explicativas, multiple, simples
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
}
REFERENCIA = "interpolacion"  # con qué se compara la mejora de cada método


def como_lista(vector):
    """Un vector de numpy como lista para JSON (NaN -> None)."""
    return [None if np.isnan(v) else round(float(v), 4) for v in vector]


def redondear(valor):
    return None if valor is None else round(float(valor), 6)


def _salida(salida):
    """(completa, desviación o None, N series completadas o None), sea cual sea la forma en que la devuelve el método."""
    completa, desviacion, *resto = salida if isinstance(salida, tuple) else (salida, None)
    return completa, desviacion, (resto[0] if resto else None)


def _por_grupos(funcion, problema, parametros, grupos, por_filas):
    """Aplica el método a cada grupo de la dummy por separado y junta lo imputado en su sitio.

    Cada grupo solo ve sus propios datos. Los métodos que usan el tiempo (interpolaciones, medias móviles, último
    valor, media estacional...) reciben la serie entera, con los puntos del otro grupo como si no tuvieran dato y sin
    tener que imputarlos: así siguen midiendo las distancias en el tiempo real. Los modelos (`por_filas`: regresión,
    EM, imputación múltiple) reciben solo las filas de su grupo, para que las del otro no entren en sus medias y
    covarianzas. Un punto sin valor en la dummy no es de ningún grupo y se queda sin imputar."""
    completa = problema.y.copy()
    desviacion = muestras = None
    for valor in (0, 1):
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
            raise ErrorDeEntrada(f"En el grupo con la dummy = {valor}: {error}") from error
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


def imputar(y, quitados, explicativas, metodos, comparar_con=(), grupos=None, modo_dummy="separar"):
    """Imputa la explicada con cada método pedido y mide sus errores.

    y: la explicada (None donde le falta). quitados: tramos [desde, hasta] que se le han quitado para probar.
    explicativas: las series elegidas. metodos: lista de {"metodo": id, "parametros": {...}}. comparar_con: series
    con las que se mide el sesgo de correlación (las mismas para todos los métodos, para poder compararlos).
    Un método puede devolver la serie completada, o (serie completada, desviación de cada predicción) para dar su
    intervalo del 95 %, o además (…, N series completadas): la imputación múltiple, cuyas métricas de estructura se
    calculan en cada una de las N series y se promedian.
    grupos: la variable dummy (0, 1 o None en cada punto). Cómo se usa lo dice modo_dummy:
      "separar": cada método imputa cada grupo por separado (también la interpolación lineal de referencia);
      "explicativa": los métodos con explicativas (regresión, EM, imputación múltiple) la añaden como una explicativa
      más, para estimar el cambio de nivel cuando vale 1 (como una dummy de la COVID); los demás no la usan.
    Las métricas se miden siempre sobre la serie entera.
    """
    if modo_dummy not in ("separar", "explicativa"):
        raise ErrorDeEntrada("El modo de la dummy tiene que ser «separar» o «explicativa»")
    problema = preparar(y, quitados, explicativas)
    otras = [alinear(serie, problema.n) for serie in comparar_con]
    dummy = alinear(grupos, problema.n) if grupos is not None else None
    separar = dummy is not None and modo_dummy == "separar"
    con_dummy = None                                        # el problema con la dummy como última explicativa
    if dummy is not None and modo_dummy == "explicativa":
        con_dummy = Problema(y=problema.y, verdad=problema.verdad, quitado=problema.quitado, objetivo=problema.objetivo,
                             tramos=problema.tramos, X=np.column_stack([problema.X, dummy]))

    def aplicar(funcion, parametros, usa_explicativas):
        if separar:
            return _por_grupos(funcion, problema, parametros, dummy, usa_explicativas)
        if con_dummy is not None and usa_explicativas:
            return _salida(funcion(con_dummy, parametros))
        return _salida(funcion(problema, parametros))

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
            completa, desviacion, muestras = aplicar(funcion, pedido.get("parametros") or {}, con_explicativas_)
        except ErrorDeEntrada as error:
            resultados.append({**fila, "error": str(error)})
            continue
        metricas, por_tramo, sesgos = evaluar(problema, completa, referencia, desviacion, otras, muestras)
        intervalo = None
        if desviacion is not None:
            intervalo = {"inferior": como_lista(completa - Z_95 * desviacion), "superior": como_lista(completa + Z_95 * desviacion)}
        resultados.append({
            **fila, "error": None, "imputado": como_lista(completa), "intervalo": intervalo,
            "sesgo_correlacion": [redondear(s) for s in sesgos],
            "sin_imputar": int((problema.objetivo & np.isnan(completa)).sum()),
            "metricas": {clave: (valor if clave == "n" else redondear(valor)) for clave, valor in metricas.items()},
            "por_tramo": [{**t, "mae": redondear(t["mae"]), "rmse": redondear(t["rmse"])} for t in por_tramo],
        })
    return {
        "n": problema.n,
        "a_imputar": int(problema.objetivo.sum()),
        "quitados": int(problema.quitado.sum()),
        "referencia": REFERENCIA,
        "resultados": resultados,
    }


# Medidas sin unidades: en el panel se da la media de las unidades (juntar los puntos de países con niveles distintos
# inflaría el R² y la desviación de lo conocido). El MAE y el RMSE se calculan con todos los puntos juntos.
MEDIAS_POR_UNIDAD = ("rmse_est", "r2", "d_r", "razon_var", "sesgo_corr", "cobertura", "anchura", "anchura_est", "interval_score")


def imputar_panel(unidades, quitados, metodos, grupos=None, modo_dummy="separar"):
    """Imputa la misma variable en varias unidades (países…), cada una con sus propias explicativas y los mismos tramos
    quitados, y mide los errores del panel entero.

    unidades: lista de {"nombre", "y", "explicativas": [series], "comparar_con": [series]}. Devuelve
    {"unidades": [{"nombre", **resultado de imputar}], "panel": [{"metodo", "nombre", "grupo", "error", "metricas"}]}.
    En "panel": n, MAE y RMSE con los puntos quitados de todas las unidades juntos; la mejora sobre la interpolación
    lineal, también con todos juntos (1 − RMSE / RMSE de la interpolación); el resto, la media de las unidades donde
    se puede calcular. Si el método falla en alguna unidad, el panel no tiene métricas y el error dice en cuáles.
    """
    if not unidades:
        raise ErrorDeEntrada("El panel no tiene ninguna unidad")
    detalle, referencias, reales = [], [], []
    for u in unidades:
        r = imputar(u["y"], quitados, u.get("explicativas", []), metodos, u.get("comparar_con", []), grupos, modo_dummy)
        detalle.append({"nombre": u["nombre"], **r})
        problema = preparar(u["y"], quitados, [])
        reales.append(problema)
        ref = imputar(u["y"], quitados, [], [{"metodo": REFERENCIA}], (), grupos, modo_dummy)["resultados"][0]
        referencias.append(None if ref["error"] else np.array([np.nan if v is None else v for v in ref["imputado"]], dtype=float))

    def errores(completas):
        """Las diferencias imputado − real en los puntos quitados de todas las unidades (los que se han imputado)."""
        juntos = []
        for problema, completa in zip(reales, completas):
            medibles = problema.quitado & ~np.isnan(completa)
            juntos.append(completa[medibles] - problema.verdad[medibles])
        return np.concatenate(juntos) if juntos else np.array([])

    error_ref = errores(referencias) if all(r is not None for r in referencias) else None
    panel = []
    for k, pedido in enumerate(metodos):
        filas = [d["resultados"][k] for d in detalle]
        fila = {"metodo": pedido["metodo"], "nombre": filas[0]["nombre"], "grupo": filas[0]["grupo"]}
        fallos = [f"{d['nombre']}: {f['error']}" for d, f in zip(detalle, filas) if f["error"]]
        if fallos:
            panel.append({**fila, "error": " · ".join(fallos), "metricas": None})
            continue
        completas = [np.array([np.nan if v is None else v for v in f["imputado"]], dtype=float) for f in filas]
        e = errores(completas)
        metricas = {"n": int(len(e)), "mae": None, "rmse": None, "mejora": None}
        if len(e):
            metricas["mae"] = redondear(np.mean(np.abs(e)))
            rmse = float(np.sqrt(np.mean(e ** 2)))
            metricas["rmse"] = redondear(rmse)
            if error_ref is not None and len(error_ref):
                rmse_ref = float(np.sqrt(np.mean(error_ref ** 2)))
                metricas["mejora"] = redondear(1 - rmse / rmse_ref) if rmse_ref > 0 else None
        for clave in MEDIAS_POR_UNIDAD:
            valores = [f["metricas"][clave] for f in filas if f["metricas"].get(clave) is not None]
            metricas[clave] = redondear(np.mean(valores)) if valores else None
        panel.append({**fila, "error": None, "metricas": metricas})
    return {"unidades": detalle, "panel": panel}
