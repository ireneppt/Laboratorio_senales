"""Informe completo en PDF de todo lo hecho para comprobar la herramienta de imputación: proceso, datos, escenarios,
comprobaciones (referencias, MATLAB, R), precisión con datos reales frente a HyperImpute y PyPOTS, y qué método conviene
en cada escenario y por qué.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas):
    C:\\vb\\Scripts\\python.exe benchmark/informe_completo.py
Escribe benchmark/informe_completo.pdf. Solo lee resultados ya calculados:
- benchmark/comprobacion/<caso>_*.csv            (comprobación a mano en MATLAB y R, 3 casos)
- benchmark/comprobacion/escenarios/*.csv        (comprobación por escenarios en MATLAB y R, 972 casos)
- benchmark/resultados/hyperimpute_*.csv         (precisión: herramienta + HyperImpute, 14 escenarios)
- benchmark/resultados/pypots_criba_*.csv        (criba de PyPOTS)
"""
import csv
import datetime
import os
import sys
import textwrap
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
import informe_escenarios as ie  # noqa: E402

COMPROBACION = os.path.join(CARPETA, "comprobacion")
RESULTADOS = os.path.join(CARPETA, "resultados")
SALIDA = os.path.join(CARPETA, "informe_completo.pdf")

A4 = (8.27, 11.69)
IZQ, ANCHO = 0.07, 0.86
ARRIBA, ABAJO = 0.95, 0.06
AZUL, AZUL_CLARO, GRIS, GRIS_OSCURO, NARANJA, ROJO_T = "#2a6fdb", "#8fb4ee", "#a3a3a3", "#555555", "#d9600f", "#c0392b"
VERDE, ROJO, GRIS_F, AMARILLO = "#d9f0d9", "#f6d5d5", "#eeeeee", "#fbf1d0"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.titleweight": "bold", "font.family": "DejaVu Sans"})

ESCENARIOS = {k: v for k, v in ie.ESCENARIOS.items()}
LARGO = {
    "puntos_al_azar": "Meses sueltos al azar (MCAR)", "puntos_mar": "Meses sueltos, más cuando el paro es alto (MAR)",
    "puntos_mnar_bajos": "Meses sueltos, más cuando la serie está baja (MNAR)", "bloque_3": "Bloque de 3 meses",
    "bloque_6": "Bloque de 6 meses", "bloque_12": "Bloque de 12 meses", "crisis_2008": "Crisis de 2008 (2008-09 a 2009-08)",
    "confinamiento_2020": "Confinamiento de 2020 (2020-03 a 2020-08)", "ultimos_6_meses": "Últimos 6 meses (2024-07 a 2024-12)",
    "pg_mcar": "PyGrinder: al azar (MCAR)", "pg_mar_logistico": "PyGrinder: según las explicativas (MAR)",
    "pg_mnar_valor": "PyGrinder: faltan los valores más altos (MNAR)", "pg_mnar_tiempo": "PyGrinder: más en una época (MNAR)",
    "pg_secuencias": "PyGrinder: tramos seguidos de 6 meses",
}
NOMBRES = dict(ie.NOMBRES)
NOMBRES.update({"kalman": "Kalman", "kalman_explicativas": "Kalman con explicativas"})
SERIES = {"comercio_minorista": "Comercio minorista", "produccion_industrial": "Producción industrial", "paro": "Paro"}
PAISES = {"ES": "España", "DE": "Alemania", "FR": "Francia", "IT": "Italia", "PT": "Portugal", "NL": "Países Bajos"}


def nombre(m):
    if m.startswith("hi_"):
        return "HyperImpute: " + m[3:]
    if m.startswith("pp_"):
        return "PyPOTS: " + m[3:]
    return NOMBRES.get(m, m)


def num(v, d=2):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "—"
    return f"{v:.{d}f}".replace(".", ",")


def color_origen(m):
    if m.startswith("kalman"):
        return AZUL
    if m.startswith("hi_"):
        return NARANJA
    if m.startswith("pp_"):
        return "#8e44ad"
    return GRIS


# =============================================================== maquetación

class Informe:
    """Va colocando títulos, párrafos, tablas y gráficos en páginas A4, saltando de página cuando no cabe."""

    def __init__(self, pdf):
        self.pdf, self.fig, self.pagina = pdf, None, 0
        self.nueva()

    def nueva(self):
        if self.fig is not None:
            self._cerrar()
        self.fig = plt.figure(figsize=A4)
        self.pagina += 1
        self.y = ARRIBA

    def _cerrar(self):
        self.fig.text(IZQ, 0.025, "Validación de la herramienta de imputación · Laboratorio de señales", fontsize=6.5,
                      color="#999999")
        self.fig.text(IZQ + ANCHO, 0.025, str(self.pagina), fontsize=7, color="#999999", ha="right")
        self.pdf.savefig(self.fig)
        if os.environ.get("INFORME_PNG"):                      # para revisar las páginas como imágenes
            self.fig.savefig(os.path.join(os.environ["INFORME_PNG"], f"p{self.pagina:02d}.png"), dpi=70)
        plt.close(self.fig)
        self.fig = None

    def cerrar(self):
        self._cerrar()

    def sitio(self, alto):
        if self.y - alto < ABAJO:
            self.nueva()

    @staticmethod
    def _alto_linea(tam):
        return tam * 1.42 / 72 / A4[1]

    @staticmethod
    def _caracteres(tam, ancho=ANCHO, negrita=False):
        return int(ancho * A4[0] * 72 / (tam * (0.63 if negrita else 0.6)))

    def titulo(self, t, nivel=1, pagina_nueva=True):
        tam = {0: 20, 1: 15, 2: 11.5, 3: 9.5}[nivel]
        if nivel == 1 and pagina_nueva and self.y < ARRIBA - 0.01:
            self.nueva()
        lineas = textwrap.wrap(t, self._caracteres(tam, negrita=True))
        alto = self._alto_linea(tam) * 1.2 * len(lineas)
        self.sitio(alto + 0.06 if nivel >= 2 or not pagina_nueva else alto)
        if nivel >= 2 or not pagina_nueva:
            self.y -= 0.008 if nivel >= 2 else 0.02
        self.fig.text(IZQ, self.y, "\n".join(lineas), fontsize=tam, fontweight="bold", va="top", linespacing=1.2,
                      color="#1a1a1a" if nivel < 3 else "#333333")
        self.y -= alto + (0.008 if nivel <= 1 else 0.004)

    def parrafo(self, t, tam=8.8, color="#1a1a1a", sangria=0.0, primera="", negrita=False, despues=0.008):
        ancho = ANCHO - sangria
        envolver = textwrap.TextWrapper(self._caracteres(tam, ancho, negrita), initial_indent=primera,
                                        subsequent_indent=" " * len(primera))
        lineas = envolver.wrap(t)
        h = self._alto_linea(tam)
        while lineas:
            cabe = max(1, int((self.y - ABAJO) / h))
            if cabe < 2 and len(lineas) > 1:
                self.nueva()
                continue
            trozo, lineas = lineas[:cabe], lineas[cabe:]
            self.fig.text(IZQ + sangria, self.y, "\n".join(trozo), fontsize=tam, va="top", color=color,
                          linespacing=1.42 * 0.86 / 0.86, fontweight="bold" if negrita else "normal")
            self.y -= h * len(trozo)
            if lineas:
                self.nueva()
        self.y -= despues

    def vinetas(self, items, tam=8.8):
        for it in items:
            self.parrafo(it, tam, sangria=0.015, primera="•  ", despues=0.004)
        self.y -= 0.004

    def numerada(self, items, tam=8.8):
        for i, it in enumerate(items, 1):
            self.parrafo(it, tam, sangria=0.015, primera=f"{i}.  ", despues=0.004)
        self.y -= 0.004

    def nota(self, t):
        self.parrafo(t, 7.5, color=GRIS_OSCURO)

    def tabla(self, cabecera, filas, anchos=None, colores=None, tam=7.2, alineacion=None, negrita_col0=False):
        n = len(cabecera)
        anchos = anchos or [1 / n] * n
        total = sum(anchos)
        anchos = [a / total * ANCHO for a in anchos]
        alineacion = alineacion or ["left" if j == 0 or any(len(str(f[j])) > 30 for f in filas) else "center"
                                    for j in range(n)]
        h_linea = tam * 1.3 / 72 / A4[1]
        relleno = tam * 0.75 / 72 / A4[1]

        def partir(celda, ancho):
            texto_celda = str(celda)
            salida = []
            for trozo in texto_celda.split("\n"):
                salida += textwrap.wrap(trozo, max(4, self._caracteres(tam, ancho) - 2)) or [""]
            return salida

        def pintar_fila(valores, fondo, negrita):
            partes = [partir(v, a) for v, a in zip(valores, anchos)]
            alto = max(len(p) for p in partes) * h_linea + relleno
            x = IZQ
            for j, (p, a) in enumerate(zip(partes, anchos)):
                c = fondo[j] if isinstance(fondo, list) else fondo
                self.fig.patches.append(Rectangle((x, self.y - alto), a, alto, transform=self.fig.transFigure,
                                                  facecolor=c, edgecolor="#cccccc", lw=0.5))
                if alineacion[j] == "left":
                    xt, ha = x + 0.004, "left"
                elif alineacion[j] == "right":
                    xt, ha = x + a - 0.004, "right"
                else:
                    xt, ha = x + a / 2, "center"
                self.fig.text(xt, self.y - relleno / 2, "\n".join(p), fontsize=tam, va="top", ha=ha, linespacing=1.3 * 0.95,
                              fontweight="bold" if negrita or (negrita_col0 and j == 0) else "normal")
                x += a
            self.y -= alto

        def alto_de(valores):
            return max(len(partir(v, a)) for v, a in zip(valores, anchos)) * h_linea + relleno

        self.sitio(alto_de(cabecera) + (alto_de(filas[0]) if filas else 0))
        pintar_fila(cabecera, GRIS_F, True)
        for i, fila in enumerate(filas):
            if self.y - alto_de(fila) < ABAJO:
                self.nueva()
                pintar_fila(cabecera, GRIS_F, True)
            fondo = colores[i] if colores else "white"
            pintar_fila(fila, fondo, False)
        self.y -= 0.012

    def grafico(self, alto, dibujar):
        self.sitio(alto)
        caja = [IZQ, self.y - alto, ANCHO, alto]
        dibujar(self.fig, caja)
        self.y -= alto + 0.012


