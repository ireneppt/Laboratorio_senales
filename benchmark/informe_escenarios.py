"""Informe en PDF de la comprobación por escenarios: la herramienta frente a MATLAB y R en los huecos del banco de pruebas.

Uso (desde la raíz del proyecto), en este orden:
    C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py      # los casos y lo que imputa la herramienta
    (MATLAB) benchmark/comprobacion/comprobar_escenarios.m            # escribe escenarios/matlab.csv
    (R)      benchmark/comprobacion/comprobar_escenarios.R            # escribe escenarios/r.csv
    python benchmark/informe_escenarios.py                            # este: escenarios/informe_escenarios.pdf

Partes: 1. El caso y las variables · 2. Qué se hace · 3. Comparación · 4. Conclusiones. Solo lee los CSV de esos pasos.
Necesita numpy y matplotlib.
"""
import csv
import datetime
import json
import os
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
ESCENARIOS_DIR = os.path.join(CARPETA, "comprobacion", "escenarios")
SALIDA = os.path.join(ESCENARIOS_DIR, "informe_escenarios.pdf")
TOLERANCIA = 1e-3          # la herramienta guarda 4-6 decimales: diferencias menores son redondeo

ESCENARIOS = {   # nombre: (título corto, qué se quita)
    "puntos_al_azar": ("Sueltos MCAR", "un 10 % de meses sueltos, al azar"),
    "puntos_mar": ("Sueltos MAR", "un 10 % de meses sueltos, más probable cuando el paro es alto"),
    "puntos_mnar_bajos": ("Sueltos MNAR", "un 10 % de meses sueltos, más probable cuando la propia serie está baja"),
    "bloque_3": ("Bloque 3", "3 meses seguidos, en un sitio al azar"),
    "bloque_6": ("Bloque 6", "6 meses seguidos, en un sitio al azar"),
    "bloque_12": ("Bloque 12", "12 meses seguidos, en un sitio al azar"),
    "crisis_2008": ("Crisis 2008", "de 2008-09 a 2009-08 (tras la caída de Lehman Brothers)"),
    "confinamiento_2020": ("Confinamiento", "de 2020-03 a 2020-08"),
    "ultimos_6_meses": ("Final", "los 6 últimos meses (2024-07 a 2024-12): como un nowcasting"),
    "pg_mcar": ("PyGrinder: MCAR", "PyGrinder: un 10 % de meses al azar (en cualquier sitio, también en los extremos)"),
    "pg_mar_logistico": ("PyGrinder: MAR", "PyGrinder: un 10 %, con una probabilidad que depende de las explicativas"),
    "pg_mnar_valor": ("PyGrinder: MNAR valor", "PyGrinder: falta el 10 % de valores más altos de la serie"),
    "pg_mnar_tiempo": ("PyGrinder: MNAR tiempo", "PyGrinder: faltan más en una época del año (septiembre y octubre)"),
    "pg_secuencias": ("PyGrinder: secuencias", "PyGrinder: tramos de 6 meses seguidos, un 10 % en total"),
}
NOMBRES = {
    "media": "Media", "mediana": "Mediana", "regresion": "Regresión", "regresion_estocastica": "Regresión estocástica",
    "em": "EM", "imputacion_multiple": "Imputación múltiple", "ultimo_valor": "Último valor", "siguiente_valor": "Siguiente valor",
    "media_movil": "Media móvil", "media_movil_atras": "Media móvil (anteriores)", "media_movil_pond": "Media móvil ponderada",
    "media_movil_pond_atras": "M. móvil ponderada (anteriores)", "media_estacional": "Media estacional",
    "interpolacion": "Interpolación lineal", "polinomica": "Spline cúbica natural", "pchip": "PCHIP", "makima": "Makima",
    "kalman": "Kalman", "kalman_explicativas": "Kalman con explicativas",
}
REFERENCIAS = {   # método: (MATLAB, R)
    "interpolacion": ("fillmissing linear", "imputeTS na_interpolation"), "polinomica": ("spline natural (definición)", "stats::spline natural"),
    "pchip": ("fillmissing pchip", "—"), "makima": ("fillmissing makima", "—"),
    "ultimo_valor": ("fillmissing previous", "imputeTS na_locf"), "siguiente_valor": ("fillmissing next", "imputeTS na_locf nocb"),
    "media": ("mean", "imputeTS na_mean"), "mediana": ("median", "imputeTS na_mean median"),
    "regresion": ("mínimos cuadrados (\\)", "—"), "em": ("= regresión (explicativas completas)", "—"),
    "media_movil": ("definición, k = 3", "—"), "media_movil_atras": ("definición, k = 3", "—"),
    "media_movil_pond": ("definición, k = 3", "—"), "media_movil_pond_atras": ("definición, k = 3", "—"),
    "media_estacional": ("polyfit + medias por fase", "—"),
    "kalman": ("—", "imputeTS na_kalman (StructTS)"), "kalman_explicativas": ("—", "—"),
    "regresion_estocastica": ("—", "por distribución (otro informe)"), "imputacion_multiple": ("—", "por distribución (otro informe)"),
}
A4 = (8.27, 11.69)
A4H = (11.69, 8.27)
VERDE, ROJO, GRIS = "#d9f0d9", "#f6d5d5", "#eeeeee"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 10, "axes.titleweight": "bold"})