def ejes_en(fig, caja, izq=0.08, der=0.02, arriba=0.08, abajo=0.12):
    x, y, w, h = caja
    return fig.add_axes([x + w * izq, y + h * abajo, w * (1 - izq - der), h * (1 - arriba - abajo)])


def limpiar(ax):
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.grid(alpha=0.25)


# =============================================================== datos

def leer_csv(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cargar_todo():
    d = {}
    d["global"] = pd.read_csv(os.path.join(RESULTADOS, "hyperimpute_resumen_global.csv"))
    d["series"] = pd.read_csv(os.path.join(RESULTADOS, "hyperimpute_resumen.csv"))
    d["detalle"] = pd.read_csv(os.path.join(RESULTADOS, "hyperimpute_detalle.csv"),
                               usecols=["pais", "explicada", "escenario", "repeticion", "metodo", "segundos", "rmse_est"])
    d["pp_global"] = pd.read_csv(os.path.join(RESULTADOS, "pypots_criba_resumen_global.csv"))
    d["pp_detalle"] = pd.read_csv(os.path.join(RESULTADOS, "pypots_criba_detalle.csv"),
                                  usecols=["metodo", "segundos"])
    # entrada de la comprobación por escenarios: para dibujar los huecos de cada escenario en una serie
    casos = pd.read_csv(os.path.join(COMPROBACION, "escenarios", "casos.csv"))
    d["casos_esc"] = casos
    entrada = pd.read_csv(os.path.join(COMPROBACION, "escenarios", "entrada.csv"),
                          usecols=["caso", "t", "fecha", "original", "con_huecos"])
    d["entrada_esc"] = entrada
    # comprobación a mano (3 casos)
    manual = {}
    for caso in ("meses_sueltos", "bloque_6", "crisis_2008"):
        manual[caso] = {
            "entrada": pd.read_csv(os.path.join(COMPROBACION, f"{caso}_entrada.csv")),
            "matlab": pd.read_csv(os.path.join(COMPROBACION, f"{caso}_comparacion.csv")),
            "r": pd.read_csv(os.path.join(COMPROBACION, f"{caso}_aleatorios_comparacion.csv")),
            "kalman": pd.read_csv(os.path.join(COMPROBACION, f"{caso}_kalman_comparacion.csv")),
        }
    d["manual"] = manual
    # comprobación por escenarios en MATLAB y R
    casos_d, desviacion, metodos, rmse_programa, matlab, r = ie.cargar()
    d["esc"] = dict(casos=casos_d, desviacion=desviacion, metodos=metodos, rmse_programa=rmse_programa, matlab=matlab, r=r,
                    coinc_m=ie.resumen_coincidencia(matlab, metodos), coinc_r=ie.resumen_coincidencia(r, metodos))
    pares = [(ie.numero(f["rmse_programa"]) / (desviacion.get(c) or 1), ie.numero(f["rmse_r"]) / (desviacion.get(c) or 1))
             for (c, m), f in r.items() if m == "kalman"]
    pares = np.array([(a, b) for a, b in pares if not (np.isnan(a) or np.isnan(b))])
    d["esc"]["kalman"] = {"casos": len(pares), "herramienta": float(pares[:, 0].mean()), "r": float(pares[:, 1].mean()),
                          "correlacion": float(np.corrcoef(pares[:, 0], pares[:, 1])[0, 1]),
                          "gana_herr": 100 * float(np.mean(pares[:, 0] < pares[:, 1]))}
    return d


def mascara(d, escenario, pais="ES", explicada="comercio_minorista", rep=0):
    c = d["casos_esc"]
    fila = c[(c.pais == pais) & (c.explicada == explicada) & (c.escenario == escenario) & (c.repeticion == rep)]
    e = d["entrada_esc"][d["entrada_esc"].caso == int(fila.caso.iat[0])]
    return e, e.con_huecos.isna().values & e.original.notna().values


# =============================================================== gráficos

def g_proceso(fig, caja):
    x0, y0, w, h = caja
    pasos = [
        ("1. Tests contra\nreferencias", "244 tests automáticos:\ncada método frente a\nscipy, pandas,\nstatsmodels y R (norm)", "¿Hace bien la cuenta?"),
        ("2. Comprobación\na mano", "MATLAB (15 métodos) y R\n(2 aleatorios + Kalman)\nen 3 casos de España,\nsin mirar el programa", "¿Lo confirma alguien\nque no escribió el código?"),
        ("3. Comprobación\npor escenarios", "Los mismos huecos del\nbanco de pruebas en\nMATLAB y R: 972 casos\n(18 series × 14 escenarios)", "¿Coincide en todos\nlos tipos de hueco?"),
        ("4. Precisión con\ndatos reales", "Quitar datos conocidos,\nimputar y medir el error.\nHerramienta frente a\nHyperImpute y PyPOTS", "¿Qué método acierta\nmás en cada caso?"),
    ]
    ancho = w / 4 * 0.84
    hueco = (w - 4 * ancho) / 3
    for i, (cab, cuerpo, pregunta) in enumerate(pasos):
        x = x0 + i * (ancho + hueco)
        fig.patches.append(FancyBboxPatch((x, y0 + h * 0.25), ancho, h * 0.7, boxstyle="round,pad=0.004,rounding_size=0.01",
                                          transform=fig.transFigure, facecolor="#eef3fc", edgecolor=AZUL, lw=1))
        fig.text(x + ancho / 2, y0 + h * 0.91, cab, ha="center", va="top", fontsize=8.5, fontweight="bold", color=AZUL)
        fig.text(x + ancho / 2, y0 + h * 0.64, cuerpo, ha="center", va="top", fontsize=6.8, linespacing=1.35)
        fig.text(x + ancho / 2, y0 + h * 0.2, pregunta, ha="center", va="top", fontsize=6.8, style="italic", color=GRIS_OSCURO)
        if i < 3:
            fig.patches.append(FancyArrowPatch((x + ancho + 0.003, y0 + h * 0.6), (x + ancho + hueco - 0.003, y0 + h * 0.6),
                                               transform=fig.transFigure, arrowstyle="-|>", mutation_scale=10, color=AZUL))


def g_series_espana(d):
    def dibujar(fig, caja):
        x, y, w, h = caja
        explicadas = list(SERIES)
        for i, ex in enumerate(explicadas):
            casos = d["casos_esc"]
            fila = casos[(casos.pais == "ES") & (casos.explicada == ex) & (casos.escenario == "bloque_6") & (casos.repeticion == 0)]
            e = d["entrada_esc"][d["entrada_esc"].caso == int(fila.caso.iat[0])]
            ax = fig.add_axes([x + w * 0.07, y + h * (1 - (i + 1) / 3) + h * 0.06, w * 0.91, h / 3 - h * 0.1])
            fechas = pd.to_datetime(e.fecha)
            ax.plot(fechas, e.original, color=AZUL, lw=0.9)
            ax.set_title(f"{SERIES[ex]} (España)", loc="left", fontsize=8)
            ax.xaxis.set_major_locator(mdates.YearLocator(2))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
            limpiar(ax)
    return dibujar


def g_mascaras(d):
    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.38, der=0.02, arriba=0.02, abajo=0.08)
        escenarios = list(ESCENARIOS)
        for i, esc in enumerate(escenarios):
            e, quitado = mascara(d, esc)
            t = np.arange(len(quitado))
            ax.plot([0, len(t) - 1], [i, i], color="#dddddd", lw=5, solid_capstyle="butt")
            ax.scatter(t[quitado], np.full(quitado.sum(), i), marker="|", s=60, color=ROJO_T, lw=1.6)
        ax.set_yticks(range(len(escenarios)))
        ax.set_yticklabels([LARGO[e] for e in escenarios], fontsize=6.5)
        ax.invert_yaxis()
        anios = list(range(2005, 2025, 2))
        ax.set_xticks([(a - 2005) * 12 for a in anios])
        ax.set_xticklabels(anios, fontsize=7)
        ax.set_xlim(-2, 241)
        for lado in ("top", "right", "left"):
            ax.spines[lado].set_visible(False)
        ax.tick_params(axis="y", length=0)
    return dibujar


def g_caso_manual(caso, datos):
    entrada, matlab, kal = datos["entrada"], datos["matlab"], datos["kalman"]
    fechas = pd.to_datetime(entrada.fecha)
    hueco = entrada.con_huecos.isna().values
    idx = np.flatnonzero(hueco)
    zona = np.arange(max(0, idx[0] - 18), min(len(entrada), idx[-1] + 19))
    metodos = list(dict.fromkeys(matlab.metodo))

    def dibujar(fig, caja):
        x, y, w, h = caja
        cols, filas = 4, 4
        paneles = metodos + ["kalman"]
        for k, m in enumerate(paneles):
            fi, co = divmod(k, cols)
            ax = fig.add_axes([x + co * w / cols + w * 0.025, y + h * (1 - (fi + 1) / filas) + h * 0.035,
                               w / cols - w * 0.04, h / filas - h * 0.075])
            if caso == "meses_sueltos":
                ax.plot(fechas, entrada.original, color=GRIS, lw=0.6)
            else:
                ax.plot(fechas.iloc[zona], entrada.original.iloc[zona], color=GRIS, lw=0.8)
            hf = pd.to_datetime(entrada.fecha.iloc[idx])
            if m == "kalman":
                ax.plot(hf, kal["r"], "x", color="black", ms=4, label="R")
                ax.plot(hf, kal["statsmodels"], "o", mfc="none", mec=NARANJA, ms=4.5, label="herramienta")
                ax.set_title("Kalman (R frente a herramienta)", loc="left", fontsize=6.5)
            else:
                sub = matlab[matlab.metodo == m]
                ax.plot(hf, sub["mia"], "x", color="black", ms=4, label="MATLAB")
                ax.plot(hf, sub["programa"], "o", mfc="none", mec=NARANJA, ms=4.5, label="herramienta")
                ax.set_title(nombre(m), loc="left", fontsize=6.5)
            ax.tick_params(labelsize=5.5)
            ax.xaxis.set_major_locator(mdates.YearLocator(4 if caso == "meses_sueltos" else 1))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%y"))
            limpiar(ax)
            if k == 0:
                ax.legend(fontsize=5.5, frameon=False, loc="best")
    return dibujar