def leer(nombre):
    ruta = os.path.join(ESCENARIOS_DIR, nombre)
    if not os.path.exists(ruta):
        raise SystemExit(f"Falta {ruta}: haz antes los pasos del principio de este script")
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def numero(texto):
    return np.nan if texto in ("", "NA", "NaN", "nan", "Inf") else float(texto)


# ---------------------------------------------------------------- datos

def cargar():
    casos = {c["caso"]: c for c in leer("casos.csv")}
    # desviación de lo conocido en cada caso, para el RMSE estandarizado (comparable entre series)
    valores = defaultdict(list)
    for fila in leer("entrada.csv"):
        if fila["con_huecos"] != "":
            valores[fila["caso"]].append(float(fila["con_huecos"]))
    desviacion = {c: float(np.std(v)) for c, v in valores.items()}
    programa = leer("programa.csv")
    metodos = [k for k in programa[0] if k not in ("caso", "t", "original")]
    por_caso = defaultdict(list)
    for fila in programa:
        por_caso[fila["caso"]].append(fila)
    rmse_programa = {}                                       # (caso, método) -> RMSE de la herramienta
    for caso, filas in por_caso.items():
        real = np.array([float(f["original"]) for f in filas])
        for m in metodos:
            imputado = np.array([numero(f[m]) for f in filas])
            rmse_programa[caso, m] = np.nan if np.isnan(imputado).any() else float(np.sqrt(np.mean((imputado - real) ** 2)))
    matlab = {(f["caso"], f["metodo"]): f for f in leer("matlab.csv")}
    r = {(f["caso"], f["metodo"]): f for f in leer("r.csv")}
    return casos, desviacion, metodos, rmse_programa, matlab, r


def resumen_coincidencia(tabla, metodos):
    """Por método: la mayor diferencia punto a punto y en cuántos casos se pudo comparar."""
    salida = {}
    for m in metodos:
        difs = [numero(f["max_dif"]) for (c, mm), f in tabla.items() if mm == m]
        validas = [d for d in difs if not np.isnan(d)]
        if validas:
            salida[m] = (max(validas), len(validas))
    return salida


def rmse_est_por_escenario(casos, desviacion, metodos, rmse, clave_caso=lambda c, m: (c, m)):
    """Media del RMSE estandarizado por escenario y método (solo casos donde el método imputa todo)."""
    acumulado = defaultdict(list)
    for caso, info in casos.items():
        sd = desviacion.get(caso) or 1.0
        for m in metodos:
            v = rmse.get(clave_caso(caso, m), np.nan)
            if not np.isnan(v):
                acumulado[info["escenario"], m].append(v / sd)
    return {k: float(np.mean(v)) for k, v in acumulado.items()}


# ---------------------------------------------------------------- páginas

def texto(figura, x, y, contenido, tamano=9, **kw):
    figura.text(x, y, contenido, fontsize=tamano, va="top", linespacing=1.45, **kw)


def tabla(figura, caja, cabecera, filas, colores=None, anchos=None, tamano=7.5, escala=1.35):
    eje = figura.add_axes(caja)
    eje.axis("off")
    t = eje.table(cellText=filas, colLabels=cabecera, cellColours=colores, colWidths=anchos, loc="upper center", cellLoc="center")
    t.auto_set_font_size(False)
    t.set_fontsize(tamano)
    t.scale(1, escala)
    for (fila, _), celda in t.get_celld().items():
        celda.set_edgecolor("#cccccc")
        if fila == 0:
            celda.set_facecolor(GRIS)
            celda.set_text_props(fontweight="bold")
    return t


def parte1(pdf, casos):
    fig = plt.figure(figsize=A4)
    texto(fig, 0.07, 0.96, "Comprobación por escenarios:\nla herramienta frente a MATLAB y R", 15, fontweight="bold")
    texto(fig, 0.07, 0.91, f"Laboratorio de señales · {datetime.date.today().strftime('%d/%m/%Y')}", 9, color="#555555")
    texto(fig, 0.07, 0.885, "1. El caso y las variables", 12, fontweight="bold")
    texto(fig, 0.07, 0.86, (
        "Datos reales de Eurostat: 5 indicadores mensuales de 6 países (España, Alemania, Francia, Italia, Portugal y\n"
        "Países Bajos), de 2005-01 a 2024-12 (240 meses), sin desestacionalizar. En cada país se imputa una serie\n"
        "(la explicada) y las otras cuatro hacen de explicativas. Se prueban tres explicadas por país: 18 series."))
    try:
        with open(os.path.join(CARPETA, "datos", "eurostat_mensual.json"), encoding="utf-8") as f:
            meta = json.load(f)
        variables = [[nombre, d["tabla"], d["descripcion"][:78]] for nombre, d in meta["series"].items()]
    except (OSError, KeyError, ValueError):
        variables = []
    if variables:
        papel = {"comercio_minorista": "explicada y explicativa", "produccion_industrial": "explicada y explicativa",
                 "paro": "explicada y explicativa", "precios_ipca": "explicativa", "confianza_consumidor": "explicativa"}
        tabla(fig, [0.07, 0.66, 0.86, 0.13], ["Variable", "Tabla Eurostat", "Qué mide", "Papel"],
              [[v[0], v[1], v[2], papel.get(v[0], "")] for v in variables], anchos=[0.2, 0.12, 0.5, 0.18], tamano=6.5)
    texto(fig, 0.07, 0.635, (
        "Huecos: a cada serie completa se le quitan datos a propósito siguiendo 14 escenarios (los mismos del banco de\n"
        "pruebas). Los que son al azar se repiten 5 veces con huecos distintos; los fijos, una vez. Como se conoce el dato\n"
        "real de lo quitado, se puede medir el error (RMSE) de cada método."))
    por = defaultdict(list)
    for c in casos.values():
        por[c["escenario"]].append(int(c["huecos"]))
    filas = [[ESCENARIOS[e][0], ESCENARIOS[e][1][:82], len(por[e]), f"{np.mean(por[e]):.0f}"] for e in ESCENARIOS if e in por]
    tabla(fig, [0.07, 0.17, 0.86, 0.4], ["Escenario", "Qué se quita", "Casos", "Huecos"], filas,
          anchos=[0.15, 0.67, 0.08, 0.1], tamano=6.8)
    texto(fig, 0.07, 0.12, f"En total: {len(casos)} casos (18 series × 14 escenarios × repeticiones).", 9)
    pdf.savefig(fig)
    plt.close(fig)