def g_aleatorios(datos):
    r, entrada = datos["r"], datos["entrada"]

    def dibujar(fig, caja):
        x, y, w, h = caja
        for i, m in enumerate(["regresion_estocastica", "imputacion_multiple"]):
            ax = fig.add_axes([x + i * w / 2 + w * 0.06, y + h * 0.15, w / 2 - w * 0.09, h * 0.72])
            sub = r[r.metodo == m].reset_index(drop=True)
            pos = np.arange(len(sub))
            ax.errorbar(pos - 0.15, sub.media_mia, yerr=1.96 * sub.sd_mia, fmt="x", color="black", ms=4, elinewidth=0.7,
                        capsize=2, label="R (200 imputaciones)")
            ax.errorbar(pos + 0.15, sub.media_programa, yerr=1.96 * sub.sd_programa, fmt="o", mfc="white", mec=NARANJA,
                        ecolor=NARANJA, ms=4, elinewidth=0.7, capsize=2, label="herramienta (200)")
            ax.plot(pos, sub.original, "_", color=AZUL, ms=9, mew=2, label="dato real")
            ax.set_xticks(pos)
            ax.set_xticklabels(sub.fecha, rotation=60, fontsize=5.5)
            ax.set_title(nombre(m) + ": media ± 95 %", loc="left", fontsize=7)
            limpiar(ax)
    return dibujar


def g_dispersion_matlab(esc):
    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.1, der=0.45, arriba=0.06, abajo=0.13)
        xs, ys = [], []
        for (caso, m), f in esc["matlab"].items():
            a, b = ie.numero(f["rmse_matlab"]), esc["rmse_programa"].get((caso, m), np.nan)
            sd = esc["desviacion"].get(caso) or 1.0
            if not (np.isnan(a) or np.isnan(b)):
                xs.append(a / sd)
                ys.append(b / sd)
        ax.scatter(xs, ys, s=3, alpha=0.35, color=AZUL)
        tope = max(max(xs), max(ys)) * 1.05
        ax.plot([0, tope], [0, tope], color="#999999", lw=1, ls="--")
        ax.set_xlabel("Error en MATLAB (RMSE estandarizado)")
        ax.set_ylabel("Error en la herramienta")
        ax.set_title(f"{len(xs)} pares caso-método", loc="left")
        limpiar(ax)
        ax2 = ejes_en(fig, caja, izq=0.62, der=0.02, arriba=0.06, abajo=0.13)
        xs, ys = [], []
        for (caso, m), f in esc["r"].items():
            if m != "kalman":
                continue
            a, b = ie.numero(f["rmse_r"]), ie.numero(f["rmse_programa"])
            sd = esc["desviacion"].get(caso) or 1.0
            if not (np.isnan(a) or np.isnan(b)):
                xs.append(a / sd)
                ys.append(b / sd)
        ax2.scatter(xs, ys, s=4, alpha=0.4, color=NARANJA)
        tope = max(max(xs), max(ys)) * 1.05
        ax2.plot([0, tope], [0, tope], color="#999999", lw=1, ls="--")
        ax2.set_xlabel("Error de Kalman en R (imputeTS)")
        ax2.set_ylabel("Error de Kalman en la herramienta")
        ax2.set_title(f"Kalman: {len(xs)} casos", loc="left")
        limpiar(ax2)
    return dibujar


def g_barras_ranking(valores, titulo_eje="Error medio (RMSE estandarizado; 0 = perfecto)", destacar=None, tope=None):
    """valores: lista (método, valor) ordenada de mejor a peor."""
    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.33, der=0.06, arriba=0.01, abajo=0.06)
        nombres_ = [nombre(m) for m, _ in valores]
        v = np.array([x for _, x in valores], dtype=float)
        limite = tope or np.nanmax(v) * 1.1
        y = np.arange(len(valores))
        ax.barh(y, np.minimum(v, limite), color=[color_origen(m) for m, _ in valores], height=0.72)
        for i, x in enumerate(v):
            texto = num(x)
            ax.text(min(x, limite) + limite * 0.008, i, texto + (" →" if x > limite else ""), va="center", fontsize=5.8)
        ax.set_yticks(y)
        ax.set_yticklabels(nombres_, fontsize=6)
        ax.invert_yaxis()
        ax.set_xlim(0, limite * 1.08)
        ax.set_xlabel(titulo_eje, fontsize=7)
        ax.tick_params(axis="x", labelsize=6)
        for lado in ("top", "right"):
            ax.spines[lado].set_visible(False)
        ax.grid(axis="x", alpha=0.25)
        if destacar:
            for i, (m, _) in enumerate(valores):
                if m in destacar:
                    ax.get_yticklabels()[i].set_fontweight("bold")
    return dibujar


def leyenda_colores(fig_inf, con_pypots=False):
    piezas = [("Kalman (herramienta)", AZUL), ("Resto de la herramienta", GRIS), ("HyperImpute", NARANJA)]
    if con_pypots:
        piezas = [("Kalman (herramienta)", AZUL), ("Resto de la herramienta", GRIS), ("PyPOTS", "#8e44ad")]

    def dibujar(fig, caja):
        x, y, w, h = caja
        for i, (t, c) in enumerate(piezas):
            xi = x + i * w / 3.2
            fig.patches.append(Rectangle((xi, y + h * 0.25), 0.012, h * 0.5, transform=fig.transFigure, facecolor=c))
            fig.text(xi + 0.017, y + h * 0.5, t, va="center", fontsize=7.5)
    fig_inf.grafico(0.018, dibujar)


def g_mapa(g, metodos, escenarios):
    matriz = np.array([[g.get((e, m), np.nan) for e in escenarios] for m in metodos])

    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.27, der=0.08, arriba=0.01, abajo=0.13)
        imagen = ax.imshow(np.clip(matriz, 0, 1.5), cmap="RdYlGn_r", vmin=0, vmax=1.5, aspect="auto")
        for i in range(len(metodos)):
            for j in range(len(escenarios)):
                v = matriz[i, j]
                ax.text(j, i, "—" if np.isnan(v) else num(v), ha="center", va="center", fontsize=4.6,
                        fontweight="bold" if not np.isnan(v) and v == np.nanmin(matriz[:, j]) else "normal")
        ax.set_xticks(range(len(escenarios)))
        ax.set_xticklabels([ESCENARIOS[e][0] for e in escenarios], rotation=50, ha="right", fontsize=6)
        ax.set_yticks(range(len(metodos)))
        ax.set_yticklabels([nombre(m) for m in metodos], fontsize=5.6)
        for t, m in zip(ax.get_yticklabels(), metodos):
            t.set_color(color_origen(m) if color_origen(m) != GRIS else "#222222")
        cax = fig.add_axes([caja[0] + caja[2] * 0.935, caja[1] + caja[3] * 0.3, caja[2] * 0.015, caja[3] * 0.5])
        fig.colorbar(imagen, cax=cax).set_label("RMSE est.", fontsize=6)
        cax.tick_params(labelsize=5.5)
    return dibujar


def g_resumen_escenarios(g):
    escenarios = list(ESCENARIOS)
    filas = []
    for e in escenarios:
        x = g[g.escenario == e]
        herr = x[(x.origen == "herramienta") & ~x.metodo.str.startswith("kalman")].rmse_est.min()
        hi = x[x.origen == "externo"].rmse_est.min()
        kx = x[x.metodo == "kalman_explicativas"].rmse_est.iat[0]
        k = x[x.metodo == "kalman"].rmse_est.iat[0]
        filas.append((e, kx, k, herr, hi))

    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.07, der=0.01, arriba=0.12, abajo=0.22)
        xs = np.arange(len(filas))
        w = 0.2
        series = [("Kalman con explicativas", AZUL, 1), ("Kalman", AZUL_CLARO, 2),
                  ("Mejor de la herramienta sin Kalman", GRIS, 3), ("Mejor de HyperImpute", NARANJA, 4)]
        for k, (et, c, col) in enumerate(series):
            vals = [f[col] for f in filas]
            barras = ax.bar(xs + (k - 1.5) * w, vals, w, color=c, label=et)
            for b, v in zip(barras, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.02, num(v), ha="center", va="bottom", fontsize=4.3, rotation=90)
        ax.set_xticks(xs)
        ax.set_xticklabels([ESCENARIOS[f[0]][0] for f in filas], rotation=40, ha="right", fontsize=6.5)
        ax.set_ylabel("RMSE estandarizado (0 = perfecto)", fontsize=7)
        ax.legend(fontsize=6.5, frameon=False, ncol=4, loc="upper left", bbox_to_anchor=(0, 1.13))
        ax.set_ylim(0, 2.25)
        limpiar(ax)
    return dibujar


def g_mini_mascara(d, esc):
    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.06, der=0.01, arriba=0.12, abajo=0.22)
        e, quitado = mascara(d, esc)
        fechas = pd.to_datetime(e.fecha)
        ax.plot(fechas, e.original, color=GRIS, lw=0.7)
        ax.plot(fechas[quitado], e.original[quitado], "o", color=ROJO_T, ms=2.6)
        ax.set_title("Ejemplo: comercio minorista de España, en rojo los datos quitados (repetición 1)", loc="left",
                     fontsize=6.8, fontweight="normal")
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.tick_params(labelsize=6)
        limpiar(ax)
    return dibujar


# =============================================================== textos por escenario

POR_QUE = {
    "puntos_al_azar": [
        "Con meses sueltos, cada hueco tiene datos justo antes y justo después. Por eso, sin Kalman, ganan los métodos que "
        "miran a los vecinos: la media móvil ponderada (0,56), la centrada (0,57) y la interpolación lineal (0,61).",
        "Kalman (0,20 a 0,22) se equivoca menos de la mitad porque, además de los vecinos, usa el mismo mes de otros años. "
        "Ejemplo: si falta diciembre en el comercio, la interpolación promedia noviembre y enero y se queda muy por debajo "
        "del pico de Navidad; Kalman sabe que en diciembre toca un pico.",
        "Media y mediana (0,96) ignoran el orden en el tiempo: imputan lo mismo en enero que en diciembre. La regresión "
        "(0,71) depende de que las explicativas sigan el mes a mes de la serie, y aquí lo siguen poco.",
    ],
    "puntos_mar": [
        "Los huecos son más probables cuando el paro es alto, pero el orden es casi igual que al azar: Kalman con "
        "explicativas 0,20, media móvil ponderada 0,58, interpolación 0,63.",
        "Los métodos basados en el tiempo apenas notan el mecanismo, porque imputan cada hueco con sus vecinos y no con el "
        "promedio de todo lo conocido.",
    ],
    "puntos_mnar_bajos": [
        "Faltan sobre todo los meses en que la propia serie está baja. Todo empeora, y más los métodos que usan el promedio "
        "de lo conocido (media 1,47): lo que queda está sesgado hacia arriba, así que imputan demasiado alto.",
        "Kalman con explicativas gana aquí con más margen sobre Kalman sin ellas (0,33 frente a 0,42): las otras series del "
        "país avisan de que la serie está en un momento bajo. Sin Kalman, la mejor es la media estacional (0,89).",
    ],
    "bloque_3": [
        "En un bloque, los vecinos quedan más lejos. Con 3 meses todavía funcionan las medias móviles (0,52) y la "
        "interpolación (0,55), pero la media estacional ya pasa delante (0,47): copia el patrón de los mismos meses de "
        "otros años.",
        "Kalman (0,18 a 0,19) combina las dos cosas: el nivel de los meses cercanos y la estacionalidad.",
    ],
    "bloque_6": [
        "Con 6 meses seguidos, la interpolación traza una recta entre los dos bordes y borra la estacionalidad (0,71). La "
        "media estacional es claramente la mejor sin Kalman (0,48), y Kalman la mejora a menos de la mitad (0,20).",
        "La spline cúbica se dispara (1,33): en un tramo largo sin datos, la curva de grado 3 oscila y se aleja de la "
        "serie. HyperImpute (missforest, 0,57) queda por detrás de la media estacional porque no sabe qué mes es cada fila.",
    ],
    "bloque_12": [
        "Un año entero sin datos. El orden es el de los 6 meses: Kalman 0,25, media estacional 0,50, missforest 0,61.",
        "La spline es la peor de la herramienta (1,77). Media y mediana (0,81) quedan por delante de ella: en huecos largos, "
        "un método sencillo que no inventa curvas es más seguro.",
    ],
    "crisis_2008": [
        "Un bloque de 12 meses en pleno cambio de tendencia (tras la caída de Lehman Brothers). Ningún método ve la caída "
        "por dentro del hueco. El que más se acerca es Kalman (0,44), seguido de la media estacional (0,71).",
        "La spline (2,87) es el peor resultado de todo el estudio: prolonga la pendiente de los bordes y la curva se va "
        "muy lejos. Regresión y EM (0,89 a 0,90) ayudan poco, aunque las explicativas también cayeron: la relación entre "
        "estas series es débil.",
    ],
    "confinamiento_2020": [
        "El hundimiento de abril de 2020 no tiene precedentes en la serie: ningún método puede adivinarlo y todos superan "
        "0,8. Kalman con explicativas (0,83) es el único que mejora claramente al resto, porque las otras series del país "
        "también se hundieron. Kalman sin explicativas (0,99) empata con la media estacional (1,01).",
        "Regresión y EM son de los peores (1,67 a 1,69): extrapolan una relación entre series que en 2020 se rompió. Sus "
        "intervalos del 95 % solo cubren el 56 % de los datos reales, y los de Kalman, el 38 %. En un shock así, ningún "
        "intervalo es fiable.",
    ],
    "ultimos_6_meses": [
        "Al final de la serie no hay datos posteriores. El siguiente valor no puede imputar, y las interpolaciones, las "
        "medias móviles y el último valor repiten el último dato conocido: por eso empatan en 0,64.",
        "Kalman (0,30) proyecta la tendencia y la estacionalidad hacia delante, como una previsión: es el único método que "
        "trata bien el nowcasting. Es el único escenario en que un método de HyperImpute (sinkhorn, 0,62) adelanta por poco "
        "a lo mejor de la herramienta sin Kalman.",
    ],
    "pg_mcar": [
        "Como los meses sueltos propios, pero generados con PyGrinder y pudiendo caer también en los extremos de la serie. "
        "El resultado es casi idéntico (Kalman 0,20, media móvil ponderada 0,58): confirma lo anterior con un generador de "
        "huecos externo.",
    ],
    "pg_mar_logistico": [
        "Los huecos dependen de las explicativas (un modelo logístico de PyGrinder). El orden no cambia: Kalman con "
        "explicativas 0,23, Kalman 0,28, media móvil ponderada 0,60, interpolación 0,62.",
    ],
    "pg_mnar_valor": [
        "Faltan los valores más altos de la serie: es el escenario más difícil, con errores por encima de 1,6 en todo salvo "
        "Kalman. Los huecos caen en los picos (por ejemplo, los diciembres del comercio) y casi todos los métodos imputan "
        "hacia abajo, porque solo ven datos más bajos.",
        "Kalman (0,65 a 0,69) reduce el error a menos de la mitad, porque la estacionalidad le dice que en esos meses toca "
        "un pico. Sin Kalman, lo mejor es el siguiente valor (1,60). Los intervalos de regresión y EM cubren solo el 26 % de "
        "los datos reales; los de Kalman, el 65 a 70 %.",
    ],
    "pg_mnar_tiempo": [
        "Faltan más datos en una época del año (septiembre y octubre). Al ser huecos sueltos, vuelven a ganar los métodos "
        "de vecinos (media móvil ponderada 0,46, siguiente valor 0,47) y Kalman (0,19 a 0,20).",
    ],
    "pg_secuencias": [
        "Tramos de 6 meses seguidos repartidos por la serie, un 10 % en total. Se comporta como los bloques: Kalman 0,21; "
        "sin Kalman, la media móvil (0,61) y la media estacional (0,68). La spline vuelve a dispararse (1,45).",
    ],
}


# =============================================================== secciones

def portada(inf):
    inf.y = 0.8
    inf.fig.text(IZQ, inf.y, "Validación de la herramienta\nde imputación", fontsize=26, fontweight="bold", va="top")
    inf.fig.text(IZQ, inf.y - 0.11, "Informe completo del banco de pruebas: comprobación de los cálculos, precisión con\n"
                 "datos reales y comparación con HyperImpute y PyPOTS", fontsize=11, color=GRIS_OSCURO, va="top")
    inf.fig.text(IZQ, inf.y - 0.17, f"Laboratorio de señales · {datetime.date.today().strftime('%d/%m/%Y')}", fontsize=9,
                 color=GRIS_OSCURO, va="top")
    inf.y = 0.55
    inf.titulo("Contenido", 2)
    inf.numerada([
        "Resumen y veredicto", "Qué se ha hecho y cómo", "Cómo se mide el error", "Datos y variables",
        "Los 14 escenarios de huecos", "Los métodos comparados", "Comprobación 1: tests contra referencias",
        "Comprobación 2: a mano en MATLAB y R (3 casos)", "Comprobación 3: por escenarios en MATLAB y R (972 casos)",
        "Precisión con datos reales: la herramienta frente a HyperImpute", "Escenario a escenario: qué gana y por qué",
        "Por tipo de serie", "Intervalos de confianza y tiempo de cálculo", "PyPOTS: criba de 46 modelos",
        "Qué método usar en cada caso", "Limitaciones", "Siguientes pasos", "Anexo: archivos y cómo repetirlo",
    ], tam=9.5)


def resumen(inf, d):
    inf.titulo("1. Resumen y veredicto")
    inf.parrafo("La herramienta calcula bien y, con Kalman, imputa mejor que todas las alternativas probadas. Los 19 "
                "métodos dan lo mismo que MATLAB, R y las librerías de referencia, y en datos reales Kalman se equivoca "
                "entre 2 y 3 veces menos que cualquier otro método, propio o externo.", 10, negrita=True)
    g = d["global"]
    media = g.groupby("metodo").rmse_est.mean()
    inf.vinetas([
        "¿Calcula bien? Sí. 244 tests automáticos contra scipy, pandas, statsmodels y R pasan; MATLAB coincide en los 15 "
        "métodos deterministas en 972 casos (diferencia máxima 0,00005, que es redondeo); R coincide en los 6 que replica; "
        "los 2 métodos aleatorios sacan la misma distribución que R.",
        f"¿Qué método acierta más? Kalman con explicativas, en 14 de los 14 escenarios o empatado con Kalman sin "
        f"explicativas. Su error medio es {num(media['kalman_explicativas'])}, frente a {num(media['media_movil_pond'])} "
        f"del mejor método sencillo (media móvil ponderada) y {num(media['hi_sklearn_missforest'])} del mejor de "
        f"HyperImpute (missforest).",
        "¿Y sin Kalman? El método que conviene depende del hueco: meses sueltos → medias móviles o interpolación; bloques y "
        "series estacionales → media estacional; final de la serie → último valor. Así, la herramienta gana a HyperImpute "
        "en 13 de 14 escenarios.",
        "¿Frente a las redes neuronales de PyPOTS? En la criba (46 modelos), ninguno mejora a Kalman. El mejor, FreTS, "
        "empata con la media estacional en meses sueltos (0,42 frente a 0,43) y pierde en bloques (0,64 frente a 0,51). "
        "Con 240 datos por serie, las redes no tienen bastante para aprender.",
        "¿Qué evitar? La spline cúbica en huecos largos (2,87 en la crisis de 2008, el peor resultado del estudio) y la "
        "media o la mediana cuando faltan valores extremos. Regresión y EM se rompen cuando cambia la relación entre "
        "series (confinamiento: 1,67).",
        "¿Dónde no hay buen método? En shocks sin precedentes (confinamiento de 2020): todos superan 0,8 y los intervalos "
        "del 95 % cubren menos de la mitad de los datos reales.",
    ])
    inf.titulo("Kalman frente a lo mejor de cada grupo, escenario a escenario", 3)
    inf.grafico(0.3, g_resumen_escenarios(g))
    inf.nota("RMSE estandarizado medio en las 18 series (6 países × comercio, producción industrial y paro), 5 repeticiones "
             "en los escenarios al azar. Más bajo es mejor. «Mejor sin Kalman» y «mejor de HyperImpute» son, en cada "
             "escenario, el método con menos error de ese grupo, así que pueden ser métodos distintos en cada barra. "
             "Los 5 últimos escenarios los genera PyGrinder, la librería de huecos de PyPOTS: al azar (MCAR), según las "
             "explicativas (MAR), faltan los valores más altos (MNAR valor), faltan más en septiembre y octubre (MNAR "
             "tiempo) y tramos de 6 meses (secuencias).")