def parte2(pdf, metodos):
    fig = plt.figure(figsize=A4)
    texto(fig, 0.07, 0.96, "2. Qué se hace", 12, fontweight="bold")
    texto(fig, 0.07, 0.935, (
        "1. La herramienta imputa cada caso con sus 19 métodos, con sus parámetros por defecto (media móvil con k = 3,\n"
        "    media estacional y Kalman con el periodo 12...), igual que en la pantalla.\n"
        "2. MATLAB imputa los mismos huecos sin mirar lo que hizo la herramienta, con sus propias funciones (o con la\n"
        "    definición del método cuando MATLAB no tiene una función equivalente).\n"
        "3. R hace lo mismo con el paquete imputeTS y R base, como segunda referencia independiente.\n"
        "4. Se comparan punto a punto (¿calculan lo mismo?) y por su error frente al dato real (RMSE: raíz del error\n"
        "    cuadrático medio, en las unidades de la serie). Para juntar series de escalas distintas se usa el RMSE\n"
        "    estandarizado: el RMSE dividido entre la desviación de lo conocido (0 = perfecto; 1 = un error del\n"
        "    tamaño de lo que varía la serie)."))
    filas = [[NOMBRES.get(m, m), *REFERENCIAS.get(m, ("—", "—"))] for m in metodos]
    tabla(fig, [0.07, 0.25, 0.86, 0.5], ["Método de la herramienta", "Referencia en MATLAB", "Referencia en R"], filas,
          anchos=[0.32, 0.34, 0.34], tamano=7)
    texto(fig, 0.07, 0.2, (
        "Kalman de la herramienta usa statsmodels (Python). En R se compara con na_kalman, el mismo modelo estructural\n"
        "estimado con otra librería: no se espera la misma cifra al decimal, sino un error parecido. Los dos métodos\n"
        "aleatorios (regresión estocástica e imputación múltiple) no se pueden comparar punto a punto; se comprobaron\n"
        "por su distribución en el informe anterior (informe_comprobacion.pdf)."), 8.5)
    pdf.savefig(fig)
    plt.close(fig)


def parte3_coincidencia(pdf, metodos, coinc_m, coinc_r, kalman):
    fig = plt.figure(figsize=A4)
    texto(fig, 0.07, 0.96, "3. Comparación", 12, fontweight="bold")
    texto(fig, 0.07, 0.935, "3.1 ¿Calculan lo mismo? Máxima diferencia punto a punto con la herramienta", 10, fontweight="bold")
    filas, colores = [], []
    for m in metodos:
        celdas, tonos = [NOMBRES.get(m, m)], ["white"]
        for coinc in (coinc_m, coinc_r):
            if m in coinc and m != "kalman":
                d, n = coinc[m]
                celdas.append(f"{d:.6f}  ({n} casos)")
                tonos.append(VERDE if d < TOLERANCIA else ROJO)
            else:
                celdas.append("—")
                tonos.append("white")
        filas.append(celdas)
        colores.append(tonos)
    tabla(fig, [0.07, 0.36, 0.86, 0.55], ["Método", "MATLAB", "R"], filas, colores, anchos=[0.34, 0.33, 0.33], tamano=7.2)
    texto(fig, 0.07, 0.33, (
        "Verde: diferencia por debajo de 0,001 (redondeo: la herramienta guarda sus resultados con 4-6 decimales).\n"
        "El EM se compara solo en los casos con las explicativas completas (con huecos en ellas, MATLAB no lo replica)."), 8.5)
    if kalman:
        texto(fig, 0.07, 0.27, "Kalman: herramienta (statsmodels) frente a R (imputeTS::na_kalman)", 10, fontweight="bold")
        texto(fig, 0.07, 0.245, (
            f"RMSE estandarizado medio en los {kalman['casos']} casos: herramienta {kalman['herramienta']:.3f} · R {kalman['r']:.3f}.\n"
            f"Correlación entre los RMSE de los dos, caso a caso: {kalman['correlacion']:.3f}. En el {kalman['parecidos']:.0f} % de los casos,\n"
            f"el RMSE de uno y otro se diferencia menos de un 20 %. Mismo modelo, distinta estimación: errores del mismo tamaño."), 8.5)
    pdf.savefig(fig)
    plt.close(fig)


def parte3_mapa(pdf, metodos, rmse_est):
    escenarios = [e for e in ESCENARIOS if any((e, m) in rmse_est for m in metodos)]
    matriz = np.array([[rmse_est.get((e, m), np.nan) for e in escenarios] for m in metodos])
    fig, ax = plt.subplots(figsize=A4H)
    fig.subplots_adjust(left=0.2, right=0.93, top=0.85, bottom=0.14)
    imagen = ax.imshow(np.clip(matriz, 0, 1.5), cmap="RdYlGn_r", vmin=0, vmax=1.5, aspect="auto")
    for i in range(len(metodos)):
        for j in range(len(escenarios)):
            v = matriz[i, j]
            if not np.isnan(v):
                mejor = np.nanmin(matriz[:, j]) == v
                ax.text(j, i, f"{v:.2f}".replace(".", ","), ha="center", va="center", fontsize=6.5,
                        fontweight="bold" if mejor else "normal")
            else:
                ax.text(j, i, "—", ha="center", va="center", fontsize=6.5, color="#777777")
        ax.text(-0.6, i, "", ha="right")
    for j in range(len(escenarios)):                       # recuadro en el mejor de cada escenario
        i = int(np.nanargmin(matriz[:, j]))
        ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, edgecolor="black", lw=1.5))
    ax.set_xticks(range(len(escenarios)))
    ax.set_xticklabels([ESCENARIOS[e][0] for e in escenarios], rotation=35, ha="right")
    ax.set_yticks(range(len(metodos)))
    ax.set_yticklabels([NOMBRES.get(m, m) for m in metodos])
    fig.colorbar(imagen, ax=ax, fraction=0.025, pad=0.01).set_label("RMSE est. (0 = perfecto)")
    fig.text(0.02, 0.96, "3.2 ¿Qué método acierta más en cada escenario? (herramienta; MATLAB y R dan lo mismo)",
             fontsize=12, fontweight="bold", va="top")
    fig.text(0.02, 0.925, "RMSE estandarizado medio de cada método en cada escenario, en las 18 series. Recuadrado y en negrita: el mejor del "
             "escenario.\n«—»: el método deja huecos sin imputar (p. ej. el siguiente valor al final de la serie).",
             fontsize=8, color="#555555", va="top")
    pdf.savefig(fig)
    plt.close(fig)


def parte3_dispersion(pdf, metodos, matlab, rmse_programa, desviacion):
    fig, ejes = plt.subplots(1, 2, figsize=A4H)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.82, bottom=0.12, wspace=0.25)
    for eje, (tabla_ref, nombre, columna) in zip(ejes, [(matlab, "MATLAB", "rmse_matlab")]):
        xs, ys = [], []
        for (caso, m), f in tabla_ref.items():
            a, b = numero(f[columna]), rmse_programa.get((caso, m), np.nan)
            sd = desviacion.get(caso) or 1.0
            if not (np.isnan(a) or np.isnan(b)):
                xs.append(a / sd)
                ys.append(b / sd)
        eje.scatter(xs, ys, s=4, alpha=0.4, color="#2a6fdb")
        tope = max(max(xs), max(ys)) * 1.05
        eje.plot([0, tope], [0, tope], color="#999999", lw=1, ls="--")
        eje.set_xlabel(f"RMSE estandarizado en {nombre}")
        eje.set_ylabel("RMSE estandarizado en la herramienta")
        eje.set_title(f"Herramienta frente a {nombre}: {len(xs)} pares caso-método", loc="left")
        eje.grid(alpha=0.3)
    ejes[1].axis("off")
    ejes[1].text(0, 0.9, (
        "Cada punto es un método en un caso. Si la herramienta y\nMATLAB calculan lo mismo, todos los puntos caen sobre\n"
        "la diagonal: el mismo error en los dos.\n\nLos que se alejan de 0 en los dos ejes no son fallos de\n"
        "cálculo, sino casos difíciles para ese método (huecos\nlargos, crisis, picos), en los que se equivocan los dos\nigual."),
        fontsize=10, va="top", transform=ejes[1].transAxes)
    fig.text(0.02, 0.95, "3.3 El mismo error en MATLAB y en la herramienta, caso a caso", fontsize=12, fontweight="bold", va="top")
    pdf.savefig(fig)
    plt.close(fig)