def proceso(inf):
    inf.titulo("2. Qué se ha hecho y cómo")
    inf.parrafo("Se ha montado un banco de pruebas en cuatro pasos, porque hay dos preguntas distintas: si cada método "
                "calcula bien (pasos 1 a 3) y si acierta con datos reales (paso 4).")
    inf.grafico(0.17, g_proceso)
    inf.titulo("Paso 1. Tests contra referencias", 3)
    inf.parrafo("A la herramienta y a una implementación independiente (scipy, pandas, statsmodels o el paquete norm de "
                "R) se les dan los mismos datos y se exige el mismo resultado, con 6 tipos de hueco: uno suelto, bloques, "
                "al principio, al final, junto a los bordes y varios a la vez. Para comprobar que los tests detectan "
                "errores de verdad, se metieron 5 fallos a propósito en el código: los 5 hicieron fallar los tests.")
    inf.titulo("Paso 2. Comprobación a mano", 3)
    inf.parrafo("Con el comercio minorista de España, se quitaron datos de tres formas (12 meses sueltos, un bloque de 6 "
                "meses y la crisis de 2008) y se imputaron en MATLAB y en R con sus propias funciones, sin mirar el "
                "programa. Luego se compararon punto a punto (métodos deterministas) o por su distribución (métodos "
                "aleatorios, 200 imputaciones en cada lado).")
    inf.titulo("Paso 3. Comprobación por escenarios", 3)
    inf.parrafo("Lo mismo, pero con todos los huecos del banco de pruebas: 18 series × 14 escenarios × repeticiones = 972 "
                "casos. MATLAB replica 15 métodos, incluidos los detalles que el paso 2 no tocaba (huecos en los extremos, "
                "explicativas con huecos), y R replica 6 métodos con el paquete imputeTS, además de Kalman.")
    inf.titulo("Paso 4. Precisión con datos reales", 3)
    inf.parrafo("A series reales completas se les quitan datos que sí se conocen, se imputan con cada método y se mide el "
                "error frente al dato real. Se compara la herramienta (19 métodos, Kalman incluido) con dos librerías "
                "externas: HyperImpute (14 métodos para tablas de datos) y PyPOTS (46 modelos para series temporales, casi "
                "todos redes neuronales). PyGrinder, la librería de huecos de PyPOTS, aporta 5 escenarios más.")
    inf.numerada([
        "Para cada serie, escenario y repetición, se quitan los datos (con una semilla fija, para que los huecos sean los "
        "mismos para todos los métodos).",
        "Cada método imputa con sus parámetros por defecto, los mismos que en la pantalla (media móvil con k = 3, media "
        "estacional y Kalman con periodo 12).",
        "Se calcula el error de cada método en los datos quitados, y se promedia por escenario.",
        "Todo se guarda tarea a tarea, así que una ejecución cortada sigue donde se quedó. La de HyperImpute fueron 972 "
        "tareas en 8 procesos (unas 4 horas); la criba de PyPOTS, unas 2 horas.",
    ])


def medida(inf):
    inf.titulo("3. Cómo se mide el error")
    inf.parrafo("Se mide con el RMSE (raíz del error cuadrático medio). Ejemplo: si a una serie se le quitan 3 meses que "
                "valían 100, 110 y 90, y un método imputa 102, 105 y 96, los errores son 2, −5 y 6. El RMSE es la raíz de "
                "(4 + 25 + 36) / 3 = 4,65: el método se equivoca de media unos 4,7 puntos del índice.")
    inf.parrafo("Para juntar series de escalas distintas (un índice de ventas que va de 80 a 130 y un paro que va de 3 a "
                "26) se usa el RMSE estandarizado: el RMSE dividido entre la desviación típica de los datos conocidos de "
                "esa serie. Si una serie suele moverse unos 10 puntos y el RMSE es 2, el RMSE estandarizado es 0,20: el "
                "método se equivoca en un 20 % de lo que varía la serie. 0 es perfecto; 1 es un error tan grande como la "
                "variación de la serie. Es la cifra que aparece en todo el informe salvo que se diga otra cosa.")
    inf.titulo("Otras medidas", 3)
    inf.vinetas([
        "% gana: en qué porcentaje de casos un método es el mejor de todos.",
        "Cobertura del 95 %: en los métodos que dan un intervalo (regresión, EM y Kalman), qué porcentaje de los datos "
        "reales cae dentro de su intervalo del 95 %. Si el intervalo está bien calculado, debe rondar el 95 %.",
        "z (solo en la comprobación de los métodos aleatorios): cuántos errores típicos separan la media de las 200 "
        "imputaciones de R y la de la herramienta. Con la misma distribución, |z| casi siempre sale por debajo de 2 y "
        "nunca por encima de 3 a 4.",
    ])
    inf.titulo("Los tres tipos de hueco que distingue la literatura", 3)
    inf.vinetas([
        "MCAR (al azar del todo): faltan datos sin ningún motivo. Ejemplo: se perdió un mes por un fallo informático.",
        "MAR (depende de otra variable): faltan más cuando otra serie tiene cierto valor. Ejemplo: en épocas de paro alto "
        "se recogen peor las encuestas de comercio.",
        "MNAR (depende del propio valor): faltan más cuando el dato es raro. Ejemplo: no se publica el dato de un mes "
        "malo. Es el caso más difícil, porque lo que queda está sesgado.",
    ])


def datos(inf, d):
    inf.titulo("4. Datos y variables")
    inf.parrafo("Datos reales de Eurostat, mensuales, de 2005-01 a 2024-12 (240 meses), sin desestacionalizar a propósito "
                "(la estacionalidad es lo que más diferencia a unos métodos de otros). Seis países: España, Alemania, "
                "Francia, Italia, Portugal y Países Bajos. En cada país hay 5 variables: se imputan 3 (las explicadas) y "
                "las otras 4 hacen de explicativas de cada una. En total, 18 series a imputar.")
    inf.tabla(["Variable", "Tabla de Eurostat", "Qué mide", "Papel"], [
        ["Comercio minorista", "sts_trtu_m", "Volumen de ventas del comercio al por menor (sin vehículos), índice 2021 = 100",
         "explicada y explicativa"],
        ["Producción industrial", "sts_inpr_m", "Producción de minería, manufacturas y energía, índice 2021 = 100",
         "explicada y explicativa"],
        ["Paro", "une_rt_m", "Tasa de paro, % de la población activa", "explicada y explicativa"],
        ["Precios (IPCA)", "prc_hicp_midx", "Índice de precios de consumo armonizado, general, índice 2015 = 100", "explicativa"],
        ["Confianza del consumidor", "ei_bsco_m", "Indicador de confianza del consumidor (saldo de respuestas)", "explicativa"],
    ], anchos=[0.18, 0.14, 0.48, 0.2], tam=7.2)
    inf.parrafo("Las tres explicadas son de tipos distintos, y eso explica buena parte de los resultados:")
    inf.vinetas([
        "Comercio minorista: estacionalidad muy marcada (pico en diciembre, caída en enero y febrero).",
        "Producción industrial: estacionalidad marcada (caída en agosto) y más ruido de mes a mes.",
        "Paro: serie suave, de cambios lentos, con poca estacionalidad.",
    ])
    inf.grafico(0.36, g_series_espana(d))
    inf.nota("Huecos que ya traen los datos: el paro de Alemania empieza en 2007 y a la confianza del consumidor de Italia "
             "le falta 2020-04. No se miden (no hay dato real con que comparar); los métodos tienen que convivir con "
             "ellos, como en la vida real.")


def escenarios(inf, d):
    inf.titulo("5. Los 14 escenarios de huecos")
    inf.parrafo("Cada escenario es una forma de quitar datos. Los 9 primeros están diseñados para este estudio; los 5 "
                "últimos los genera PyGrinder, la librería de huecos del ecosistema PyPOTS, para no depender solo de "
                "nuestro diseño. Los escenarios al azar se repiten 5 veces con huecos distintos; los fijos (crisis, "
                "confinamiento y final), una vez.")
    c = d["casos_esc"]
    filas = []
    for e, (corto, desc) in ESCENARIOS.items():
        sub = c[c.escenario == e]
        filas.append([LARGO[e], desc, str(sub.repeticion.nunique()), f"{sub.huecos.mean():.0f}"])
    inf.tabla(["Escenario", "Qué se quita", "Repet.", "Meses quitados (media)"], filas,
              anchos=[0.3, 0.46, 0.11, 0.13], tam=7)
    inf.titulo("Cómo son los huecos de cada escenario", 3)
    inf.parrafo("En rojo, los meses quitados en el comercio minorista de España, primera repetición:", 8.5)
    inf.grafico(0.33, g_mascaras(d))


def metodos(inf):
    inf.titulo("6. Los métodos comparados")
    inf.titulo("Los 19 métodos de la herramienta", 3)
    inf.tabla(["Método", "Cómo imputa", "Tipo"], [
        ["Media / mediana", "El promedio (o la mediana) de todos los datos conocidos de la serie", "sencillo"],
        ["Último / siguiente valor", "Repite el dato conocido anterior (o el siguiente)", "sencillo"],
        ["Media móvil centrada", "Promedio de los 3 datos conocidos antes y los 3 después", "vecinos"],
        ["Media móvil (anteriores)", "Promedio de los 3 datos conocidos anteriores", "vecinos"],
        ["Medias móviles ponderadas", "Como las anteriores, pero pesa más el dato más cercano (peso 1/distancia)", "vecinos"],
        ["Interpolación lineal", "Una recta entre el dato anterior y el siguiente", "interpolación"],
        ["PCHIP, makima", "Curvas suaves que pasan por los datos sin pasarse de los extremos locales", "interpolación"],
        ["Spline cúbica natural", "Una curva de grado 3 que pasa por todos los datos conocidos", "interpolación"],
        ["Media estacional", "Quita una recta de tendencia y promedia el mismo mes de los otros años", "estacional"],
        ["Regresión", "Predice la serie con las explicativas (mínimos cuadrados), con intervalo del 95 %", "explicativas"],
        ["Regresión estocástica", "La regresión más un error al azar, para conservar la variabilidad", "explicativas"],
        ["EM", "Estima a la vez medias y covarianzas de todas las series con huecos (esperanza-maximización)", "explicativas"],
        ["Imputación múltiple (MCMC)", "Muchas imputaciones al azar coherentes con los datos (algoritmo de datos aumentados)", "explicativas"],
        ["Kalman", "Modelo estructural: nivel y pendiente que cambian poco a poco + estacionalidad (statsmodels)", "series temporales"],
        ["Kalman con explicativas", "El mismo modelo, con las explicativas como regresoras", "series temporales"],
    ], anchos=[0.25, 0.58, 0.17], tam=7)
    inf.titulo("Cómo funciona Kalman, con un ejemplo", 3)
    inf.parrafo("Kalman separa la serie en tres piezas: un nivel (por dónde va la serie), una pendiente (si sube o baja) "
                "y un patrón estacional (cuánto se aparta cada mes de lo normal). Ejemplo: si el comercio va por 100, "
                "sube 0,2 puntos al mes y diciembre suele estar 25 puntos por encima, para un diciembre que falta "
                "estima unos 100 + 0,2 + 25 ≈ 125. Recorre la serie hacia delante y hacia atrás (filtro y suavizado), así "
                "que cada hueco usa los datos de los dos lados. Cuánto pueden cambiar las piezas de un mes a otro lo "
                "estima de los propios datos (máxima verosimilitud). Por eso se adapta a cada serie y da un intervalo "
                "de confianza para cada dato imputado.")
    inf.titulo("Las alternativas externas", 3)
    inf.vinetas([
        "HyperImpute (14 métodos): una librería de imputación de tablas de datos. Incluye los clásicos (media, mediana, EM, "
        "ICE, MICE, missforest, softimpute, sinkhorn), redes (GAIN, MIWAE, MIRACLE) y «hyperimpute», que elige y combina "
        "métodos automáticamente. Trata cada mes como una fila suelta: no sabe que enero va antes que febrero.",
        "PyPOTS (46 modelos): la librería de referencia de imputación de series temporales con aprendizaje automático "
        "(transformers como SAITS o PatchTST, redes recurrentes como BRITS, modelos de difusión como CSDI…). Cada modelo "
        "se entrena con ventanas de 48 meses de la propia serie. Se excluyeron 4 (Koopa, TimeLLM, MOMENT y TimeMixerPP) "
        "por fallos internos, descargas que fallan o lentitud extrema.",
    ])


def comprobacion1(inf):
    inf.titulo("7. Comprobación 1: tests contra referencias")
    inf.parrafo("Los 244 tests nuevos pasan, y con ellos el resto del proyecto: cada método da lo mismo que su referencia. "
                "Kalman tiene 17 tests propios más, que exigen el mismo resultado que statsmodels.")
    inf.tabla(["Métodos", "Referencia", "Tolerancia exigida", "Resultado"], [
        ["Interpolación lineal, spline natural, PCHIP, makima", "scipy", "0,000000001", "Iguales"],
        ["Último y siguiente valor, media, mediana", "pandas", "0,000000001", "Iguales"],
        ["Medias móviles (4 variantes)", "versión escrita paso a paso", "0,000000001", "Iguales"],
        ["Media estacional", "statsmodels (recta) y pandas (medias)", "0,000000001", "Iguales"],
        ["Regresión: predicción y desviación del intervalo", "statsmodels", "0,00000001", "Iguales"],
        ["EM", "paquete norm de R y resultado teórico", "0,00001", "Iguales"],
        ["Regresión estocástica, imputación múltiple", "norm de R y distribución teórica", "±25 % de dispersión", "Misma distribución"],
        ["Kalman y Kalman con explicativas", "statsmodels (UnobservedComponents)", "0,00000001 × desviación", "Iguales"],
        ["Métricas (MAE, RMSE, correlación, cobertura)", "numpy y scipy", "0,000000000001", "Iguales"],
    ], anchos=[0.38, 0.3, 0.17, 0.15], tam=7, colores=[["white", "white", "white", VERDE]] * 9)
    inf.titulo("¿Detectan los tests un error de verdad?", 3)
    inf.parrafo("Se metieron fallos a propósito (en memoria, sin tocar el código) para ver si los tests los cazan:")
    inf.tabla(["Fallo metido", "¿Lo detectan?"], [
        ["Pendientes de PCHIP cambiadas", "Sí"],
        ["Un 1 % de error en un borde de makima", "Al principio no: se añadió un caso con huecos junto a los bordes, y ya sí"],
        ["La desviación de la regresión sin la incertidumbre de la recta", "Sí"],
        ["Un 2 % de más en la desviación del EM", "Sí"],
        ["La dispersión del MCMC alterada", "Sí"],
    ], anchos=[0.55, 0.45], tam=7.2)
    inf.nota("Limitación: en los métodos aleatorios, la comparación por distribución detecta errores a partir de un 10 a "
             "15 % en la dispersión. Una diferencia de un 2 a 3 % podría pasar sin verse.")


CASOS_MANUALES = {"meses_sueltos": "12 meses sueltos, repartidos entre 2006 y 2023",
                  "bloque_6": "un bloque de 6 meses seguidos (2016-09 a 2017-02)",
                  "crisis_2008": "un bloque de 12 meses en plena crisis (2008-09 a 2009-08)"}


def comprobacion2(inf, d):
    inf.titulo("8. Comprobación 2: a mano en MATLAB y R (3 casos)")
    inf.parrafo("Serie: comercio minorista de España, con producción industrial, paro, precios y confianza como "
                "explicativas. MATLAB imputa los 15 métodos deterministas con sus funciones (fillmissing, polyfit, el "
                "operador \\ para la regresión) o, si no hay una función equivalente, programando la definición del "
                "método (spline natural y medias móviles). R comprueba los 2 métodos aleatorios (lm + ruido normal y el "
                "paquete norm) y Kalman (imputeTS::na_kalman, el mismo modelo estructural).")
    manual = d["manual"]
    filas, colores = [], []
    metodos_m = list(dict.fromkeys(manual["bloque_6"]["matlab"].metodo))
    for m in metodos_m:
        fila, col = [nombre(m)], ["white"]
        for caso in CASOS_MANUALES:
            sub = manual[caso]["matlab"][manual[caso]["matlab"].metodo == m]
            dif = float(np.max(np.abs(sub.mia - sub.programa)))
            rm = float(np.sqrt(np.mean((sub.programa - sub.original) ** 2)))
            fila.append(f"{dif:.6f}".replace(".", ",") + f"  (RMSE {num(rm)})")
            col.append(VERDE if dif < 1e-3 else ROJO)
        filas.append(fila)
        colores.append(col)
    inf.titulo("MATLAB: diferencia máxima con la herramienta (y error de los dos frente al dato real)", 3)
    inf.tabla(["Método", "12 meses sueltos", "Bloque de 6 meses", "Crisis de 2008"], filas, colores=colores,
              anchos=[0.31, 0.23, 0.23, 0.23], tam=6.8)
    inf.nota("Verde: diferencia por debajo de 0,001. La máxima es 0,00005, que es el redondeo con que la herramienta "
             "guarda los resultados (4 decimales). El RMSE, en puntos del índice, es el mismo en MATLAB y en la herramienta.")
    inf.titulo("R: los métodos aleatorios sacan la misma distribución", 3)
    filas, colores = [], []
    for m in ["regresion_estocastica", "imputacion_multiple"]:
        fila, col = [nombre(m)], ["white"]
        for caso in CASOS_MANUALES:
            sub = manual[caso]["r"][manual[caso]["r"].metodo == m]
            z, razon = float(np.abs(sub.z).max()), float(sub.razon_sd.mean())
            fila.append(f"|z| máx. {num(z)} · dispersión {num(razon)}")
            col.append(VERDE if z < 3.5 and 0.8 < razon < 1.25 else ROJO)
        filas.append(fila)
        colores.append(col)
    inf.tabla(["Método", "12 meses sueltos", "Bloque de 6 meses", "Crisis de 2008"], filas, colores=colores,
              anchos=[0.31, 0.23, 0.23, 0.23], tam=6.8)
    inf.nota("Dispersión: desviación de la herramienta / desviación de R, en media (debe estar cerca de 1). Para "
             "confirmar que |z| hasta 1,85 es azar, se comparó R consigo mismo con otra semilla: las diferencias entre dos "
             "tandas de R son del mismo tamaño que entre R y la herramienta.")
    inf.titulo("Kalman: la herramienta (statsmodels) frente a R (imputeTS)", 3)
    filas = []
    for caso, t in CASOS_MANUALES.items():
        k = manual[caso]["kalman"]
        rm_r = float(np.sqrt(np.mean((k.r - k.original) ** 2)))
        rm_h = float(np.sqrt(np.mean((k.statsmodels - k.original) ** 2)))
        filas.append([t, num(float(np.corrcoef(k.r, k.statsmodels)[0, 1]), 3), num(float(np.mean(np.abs(k.diferencia)))),
                      num(rm_r), num(rm_h)])
    inf.tabla(["Caso", "Correlación R-herramienta", "Diferencia media", "RMSE de R", "RMSE de la herramienta"], filas,
              anchos=[0.36, 0.16, 0.16, 0.16, 0.16], tam=6.8)
    inf.nota("Kalman no tiene que coincidir al decimal: cada librería estima los parámetros del modelo a su manera. "
             "Imputan casi lo mismo (correlación de 0,987 o más) y con errores del mismo tamaño.")
    for caso, t in CASOS_MANUALES.items():
        inf.nueva()
        inf.titulo(f"Caso «{t}»: cada método, MATLAB o R (×) frente a la herramienta (○)", 3)
        inf.grafico(0.56, g_caso_manual(caso, manual[caso]))
        inf.nota("Gris: la serie original. Si las cruces caen dentro de los círculos, MATLAB (o R, en Kalman) y la "
                 "herramienta imputan lo mismo.")
        inf.grafico(0.21, g_aleatorios(manual[caso]))
        inf.nota("Métodos aleatorios: media de 200 imputaciones de cada mes y su intervalo del 95 %, en R (×) y en la "
                 "herramienta (○). La raya azul es el dato real.")


def comprobacion3(inf, d):
    esc = d["esc"]
    inf.titulo("9. Comprobación 3: por escenarios en MATLAB y R (972 casos)")
    inf.parrafo("Los mismos huecos del banco de pruebas (18 series × 14 escenarios × repeticiones = 972 casos) se "
                "imputaron en MATLAB (15 métodos) y en R (6 métodos con imputeTS y R base, más Kalman). Esta vez entran "
                "los detalles que los 3 casos de antes no tocaban: huecos en los extremos de la serie, explicativas con "
                "huecos y series que empiezan sin datos (el paro de Alemania).")
    filas, colores = [], []
    for m in esc["metodos"]:
        fila, col = [nombre(m)], ["white"]
        for coinc in (esc["coinc_m"], esc["coinc_r"]):
            if m in coinc and m != "kalman":
                dif, n = coinc[m]
                fila.append(f"{dif:.6f}".replace(".", ",") + f"  ({n} casos)")
                col.append(VERDE if dif < 1e-3 else ROJO)
            else:
                fila.append("—")
                col.append("white")
        filas.append(fila)
        colores.append(col)
    inf.tabla(["Método", "MATLAB: diferencia máxima", "R: diferencia máxima"], filas, colores=colores,
              anchos=[0.34, 0.33, 0.33], tam=6.8)
    k = esc["kalman"]
    inf.parrafo(f"Resultado: los 15 métodos que replica MATLAB y los 6 que replica R coinciden en todos los casos (verde: "
                f"diferencia por debajo de 0,001). El EM se compara solo cuando las explicativas están completas, porque "
                f"con huecos en ellas MATLAB no lo replica. «—»: ese lenguaje no replica el método.")
    inf.parrafo(f"Kalman: en los {k['casos']} casos, el error medio es {num(k['herramienta'])} en la herramienta y "
                f"{num(k['r'])} en R (RMSE estandarizado), con una correlación de {num(k['correlacion'])} entre los dos, "
                f"caso a caso. La herramienta tiene menos error que R en el {k['gana_herr']:.0f} % de los casos: el "
                f"mismo modelo, estimado algo mejor por statsmodels.")
    inf.grafico(0.3, g_dispersion_matlab(esc))
    inf.nota("Cada punto es un método en un caso. Si los dos calculan lo mismo, los puntos caen sobre la diagonal. A la "
             "izquierda, MATLAB frente a la herramienta (todos sobre la diagonal). A la derecha, Kalman en R frente a la "
             "herramienta: parecidos, con la herramienta algo por debajo.")