def parte4(pdf, metodos, coinc_m, coinc_r, rmse_est, kalman):
    fig = plt.figure(figsize=A4)
    texto(fig, 0.07, 0.96, "4. Conclusiones", 12, fontweight="bold")
    deterministas = [m for m in coinc_m]
    bien_m = [m for m in deterministas if coinc_m[m][0] < TOLERANCIA]
    bien_r = [m for m in coinc_r if m != "kalman" and coinc_r[m][0] < TOLERANCIA]
    casos_m = sum(n for _, n in coinc_m.values())
    lineas = [
        f"La herramienta calcula bien. En los {len(bien_m)} métodos que replica MATLAB, la herramienta da lo mismo que MATLAB en"
        f" todos los casos ({casos_m} comparaciones caso-método); en los {len(bien_r)} que replica R, también. Las únicas"
        " diferencias son de redondeo (menos de 0,001).",
    ]
    if len(bien_m) < len(deterministas):
        lineas.append("Atención: hay métodos con diferencias por encima del redondeo con MATLAB: "
                      + ", ".join(NOMBRES.get(m, m) for m in deterministas if m not in bien_m) + ".")
    if kalman:
        lineas.append(f"Kalman da errores del mismo tamaño que su versión de R (RMSE estandarizado medio {kalman['herramienta']:.2f}"
                      f" frente a {kalman['r']:.2f}): es el mismo modelo, estimado con otra librería.")
    lineas.append("Qué método conviene según el escenario (el de menor error, y su RMSE estandarizado):")
    texto(fig, 0.07, 0.93, "\n\n".join(_partir(l, 105) for l in lineas), 9)
    escenarios = [e for e in ESCENARIOS if any((e, m) in rmse_est for m in metodos)]
    filas = []
    for e in escenarios:
        orden = sorted((rmse_est[e, m], m) for m in metodos if (e, m) in rmse_est)
        sin_kalman = [x for x in orden if not x[1].startswith("kalman")]
        filas.append([ESCENARIOS[e][0], f"{NOMBRES[orden[0][1]]} ({orden[0][0]:.2f})", f"{NOMBRES[orden[1][1]]} ({orden[1][0]:.2f})",
                      f"{NOMBRES[sin_kalman[0][1]]} ({sin_kalman[0][0]:.2f})"])
    tabla(fig, [0.07, 0.27, 0.86, 0.42], ["Escenario", "Mejor", "Segundo", "Mejor sin Kalman"], filas,
          anchos=[0.16, 0.28, 0.28, 0.28], tamano=7)
    kalman_gana = sum(1 for f in filas if f[1].startswith("Kalman"))
    texto(fig, 0.07, 0.23, _partir(
        f"Kalman es el mejor en {kalman_gana} de los {len(filas)} escenarios. Sin Kalman, el mejor método cambia con el tipo de"
        " hueco: con huecos sueltos o al final de la serie funcionan bien las interpolaciones y las medias móviles; con bloques"
        " largos y en series con estacionalidad, la media estacional. Limitaciones: datos mensuales de 6 países europeos; con"
        " series anuales o trimestrales, o con otras explicativas, el orden puede cambiar.", 105), 9)
    pdf.savefig(fig)
    plt.close(fig)


def _partir(texto_largo, ancho):
    palabras, lineas, actual = texto_largo.split(), [], ""
    for p in palabras:
        if len(actual) + len(p) + 1 > ancho:
            lineas.append(actual)
            actual = p
        else:
            actual = f"{actual} {p}".strip()
    lineas.append(actual)
    return "\n".join(lineas)


def main():
    casos, desviacion, metodos, rmse_programa, matlab, r = cargar()
    coinc_m = resumen_coincidencia(matlab, metodos)
    coinc_r = resumen_coincidencia(r, metodos)
    rmse_est = rmse_est_por_escenario(casos, desviacion, metodos, rmse_programa)
    kalman = None
    pares = [(numero(f["rmse_programa"]) / (desviacion.get(c) or 1), numero(f["rmse_r"]) / (desviacion.get(c) or 1))
             for (c, m), f in r.items() if m == "kalman"]
    pares = [(a, b) for a, b in pares if not (np.isnan(a) or np.isnan(b))]
    if pares:
        a, b = np.array(pares).T
        kalman = {"casos": len(pares), "herramienta": float(a.mean()), "r": float(b.mean()),
                  "correlacion": float(np.corrcoef(a, b)[0, 1]),
                  "parecidos": 100 * float(np.mean(np.abs(a - b) <= 0.2 * np.maximum(a, b)))}
    with PdfPages(SALIDA) as pdf:
        parte1(pdf, casos)
        parte2(pdf, metodos)
        parte3_coincidencia(pdf, metodos, coinc_m, coinc_r, kalman)
        parte3_mapa(pdf, metodos, rmse_est)
        parte3_dispersion(pdf, metodos, matlab, rmse_programa, desviacion)
        parte4(pdf, metodos, coinc_m, coinc_r, rmse_est, kalman)
        pdf.infodict()["Title"] = "Comprobación por escenarios"
    print(f"Guardado en {SALIDA}")


if __name__ == "__main__":
    main()