def precision(inf, d):
    g = d["global"]
    inf.titulo("10. Precisión con datos reales: la herramienta frente a HyperImpute")
    inf.parrafo("Qué datos se imputan: 18 series mensuales reales de Eurostat, de 2005-01 a 2024-12 (240 meses): el "
                "comercio minorista, la producción industrial y el paro de España, Alemania, Francia, Italia, Portugal y "
                "Países Bajos (6 países × 3 variables). Para imputar cada una se usan como explicativas las otras 4 "
                "variables de su país (las otras 2 explicadas, los precios y la confianza del consumidor). Por ejemplo, "
                "en el comercio minorista de España se quitan meses que sí se conocen y se imputan con la producción "
                "industrial, el paro, los precios y la confianza de España.", 8.5, negrita=True)
    inf.parrafo("18 series × 14 escenarios × 5 repeticiones en los escenarios al azar: 972 tareas, cada una imputada con "
                "los 19 métodos de la herramienta y los 14 de HyperImpute. Kalman de la herramienta es el mejor; luego "
                "vienen los métodos sencillos de vecinos y la media estacional, y después lo mejor de HyperImpute.")
    media = g.groupby("metodo").rmse_est.mean().sort_values()
    inf.titulo("Clasificación general: error medio en los 14 escenarios", 3)
    leyenda_colores(inf)
    inf.grafico(0.5, g_barras_ranking(list(media.items()), tope=1.5,
                                      destacar={"kalman", "kalman_explicativas"}))
    inf.nota("HyperImpute: miracle se sale de la escala (4,16). Su EM da exactamente lo mismo que el de la herramienta "
             "(0,956 de media): otra confirmación de que el EM está bien calculado.")
    inf.nueva()
    inf.titulo("Cada método en cada escenario", 3)
    metodos_ = list(media.index)
    gg = {(r.escenario, r.metodo): r.rmse_est for r in g.itertuples()}
    inf.grafico(0.78, g_mapa(gg, metodos_, list(ESCENARIOS)))
    inf.nota("RMSE estandarizado medio; verde = poco error, rojo = mucho. En negrita, el mejor de cada escenario. «—»: "
             "el método deja huecos sin imputar (el siguiente valor al final de la serie). Nombres en azul: Kalman; en "
             "naranja: HyperImpute.")


def por_escenario(inf, d):
    g = d["global"]
    series = d["series"]
    inf.titulo("11. Escenario a escenario: qué gana y por qué")
    inf.parrafo("Una página por escenario: cómo son los huecos, el error de los 33 métodos (los 19 de la herramienta y los "
                "14 de HyperImpute) y por qué gana el que gana. Cifras: RMSE estandarizado medio en las 18 series "
                "(comercio minorista, producción industrial y paro de España, Alemania, Francia, Italia, Portugal y "
                "Países Bajos; Eurostat, mensuales, 2005-2024). El dibujo de los huecos es siempre el del comercio "
                "minorista de España.")
    for e in ESCENARIOS:
        inf.nueva()
        inf.titulo(f"{LARGO[e]}", 2)
        inf.parrafo(ESCENARIOS[e][1][0].upper() + ESCENARIOS[e][1][1:] + ".", 8.5, color=GRIS_OSCURO)
        inf.grafico(0.11, g_mini_mascara(d, e))
        x = g[g.escenario == e].sort_values("rmse_est")
        valores = [(r.metodo, r.rmse_est) for r in x.itertuples() if not np.isnan(r.rmse_est)]
        leyenda_colores(inf)
        inf.grafico(0.43, g_barras_ranking(valores, tope=min(2.5, max(v for _, v in valores if v < 3) * 1.1)))
        inf.titulo("Por qué", 3)
        for p in POR_QUE[e]:
            inf.parrafo(p, 8.3, despues=0.005)
        sub = series[series.escenario == e].groupby(["explicada", "metodo"]).rmse_est.mean().reset_index()
        filas = []
        for ex, t in SERIES.items():
            s = sub[sub.explicada == ex].dropna().sort_values("rmse_est")
            sin = s[~s.metodo.str.startswith("kalman")]
            filas.append([t, ", ".join(f"{nombre(m)} {num(v)}" for m, v in zip(s.metodo[:2], s.rmse_est[:2])),
                          ", ".join(f"{nombre(m)} {num(v)}" for m, v in zip(sin.metodo[:2], sin.rmse_est[:2]))])
        inf.tabla(["Serie", "Los 2 mejores", "Los 2 mejores sin Kalman"], filas, anchos=[0.2, 0.4, 0.4], tam=6.6)


def por_serie(inf, d):
    s = d["series"]
    inf.titulo("12. Por tipo de serie")
    inf.parrafo("El tipo de serie importa tanto como el tipo de hueco. En el paro, una serie suave, las interpolaciones "
                "quedan cerca de Kalman. En el comercio y la producción, con estacionalidad, solo la media estacional "
                "se le acerca, y aun así con el doble de error. Cada variable junta sus 6 series, una por país (España, "
                "Alemania, Francia, Italia, Portugal y Países Bajos).")
    for ex, t in SERIES.items():
        sub = s[s.explicada == ex].groupby(["metodo"]).rmse_est.mean().sort_values()
        inf.titulo(t, 3)
        filas = []
        for i, (m, v) in enumerate(sub.head(8).items(), 1):
            filas.append([str(i), nombre(m), num(v)])
        inf.tabla(["Puesto", "Método", "Error medio (14 escenarios)"], filas, anchos=[0.1, 0.6, 0.3], tam=6.8)
    inf.titulo("Por qué cambia el orden", 3)
    inf.vinetas([
        "Paro (Kalman 0,19; interpolación, PCHIP y makima 0,25): el paro cambia despacio y casi sin estacionalidad, así "
        "que una recta o una curva suave entre los vecinos ya acierta mucho. Kalman añade poco.",
        "Comercio (Kalman 0,29-0,30; media estacional 0,62; HyperImpute 0,87): lo que más pesa es el patrón de cada mes "
        "(el pico de diciembre). Quien no lo usa, como las interpolaciones o HyperImpute, falla en los picos.",
        "Producción industrial (Kalman con explicativas 0,48; media estacional 0,81): más ruido de mes a mes, así que todo "
        "se equivoca más. Aquí las explicativas sí ayudan a Kalman (0,48 frente a 0,55 sin ellas), porque la producción se "
        "mueve con el comercio y el paro.",
    ])


def intervalos(inf, d):
    g = d["global"]
    inf.titulo("13. Intervalos de confianza y tiempo de cálculo")
    inf.parrafo("Regresión, EM y los dos Kalman dan, además del valor imputado, un intervalo del 95 %. Si está bien "
                "calculado, debe contener el dato real en torno al 95 % de las veces. En condiciones normales los cuatro "
                "cumplen (94 a 98 %). Fallan cuando el hueco es de otra naturaleza que los datos conocidos. Datos: las "
                "mismas 18 series mensuales (comercio, producción industrial y paro de los 6 países) y los mismos "
                "huecos.")
    metodos_ = ["regresion", "em", "kalman", "kalman_explicativas"]
    filas, colores = [], []
    for e in ESCENARIOS:
        fila, col = [LARGO[e]], ["white"]
        for m in metodos_:
            v = g[(g.escenario == e) & (g.metodo == m)].cobertura_95
            v = float(v.iat[0]) if len(v) else np.nan
            fila.append("—" if np.isnan(v) else f"{v * 100:.0f} %")
            col.append("white" if np.isnan(v) else (VERDE if v >= 0.9 else (AMARILLO if v >= 0.75 else ROJO)))
        filas.append(fila)
        colores.append(col)
    inf.tabla(["Escenario", "Regresión", "EM", "Kalman", "Kalman con explicativas"], filas, colores=colores,
              anchos=[0.4, 0.15, 0.15, 0.15, 0.15], tam=6.8)
    inf.nota("Verde: 90 % o más. Amarillo: 75 a 90 %. Rojo: menos del 75 %.")
    inf.vinetas([
        "Confinamiento de 2020: ningún intervalo sirve (38 a 56 %). El shock es mayor que cualquier variación anterior, y "
        "los intervalos se calculan con esa variación anterior.",
        "Faltan los valores más altos (PyGrinder MNAR por valor): regresión y EM cubren solo el 26 %, porque imputan "
        "hacia la media; Kalman, el 65 a 70 %.",
        "Final de la serie: Kalman cubre el 98 %, y la regresión y el EM el 81 a 84 %.",
    ])
    inf.titulo("Tiempo de cálculo por serie (segundos, media)", 3)
    det = d["detalle"].groupby("metodo").segundos.mean().dropna().sort_values()
    filas = [[nombre(m), num(v, 2)] for m, v in det.items()]
    inf.tabla(["Método", "Segundos por serie"], filas, anchos=[0.7, 0.3], tam=6.6)
    inf.nota("Los métodos de la herramienta salvo Kalman tardan milésimas (se calculan todos juntos y no se miden uno a "
             "uno). Medido con 8 procesos a la vez en un portátil, así que en la web puede ir algo más rápido.")


def pypots(inf, d):
    pg = d["pp_global"]
    inf.titulo("14. PyPOTS: criba de 46 modelos")
    inf.parrafo("Ningún modelo de PyPOTS mejora a Kalman de la herramienta. El mejor, FreTS, empata con la media "
                "estacional en meses sueltos y pierde en bloques de 6 meses. Es una criba: 6 series (el comercio "
                "minorista de cada país), 2 escenarios y 1 repetición, para elegir qué modelos merecen el ensayo completo.")
    media = pg.groupby("metodo").rmse_est.mean().sort_values()
    leyenda_colores(inf, con_pypots=True)
    inf.grafico(0.7, g_barras_ranking(list(media.items()), tope=1.6, destacar={"kalman", "kalman_explicativas"}))
    inf.nota("Error medio de los dos escenarios (meses sueltos al azar y bloque de 6 meses), comercio minorista de los 6 "
             "países. Incluye los 19 métodos de la herramienta; los que se salen de la escala llevan una flecha.")
    inf.nueva()
    inf.titulo("Los mejores, por escenario, y lo que tarda cada uno", 3)
    seg = d["pp_detalle"].groupby("metodo").segundos.mean()
    filas = []
    for m in list(media.index)[:16]:
        sub = pg[pg.metodo == m].set_index("escenario").rmse_est
        filas.append([nombre(m), num(sub.get("puntos_al_azar", np.nan)), num(sub.get("bloque_6", np.nan)),
                      num(seg.get(m, np.nan), 1) if m.startswith("pp_") else "< 2"])
    inf.tabla(["Método", "Meses sueltos al azar", "Bloque de 6 meses", "Segundos por serie"], filas,
              anchos=[0.4, 0.2, 0.2, 0.2], tam=6.8)
    inf.titulo("Por qué pierden las redes neuronales", 3)
    inf.vinetas([
        "Pocos datos: una serie mensual de 20 años tiene 240 meses. Las redes de PyPOTS están pensadas para miles de "
        "series o de puntos (sensores, hospitales, tráfico); con 240, no tienen bastante para aprender el patrón.",
        "Kalman, en cambio, tiene la forma de la serie escrita de antemano (nivel, pendiente y estacionalidad de 12 meses) "
        "y solo estima 4 o 5 números. Con pocos datos, saber de antemano qué forma tiene la serie es una gran ventaja.",
        "Los mejores modelos de PyPOTS (FreTS, FEDformer, DLinear) son justo los que trabajan con frecuencias o "
        "tendencias, es decir, los que más se parecen a un modelo de estacionalidad.",
    ])


def recomendaciones(inf):
    inf.titulo("15. Qué método usar en cada caso")
    inf.parrafo("Kalman con explicativas es la mejor opción por defecto. La tabla dice, además, qué usar si se quiere un "
                "método sencillo del Handbook de la OCDE y el JRC, y qué evitar.")
    inf.tabla(["Situación", "Mejor", "Mejor sin Kalman", "Evitar", "Por qué"], [
        ["Meses sueltos, al azar o MAR", "Kalman con explicativas (0,20)", "Media móvil ponderada (0,56-0,60), interpolación",
         "Media, mediana, regresión estocástica", "Los vecinos de cada hueco dicen casi todo; Kalman añade la estacionalidad"],
        ["Faltan meses bajos o altos (MNAR)", "Kalman con explicativas (0,33; 0,65)",
         "Media estacional (bajos), siguiente valor (altos)", "Media, mediana, regresión, EM",
         "Lo conocido está sesgado; solo la estacionalidad y las otras series lo corrigen"],
        ["Bloques de 3 a 12 meses", "Kalman (0,18-0,26)", "Media estacional (0,47-0,50)", "Spline cúbica (hasta 1,77), "
         "último valor", "Los vecinos quedan lejos; el patrón de cada mes sigue valiendo"],
        ["Cambio de tendencia (crisis)", "Kalman (0,44)", "Media estacional (0,71)", "Spline cúbica (2,87)",
         "La spline prolonga la pendiente del borde y se dispara"],
        ["Shock sin precedentes", "Kalman con explicativas (0,83)", "Media estacional o interpolación (≈1,0)",
         "Regresión y EM (1,67)", "Ningún método lo adivina; no fiarse de los intervalos"],
        ["Final de la serie (nowcasting)", "Kalman (0,30)", "Último valor (0,64)", "Siguiente valor (no imputa), media",
         "Solo Kalman proyecta tendencia y estacionalidad hacia delante"],
        ["Serie suave sin estacionalidad (paro)", "Kalman (0,19)", "Interpolación lineal o makima (0,25)", "Media, mediana",
         "Una línea entre vecinos ya acierta; Kalman añade poco"],
        ["Se necesita la incertidumbre", "Kalman (intervalos al 94-98 %)", "EM o imputación múltiple", "Regresión "
         "estocástica sola", "Un intervalo bien calibrado vale más que un punto"],
    ], anchos=[0.17, 0.18, 0.21, 0.19, 0.25], tam=6.5, negrita_col0=True)


def limitaciones(inf):
    inf.titulo("16. Limitaciones", pagina_nueva=False)
    inf.vinetas([
        "Un solo tipo de dato: indicadores mensuales de 6 países europeos. No se han probado series anuales o trimestrales, "
        "que son las más habituales en los índices compuestos, ni series cortas.",
        "Sin desestacionalizar a propósito. Con series ya desestacionalizadas, la ventaja de Kalman sobre las "
        "interpolaciones sería probablemente menor.",
        "Parámetros por defecto: cada método se usó con sus valores por defecto (k = 3 en las medias móviles, periodo 12). "
        "Ajustándolos, alguno podría mejorar. Lo mismo vale para HyperImpute y PyPOTS.",
        "Explicativas fijas: en cada país se usaron siempre las mismas 4. Con explicativas mejor elegidas (el botón «Mejor "
        "combinación»), la regresión y el EM podrían acercarse más.",
        "El criterio es el acierto punto a punto. No se valoró si cada método conserva la variabilidad de la serie: la "
        "imputación múltiple, por ejemplo, está pensada para reflejar la incertidumbre, no para acertar más en cada punto.",
        "PyPOTS es solo una criba (6 series, 2 escenarios, 1 repetición), y cada red se entrenó con una sola serie. Con "
        "más series a la vez podrían mejorar.",
        "La comparación por distribución de los métodos aleatorios detecta errores a partir de un 10 a 15 % en la "
        "dispersión.",
    ])


def siguientes(inf):
    inf.titulo("17. Siguientes pasos", pagina_nueva=False)
    inf.numerada([
        "Comprobar que Kalman cabe en Vercel (statsmodels sube el tamaño de unos 67 a unos 330 MB). Si no cabe, calcularlo "
        "en el navegador con Pyodide, o en un servidor aparte.",
        "Ensayo completo de PyPOTS con los 5 mejores modelos de la criba (FreTS, FEDformer, DLinear, PatchTST y MICN) en las "
        "18 series y los 14 escenarios. Con 1 repetición son unas 8 horas.",
        "Una prueba más justa para las redes: entrenar cada modelo con los 6 países a la vez (unos 1.440 meses en lugar "
        "de 240).",
        "Repetir el banco de pruebas con series anuales y trimestrales, y con la imputación de panel.",
        "Avisar en la pantalla de la spline cúbica de que se dispara en huecos largos.",
        "Mejorar la media estacional con una tendencia local en lugar de una sola recta para toda la serie.",
    ])


def anexo(inf):
    inf.titulo("18. Anexo: archivos y cómo repetirlo")
    inf.tabla(["Archivo", "Qué es", "Cómo se lanza"], [
        ["tests/test_contra_referencias.py", "Comprobación 1: tests contra scipy, pandas y statsmodels", ".venv\\Scripts\\python.exe -m pytest"],
        ["tests/test_contra_r.py", "Comprobación 1: EM e imputación múltiple contra norm de R", "igual (se salta si no hay R)"],
        ["tests/test_imputacion_kalman.py", "Comprobación 1: Kalman contra statsmodels", "igual"],
        ["benchmark/descargar_eurostat.py", "Descarga las series de los 6 países", "python benchmark/descargar_eurostat.py"],
        ["benchmark/exportar_comprobacion.py", "Comprobación 2: datos de los 3 casos para MATLAB y R", "python benchmark/exportar_comprobacion.py"],
        ["benchmark/comprobacion/comprobar.m", "Comprobación 2 en MATLAB", "Run en MATLAB, eligiendo caso"],
        ["benchmark/comprobacion/comprobar_aleatorios.R", "Comprobación 2 en R (aleatorios)", "Source en RStudio"],
        ["benchmark/comprobacion/comprobar_kalman.R", "Comprobación 2 en R (Kalman)", "Source en RStudio"],
        ["benchmark/exportar_escenarios.py", "Comprobación 3: los 972 casos para MATLAB y R", "C:\\vb\\Scripts\\python.exe benchmark/exportar_escenarios.py"],
        ["benchmark/comprobacion/comprobar_escenarios.m / .R", "Comprobación 3 en MATLAB y R", "Run / Source"],
        ["benchmark/comparar.py", "Precisión: herramienta frente a HyperImpute y PyPOTS", "C:\\vb\\Scripts\\python.exe benchmark/comparar.py --pygrinder --rivales kalman hyperimpute ..."],
        ["benchmark/resultados/*_resumen_global.csv", "Resultados, todas las series juntas", "(lo genera comparar.py)"],
        ["benchmark/informe_completo.py", "Este informe", "C:\\vb\\Scripts\\python.exe benchmark/informe_completo.py"],
    ], anchos=[0.33, 0.33, 0.34], tam=6.4, alineacion=["left", "left", "left"])
    inf.parrafo("Fuente de los datos: Eurostat, API de difusión (https://ec.europa.eu/eurostat/web/main/data/web-services), "
                "tablas sts_trtu_m, sts_inpr_m, une_rt_m, prc_hicp_midx y ei_bsco_m, descargadas el 25/11/2026.", 8)
    inf.parrafo("Entornos: la herramienta en .venv (Python 3.12, con numpy y statsmodels); el banco de pruebas en C:\\vb "
                "(hyperimpute, pypots, pygrinder; pandas 2.3 y numpy 2.2); MATLAB R2022b sin toolboxes adicionales; R 4.4.1 "
                "con norm, mice, imputeTS y forecast.", 8)


def main():
    d = cargar_todo()
    with PdfPages(SALIDA) as pdf:
        inf = Informe(pdf)
        portada(inf)
        resumen(inf, d)
        proceso(inf)
        medida(inf)
        datos(inf, d)
        escenarios(inf, d)
        metodos(inf)
        comprobacion1(inf)
        comprobacion2(inf, d)
        comprobacion3(inf, d)
        precision(inf, d)
        por_escenario(inf, d)
        por_serie(inf, d)
        intervalos(inf, d)
        pypots(inf, d)
        recomendaciones(inf)
        limitaciones(inf)
        siguientes(inf)
        anexo(inf)
        inf.cerrar()
        pdf.infodict()["Title"] = "Validación de la herramienta de imputación: informe completo"
    print(f"Guardado en {SALIDA} ({inf.pagina} páginas)")


if __name__ == "__main__":
    main()
