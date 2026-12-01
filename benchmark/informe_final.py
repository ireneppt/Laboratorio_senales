"""Informe final del banco de pruebas ampliado: qué método sirve para cada tipo de datos (con qué seguridad) y por qué la
herramienta lo calcula bien. Sigue la estructura de informe_completo.py y usa su maquetación (clase Informe).

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas):
    C:\\vb\\Scripts\\python.exe benchmark/informe_final.py
Escribe benchmark/informe_final.pdf. Solo lee resultados ya calculados:
- benchmark/resultados/ampliado/*.csv                (analisis_ampliado.py: decisión, ranking, por tipo, características)
- benchmark/comprobacion/escenarios*/matlab.csv, r.csv (comprobación externa en MATLAB y R: mensual, anual, trimestral)
- benchmark/datos/<conjunto>/*.csv                    (para dibujar series de ejemplo)
"""
import datetime
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
import conjuntos  # noqa: E402
import informe_completo as ic  # noqa: E402
from informe_completo import (AMARILLO, AZUL, GRIS, GRIS_F, GRIS_OSCURO, IZQ, NARANJA, VERDE, Informe, ejes_en,  # noqa: E402
                              limpiar, num)

AMPLIADO = os.path.join(CARPETA, "resultados", "ampliado")
COMPROBACION = os.path.join(CARPETA, "comprobacion")
SALIDA = os.path.join(CARPETA, "informe_final.pdf")

CONJUNTOS = ["mensual_ue", "mensual_ue_sa", "trimestral_ue", "trimestral_ue_sa", "anual", "anual_corta", "diaria"]
TITULO = {
    "mensual_ue": "Mensual (UE), original", "mensual_ue_sa": "Mensual (UE), desestacionalizada",
    "trimestral_ue": "Trimestral (UE), original", "trimestral_ue_sa": "Trimestral (UE), desestacionalizada",
    "anual": "Anual (Banco Mundial), 1990-2023", "anual_corta": "Anual corta (Banco Mundial), últimos 15 años",
    "diaria": "Diaria (calidad del aire, Pekín)",
}
CORTO = {"mensual_ue": "Mensual", "mensual_ue_sa": "Mensual desest.", "trimestral_ue": "Trimestral",
         "trimestral_ue_sa": "Trimestral desest.", "anual": "Anual", "anual_corta": "Anual corta", "diaria": "Diaria"}
GRUPOS = ["puntos sueltos", "bloques", "episodios (crisis, pandemia, invierno)", "final de la serie"]
GRUPO_CORTO = {"puntos sueltos": "Puntos sueltos", "bloques": "Bloques", "episodios (crisis, pandemia, invierno)":
               "Episodios (crisis…)", "final de la serie": "Final de la serie"}
# casos calculados en la noche (tareas de comparar.py: serie × escenario × repetición)
TAREAS = {"anual": 37488, "trimestral_ue": 8631, "mensual_ue": 4914, "anual_corta": 41910, "trimestral_ue_sa": 8253,
          "mensual_ue_sa": 4977, "diaria": 768}
TAREAS_HI = {"anual": 9900, "trimestral_ue": 4521, "mensual_ue": 2574, "diaria": 480}
CON_EXPLICATIVAS = {"regresion", "regresion_estocastica", "em", "imputacion_multiple", "kalman_explicativas"}
COLOR_SEG = {"alta": VERDE, "media": AMARILLO, "empate": GRIS_F, "—": "white"}
TEXTO_SEG = {"alta": "seguridad alta", "media": "seguridad media", "empate": "empate"}


def nombre(m):
    return ic.nombre(m) if isinstance(m, str) else "—"


class InformeNumerado(Informe):
    """Como Informe, pero numera los apartados seguidos (las secciones del informe anterior traen su propio número,
    que aquí se sustituye) y permite renombrar alguno."""
    RENOMBRAR = {"Resumen y veredicto": "Resumen del estudio mensual",
                 "Qué método usar en cada caso": "Qué método usar con series mensuales (detalle)",
                 "Por tipo de serie": "Por serie: comercio, producción industrial y paro"}

    def __init__(self, pdf):
        self.apartado = 0
        super().__init__(pdf)

    def titulo(self, t, nivel=1, pagina_nueva=True):
        if nivel == 1:
            t = re.sub(r"^\d+\.\s*", "", t)
            t = self.RENOMBRAR.get(t, t)
            self.apartado += 1
            t = f"{self.apartado}. {t}"
        super().titulo(t, nivel, pagina_nueva)

    def parte(self, titulo, texto):
        """Una página de separación entre partes."""
        self.nueva()
        self.y = 0.62
        self.fig.text(IZQ, self.y, titulo, fontsize=22, fontweight="bold", va="top", linespacing=1.3)
        self.y -= 0.11
        self.parrafo(texto, 10.5, color=GRIS_OSCURO)
        self.nueva()


# =============================================================== datos

def cargar():
    d = {k: pd.read_csv(os.path.join(AMPLIADO, f"{k}.csv")) for k in ("decision", "ranking", "por_tipo", "caracteristicas")}
    d["decision"] = d["decision"].fillna({"empatados": ""})
    d["por_tipo"] = d["por_tipo"].fillna({"empatados": ""})
    d["comprobacion"] = {c: comprobacion(c) for c in ("escenarios", "escenarios_trimestral_ue", "escenarios_anual")}
    # error de cada método en cada variable: media por serie (de sus escenarios) y luego media de las series; sin
    # HyperImpute, que solo se probó en una muestra de series
    ps = pd.read_csv(os.path.join(AMPLIADO, "por_serie.csv"))
    ps = ps[~ps.metodo.str.startswith("hi_")]
    por_serie = ps.groupby(["conjunto", "pais", "explicada", "metodo"]).rmse_est.mean()
    d["por_variable"] = por_serie.groupby(["conjunto", "explicada", "metodo"]).mean()
    d["series_variable"] = ps.groupby(["conjunto", "explicada"]).pais.nunique()
    return d


NOMBRE_VARIABLE = {
    "comercio_minorista": ("actividad", "Comercio minorista (volumen de ventas)"),
    "produccion_industrial": ("actividad", "Producción industrial"),
    "paro": ("empleo", "Paro (% de la población activa)"),
    "pib": ("economía", "PIB"), "consumo_hogares": ("economía", "Consumo de los hogares"),
    "empleo": ("empleo", "Empleo"),
    "PM2.5": ("medio ambiente", "Partículas PM2.5 (contaminación)"), "O3": ("medio ambiente", "Ozono"),
    "TEMP": ("medio ambiente", "Temperatura"),
}


def nombre_variable(conjunto, v):
    if conjunto.startswith("anual") and v in conjuntos.INDICADORES:
        _, tema, desc = conjuntos.INDICADORES[v]
        return tema, desc
    if v in ("inversion", "exportaciones") and conjunto.startswith("trimestral"):
        return "economía", {"inversion": "Inversión (formación bruta de capital)", "exportaciones": "Exportaciones"}[v]
    return NOMBRE_VARIABLE.get(v, ("", v))


def por_variable(inf, d):
    inf.titulo("Por variable: cada indicador, uno a uno")
    inf.parrafo("El mismo cálculo, variable a variable: para cada indicador, el método con menos error medio en todos sus "
                "huecos (media de sus series), el segundo, y cómo quedan Kalman y la interpolación lineal. Sirve para ver "
                "si el resultado depende del tema (economía, salud, educación…) o del tipo de serie.", 8.5)
    v = d["por_variable"]
    n = d["series_variable"]
    for conj in CONJUNTOS:
        t = v.loc[conj].unstack()
        filas, colores = [], []
        orden = sorted(t.index, key=lambda x: (nombre_variable(conj, x)[0], nombre_variable(conj, x)[1]))
        for var in orden:
            fila = t.loc[var].dropna().sort_values()
            tema, desc = nombre_variable(conj, var)
            k = t.loc[var].get("kalman_explicativas", np.nan)
            k = min(x for x in (t.loc[var].get("kalman", np.nan), k) if not np.isnan(x))
            filas.append([tema, desc, str(int(n.loc[(conj, var)])), f"{nombre(fila.index[0])} ({num(fila.iloc[0])})",
                          f"{nombre(fila.index[1])} ({num(fila.iloc[1])})", num(k),
                          num(t.loc[var].get("interpolacion", np.nan))])
            colores.append(["white", "white", "white", VERDE if fila.index[0].startswith("kalman") else AMARILLO,
                            "white", "white", "white"])
        inf.sitio(0.12)
        inf.titulo(TITULO[conj], 2)
        inf.tabla(["Tema", "Variable", "Series", "Mejor método (error)", "Segundo (error)", "Mejor Kalman",
                   "Interp. lineal"], filas, anchos=[0.11, 0.29, 0.06, 0.18, 0.18, 0.09, 0.09], colores=colores,
                  tam=6, alineacion=["left", "left", "center", "center", "center", "center", "center"])
    inf.nota("Verde: gana Kalman (con o sin explicativas); amarillo: gana otro método. «Mejor Kalman»: el menor error de "
             "Kalman y Kalman con explicativas. Error medio de todos los escenarios de la variable; sin HyperImpute (solo "
             "se probó en una muestra).")
    a = v.loc["anual"].unstack()
    gana_k = [x for x in a.index if a.loc[x].dropna().idxmin().startswith("kalman")]
    inf.parrafo("Lo que se ve en las anuales:", 8.5, negrita=True)
    inf.vinetas([
        f"Kalman gana en {len(gana_k)} de los {len(a)} indicadores. Con más margen, en los de tendencia lenta y "
        "constante: población urbana, población de 65 o más años, mortalidad infantil, superficie forestal, internet y "
        "PIB por habitante (errores de solo 0,02 a 0,16). Son series que suben o bajan casi en línea recta durante años "
        "(la población urbana crece cada año un poco); Kalman sigue esa pendiente, sobre todo cuando el hueco está al "
        "final de la serie, donde una interpolación solo puede repetir el último dato. En las renovables y la inversión "
        "extranjera gana por muy poco.",
        "En las series que cambian de ritmo (paro, exportaciones, inversión, matrícula, actividad femenina) ganan PCHIP o "
        "makima por poco: curvas suaves que no se pasan de los datos.",
        "En las series casi de ruido (crecimiento del PIB, inflación) todos los métodos se equivocan mucho (más de 0,6), "
        "y gana lo que menos se arriesga. Ahí ninguna imputación es fiable.",
        "Por tema no hay un patrón: dentro de economía, salud o medio ambiente hay series de los tres tipos. Lo que "
        "decide es cómo es la serie (tendencia lenta, cambios de ritmo o ruido), no de qué trata. Por eso la tabla por "
        "características sirve para extrapolar a cualquier tema.",
    ], tam=8.2)


def comprobacion(carpeta):
    """Resumen de la comparación con MATLAB y R de una carpeta de casos."""
    ruta = os.path.join(COMPROBACION, carpeta)
    casos = pd.read_csv(os.path.join(ruta, "casos.csv"))
    entrada = pd.read_csv(os.path.join(ruta, "entrada.csv"), usecols=["caso", "original"])
    sd = entrada.groupby("caso").original.std().rename("sd")
    salida = {"casos": len(casos)}
    for programa in ("matlab", "r"):
        t = pd.read_csv(os.path.join(ruta, f"{programa}.csv")).merge(sd, on="caso")
        deterministas = t[t.metodo != "kalman"]
        salida[programa] = {
            "metodos": sorted(deterministas.metodo.unique()),
            "max_dif": deterministas.groupby("metodo").max_dif.max(),
            "comparados": deterministas.groupby("metodo").max_dif.apply(lambda s: int(s.notna().sum())),
        }
        if programa == "r":
            k = t[t.metodo == "kalman"].dropna(subset=["rmse_r", "rmse_programa"]).copy()
            k["eR"], k["eP"], k["dif"] = k.rmse_r / k.sd, k.rmse_programa / k.sd, k.max_dif / k.sd
            salida["kalman"] = {"casos": len(k), "error_r": k.eR.mean(), "error_herr": k.eP.mean(),
                                "gana_herr": 100 * (k.eP < k.eR).mean(), "dif_mediana": 100 * k.dif.median(),
                                "dif_95": 100 * k.dif.quantile(0.95), "pares": k[["eR", "eP"]].to_numpy()}
    return salida


def fila_decision(d, conjunto, grupo, ambito="herramienta"):
    t = d["decision"]
    f = t[(t.conjunto == conjunto) & (t.grupo == grupo) & (t.ambito == ambito)]
    return None if f.empty else f.iloc[0]


def ranking(d, conjunto, grupo, ambito="herramienta"):
    r = d["ranking"]
    return r[(r.conjunto == conjunto) & (r.grupo == grupo) & (r.ambito == ambito)].sort_values("error_medio")


def error_de(d, conjunto, grupo, metodo, ambito="herramienta"):
    r = ranking(d, conjunto, grupo, ambito)
    f = r[r.metodo == metodo]
    return float(f.error_medio.iat[0]) if len(f) else np.nan


def mejor_sin_explicativas(d, conjunto, grupo):
    r = ranking(d, conjunto, grupo)
    r = r[~r.metodo.isin(CON_EXPLICATIVAS)]
    return (r.metodo.iat[0], float(r.error_medio.iat[0])) if len(r) else (None, np.nan)


def celda(f, empatados=2):
    """Texto de una celda de la tabla de decisión: el método, y los empatados con él si los hay."""
    if f is None:
        return "—"
    texto = nombre(f.recomendado)
    if f.seguridad == "empate" and f.empatados:
        otros = [nombre(m) for m in f.empatados.split(", ")]
        texto += " ≈ " + ", ".join(otros[:empatados]) + (f" y {len(otros) - empatados} más" if len(otros) > empatados else "")
    return f"{texto}\n({num(f.error)}; {TEXTO_SEG[f.seguridad]})"


# =============================================================== gráficos

def g_ejemplos(fig, caja):
    """Una serie de ejemplo de cada conjunto, para ver cómo son los datos."""
    ejemplos = [("mensual_ue", "ES", "comercio_minorista", "Mensual: comercio minorista de España"),
                ("mensual_ue_sa", "ES", "comercio_minorista", "La misma, desestacionalizada"),
                ("trimestral_ue", "ES", "pib", "Trimestral: PIB de España"),
                ("trimestral_ue_sa", "ES", "pib", "El mismo, desestacionalizado"),
                ("anual", "ESP", "paro", "Anual: paro de España (%)"),
                ("anual", "ESP", "crecimiento_pib", "Anual: crecimiento del PIB de España (%)"),
                ("anual_corta", "IND", "esperanza_vida", "Anual corta: esperanza de vida en India"),
                ("diaria", "Dongsi", "PM2.5", "Diaria: PM2.5 en Dongsi (Pekín)")]
    x, y, w, h = caja
    for i, (conjunto, unidad, var, titulo) in enumerate(ejemplos):
        fila, col = divmod(i, 2)
        ax = fig.add_axes([x + w * (0.07 + 0.5 * col), y + h * (0.79 - 0.25 * fila), w * 0.41, h * 0.16])
        fechas, series = conjuntos.cargar(conjunto, unidad)
        v = series[var]
        ax.plot(np.arange(len(v)), v, color=AZUL, lw=0.7)
        paso = max(1, len(fechas) // 4)
        ax.set_xticks(range(0, len(fechas), paso))
        ax.set_xticklabels([str(fechas[j])[:7] for j in range(0, len(fechas), paso)], fontsize=6)
        ax.tick_params(labelsize=6)
        ax.set_title(titulo, fontsize=7.5, loc="left")
        limpiar(ax)


def g_ranking(d, conjunto, cuantos=7):
    """Los mejores métodos en cada grupo de huecos de un conjunto, con el intervalo del 95 % de su diferencia."""
    def dibujar(fig, caja):
        x, y, w, h = caja
        for i, grupo in enumerate(GRUPOS):
            r = ranking(d, conjunto, grupo).head(cuantos)
            fila, col = divmod(i, 2)
            ax = fig.add_axes([x + w * (0.2 + 0.52 * col), y + h * (0.56 - 0.5 * fila), w * 0.28, h * 0.36])
            if r.empty:
                ax.set_axis_off()
                continue
            pos = np.arange(len(r))[::-1]
            colores = [AZUL if m.startswith("kalman") else GRIS for m in r.metodo]
            err = r.error_medio.to_numpy()
            bajo = np.clip(r.diferencia - r.ic95_bajo, 0, None).to_numpy()
            alto = np.clip(r.ic95_alto - r.diferencia, 0, None).to_numpy()
            ax.barh(pos, err, color=colores, height=0.65, xerr=[bajo, alto], error_kw={"lw": 0.6, "capsize": 1.5})
            for p, e, s in zip(pos, err, r.seguridad_frente_al_mejor):
                marca = {"empate": " ≈", "media": "", "alta": "", "—": " ★"}[s]
                ax.text(e, p, f" {num(e)}{marca}", va="center", fontsize=6)
            ax.set_yticks(pos)
            ax.set_yticklabels([nombre(m) for m in r.metodo], fontsize=6.3)
            ax.set_xlim(0, err.max() * 1.35)
            ax.tick_params(axis="x", labelsize=6)
            ax.set_title(GRUPO_CORTO[grupo], fontsize=8, loc="left")
            limpiar(ax)
    return dibujar


def g_desestacionalizar(d):
    """Error de Kalman e interpolación en las mismas series, originales y desestacionalizadas."""
    metodos = ["kalman_explicativas", "kalman", "interpolacion", "makima", "media_estacional"]

    def dibujar(fig, caja):
        x, y, w, h = caja
        for i, base in enumerate(["mensual_ue", "trimestral_ue"]):
            ax = fig.add_axes([x + w * (0.07 + 0.5 * i), y + h * 0.2, w * 0.41, h * 0.68])
            ancho = 0.38
            for j, (conj, color, etiqueta) in enumerate([(base, AZUL, "original"), (base + "_sa", "#8fb4ee", "desestacionalizada")]):
                valores = [np.mean([error_de(d, conj, g, m) for g in GRUPOS]) for m in metodos]
                ax.bar(np.arange(len(metodos)) + (j - 0.5) * ancho, valores, ancho, color=color, label=etiqueta)
                for k, v in enumerate(valores):
                    if not np.isnan(v):
                        ax.text(k + (j - 0.5) * ancho, v, num(v), ha="center", va="bottom", fontsize=5.5)
            ax.set_xticks(range(len(metodos)))
            ax.set_xticklabels(["Kalman con\nexplicativas", "Kalman", "Interpolación\nlineal", "Makima",
                                "Media\nestacional"], fontsize=6)
            ax.set_title(CORTO[base], fontsize=8.5, loc="left")
            ax.tick_params(axis="y", labelsize=6)
            limpiar(ax)
            if i == 0:
                ax.set_ylabel("Error medio (4 grupos de huecos)", fontsize=6.5)
                ax.legend(fontsize=6.5, frameon=False)
    return dibujar


def g_hyperimpute(d):
    """Mejor método de la herramienta frente a HyperImpute (missforest), por conjunto y grupo."""
    filas = []
    for conj in ["mensual_ue", "trimestral_ue", "anual", "diaria"]:
        for g in GRUPOS:
            r = ranking(d, conj, g, "con HyperImpute")
            if r.empty:
                continue
            herr = r[~r.metodo.str.startswith("hi_")].iloc[0]
            hi = r[r.metodo.str.startswith("hi_")]
            if len(hi):
                filas.append((f"{CORTO[conj]} · {GRUPO_CORTO[g]}", herr.error_medio, hi.error_medio.iat[0]))

    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.33, abajo=0.1, arriba=0.04)
        pos = np.arange(len(filas))[::-1]
        for p, (_, a, b) in zip(pos, filas):
            ax.plot([a, b], [p, p], color="#cccccc", lw=1.2, zorder=1)
        ax.scatter([f[1] for f in filas], pos, color=AZUL, s=18, zorder=2, label="Mejor método de la herramienta")
        ax.scatter([f[2] for f in filas], pos, color=NARANJA, s=18, zorder=2, label="HyperImpute (missforest)")
        ax.set_yticks(pos)
        ax.set_yticklabels([f[0] for f in filas], fontsize=6.3)
        ax.set_xlabel("Error medio (RMSE estandarizado; más bajo es mejor)", fontsize=7)
        ax.tick_params(axis="x", labelsize=6.5)
        ax.legend(fontsize=6.5, frameon=False, loc="lower right")
        limpiar(ax)
    return dibujar, filas


def g_kalman_r(d):
    """Error de Kalman en R (imputeTS) frente a la herramienta, caso a caso, en las tres frecuencias."""
    def dibujar(fig, caja):
        x, y, w, h = caja
        for i, (carpeta, titulo) in enumerate([("escenarios", "Mensual"), ("escenarios_trimestral_ue", "Trimestral"),
                                               ("escenarios_anual", "Anual")]):
            k = d["comprobacion"][carpeta]["kalman"]
            ax = fig.add_axes([x + w * (0.06 + 0.33 * i), y + h * 0.18, w * 0.26, h * 0.7])
            p = k["pares"]
            tope = np.percentile(p, 99) * 1.05
            ax.scatter(p[:, 0], p[:, 1], s=4, alpha=0.35, color=AZUL, edgecolors="none")
            ax.plot([0, tope], [0, tope], color=GRIS_OSCURO, lw=0.7, ls="--")
            ax.set_xlim(0, tope)
            ax.set_ylim(0, tope)
            ax.set_title(f"{titulo} ({k['casos']} casos)", fontsize=8, loc="left")
            ax.set_xlabel("Error con R (imputeTS)", fontsize=6.5)
            if i == 0:
                ax.set_ylabel("Error con la herramienta", fontsize=6.5)
            ax.tick_params(labelsize=6)
            limpiar(ax)
    return dibujar


# =============================================================== secciones

def portada(inf):
    inf.y = 0.8
    inf.fig.text(IZQ, inf.y, "Qué método de imputación\nusar con cada tipo de datos", fontsize=24, fontweight="bold", va="top")
    inf.fig.text(IZQ, inf.y - 0.11, "Informe final del banco de pruebas ampliado: 7 conjuntos de datos reales (diarios, "
                 "mensuales,\ntrimestrales y anuales), más de 120.000 casos, y comprobación externa con MATLAB y R",
                 fontsize=11, color=GRIS_OSCURO, va="top")
    inf.fig.text(IZQ, inf.y - 0.17, f"Laboratorio de señales · {datetime.date.today().strftime('%d/%m/%Y')}", fontsize=9,
                 color=GRIS_OSCURO, va="top")
    inf.y = 0.55
    inf.titulo("Contenido", 2)
    inf.parrafo("0. Introducción: qué se ha hecho y qué es cada cosa", 9.5, negrita=True)
    inf.parrafo("Para qué es este informe, todo lo que se ha hecho paso a paso, qué son HyperImpute y PyPOTS (las "
                "alternativas externas), un glosario de cada término y cómo leer el resto.", 8.8, sangria=0.02)
    inf.parrafo("Parte I. Qué método usar con cada tipo de datos (7 conjuntos, más de 120.000 casos)", 9.5, negrita=True)
    inf.parrafo("La tabla de decisión, la guía para series nuevas, por qué la herramienta lo hace bien, los datos, los "
                "resultados por tipo de datos y por características, el efecto de desestacionalizar, HyperImpute y la "
                "comprobación con MATLAB y R en las tres frecuencias.", 8.8, sangria=0.02)
    inf.parrafo("Parte II. Estudio detallado con series mensuales (el informe anterior, completo)", 9.5, negrita=True)
    inf.parrafo("Proceso, cómo se mide el error, los 14 escenarios dibujados, los 19 métodos explicados, las "
                "comprobaciones a mano (12 meses sueltos, bloque de 6 meses, crisis de 2008), escenario a escenario con "
                "el porqué, por serie, intervalos, tiempos y la criba de 46 redes de PyPOTS.", 8.8, sangria=0.02)
    inf.parrafo("Parte III. Tablas de errores por escenario, limitaciones y anexo", 9.5, negrita=True)
    inf.parrafo("Para cada conjunto, el error de cada método en cada escenario; y cómo repetirlo todo.", 8.8, sangria=0.02)


def tablas_resumen(inf, d, dm):
    """Las dos tablas resumen: qué funciona en cada escenario mensual (con HyperImpute y PyPOTS) y en cada tipo de datos
    y de hueco (con HyperImpute)."""
    g = dm["global"]
    pp = dm["pp_global"]
    inf.titulo("Tabla resumen 1. Series mensuales: el mejor método en cada escenario", 3)
    inf.parrafo("Primera prueba: 18 series mensuales de Eurostat (comercio minorista, producción industrial y paro de 6 "
                "países), 14 escenarios. Error medio (0 = perfecto). En verde, el mejor de la fila; PyPOTS solo se "
                "probó en 2 escenarios (en 6 series).", 8.2)
    filas, colores = [], []
    for e in ic.ESCENARIOS:
        sub = g[g.escenario == e].set_index("metodo").rmse_est
        herr = sub[[m for m in sub.index if not m.startswith("hi_")]]
        sin_k = herr[[m for m in herr.index if not m.startswith("kalman")]]
        hi = sub[[m for m in sub.index if m.startswith("hi_")]]
        celdas = [(herr.idxmin(), herr.min()), (sin_k.idxmin(), sin_k.min()), (hi.idxmin(), hi.min())]
        p = pp[(pp.escenario == e) & pp.metodo.str.startswith("pp_")]
        celdas.append((p.loc[p.rmse_est.idxmin(), "metodo"], p.rmse_est.min()) if len(p) else (None, np.nan))
        mejor = min(v for _, v in celdas if not np.isnan(v))
        filas.append([ic.LARGO[e]] + [f"{nombre(m).replace('HyperImpute: ', '').replace('PyPOTS: ', '')} "
                                      f"({num(v)})" if m else "no probado" for m, v in celdas])
        colores.append(["white"] + [VERDE if (not np.isnan(v) and v == mejor) else "white" for _, v in celdas])
    inf.tabla(["Escenario", "Mejor de la herramienta", "Mejor de la herramienta sin Kalman", "Mejor de HyperImpute",
               "Mejor de PyPOTS"], filas, anchos=[0.28, 0.19, 0.19, 0.17, 0.17], colores=colores, tam=6.3,
              negrita_col0=True, alineacion=["left", "center", "center", "center", "center"])
    inf.nota("En PyPOTS, los escenarios probados fueron meses sueltos al azar y bloque de 6 meses; en el resto, «no "
             "probado». Los nombres de HyperImpute y PyPOTS son sus modelos (p. ej. sklearn_missforest, FreTS).")
    inf.titulo("Tabla resumen 2. Todos los tipos de datos: el mejor método y HyperImpute", 3)
    inf.parrafo("Banco ampliado: 7 tipos de datos × 4 tipos de hueco. El mejor método de la herramienta, su error y su "
                "seguridad (en todas las series); y, donde se probó, HyperImpute (missforest) frente al mejor de la "
                "herramienta en las mismas series. PyPOTS no se probó aquí (no mejoró a Kalman en la primera prueba).",
                8.2)
    filas, colores = [], []
    for conj in CONJUNTOS:
        for grupo in GRUPOS:
            f = fila_decision(d, conj, grupo)
            r = ranking(d, conj, grupo, "con HyperImpute")
            if len(r):
                hi = r[r.metodo.str.startswith("hi_")].error_medio.iat[0]
                herr = r[~r.metodo.str.startswith("hi_")].iloc[0]
                seg_hi = r[r.metodo.str.startswith("hi_")].seguridad_frente_al_mejor.iat[0]
                if hi < herr.error_medio:
                    quien, color = "HyperImpute (empate)" if seg_hi == "—" else "HyperImpute", AMARILLO
                    quien = "Empate" if fila_decision(d, conj, grupo, "con HyperImpute").seguridad == "empate" else quien
                else:
                    quien, color = ("Herramienta" if seg_hi != "empate" else "Empate"), (VERDE if seg_hi != "empate"
                                                                                       else GRIS_F)
                hi_txt, herr_txt = num(hi), f"{nombre(herr.metodo)} ({num(herr.error_medio)})"
            else:
                quien, color, hi_txt, herr_txt = "no probado", "white", "—", "—"
            filas.append([CORTO[conj] if grupo == GRUPOS[0] else "", GRUPO_CORTO[grupo],
                          f"{nombre(f.recomendado)} ({num(f.error)})", TEXTO_SEG[f.seguridad], hi_txt, herr_txt, quien])
            colores.append(["white", "white", COLOR_SEG[f.seguridad], COLOR_SEG[f.seguridad], "white", "white", color])
    inf.tabla(["Tipo de datos", "Hueco", "Mejor de la herramienta (error)", "Seguridad", "HyperImpute",
               "Herramienta en las mismas series", "¿Quién gana?"], filas,
              anchos=[0.13, 0.13, 0.2, 0.11, 0.09, 0.2, 0.14], colores=colores, tam=5.9, negrita_col0=True,
              alineacion=["left", "left", "center", "center", "center", "center", "center"])
    inf.nota("«¿Quién gana?»: Herramienta = su mejor método tiene menos error que HyperImpute y la diferencia no es "
             "casualidad; Empate = la diferencia podría ser casualidad. HyperImpute solo se probó en mensual, trimestral, "
             "anual (300 series) y diaria.")
    tabla_resumen_variables(inf, d)


CORTO_METODO = {"kalman_explicativas": "Kalman + expl.", "kalman": "Kalman", "interpolacion": "Lineal",
                "media_movil_pond": "M. móvil pond.", "media_movil_pond_atras": "M. móvil pond. (ant.)",
                "polinomica": "Spline", "siguiente_valor": "Siguiente valor", "ultimo_valor": "Último valor"}


def tabla_resumen_variables(inf, d):
    """Tabla resumen 3: cada variable (filas) en cada tipo de datos (columnas), con el método que gana."""
    v = d["por_variable"]
    inf.titulo("Tabla resumen 3. Cada variable: qué método gana en cada tipo de datos", 3)
    inf.parrafo("Las mismas variables pueden aparecer en varios tipos de datos (el paro es mensual, trimestral y anual). "
                "Cada celda dice el método con menos error medio en esa variable y su error. Verde: gana Kalman; "
                "amarillo: gana otro método; «·»: la variable no está en ese tipo de datos.", 8.2)
    mejor = {}
    for conj in CONJUNTOS:
        t = v.loc[conj].unstack()
        for var in t.index:
            fila = t.loc[var].dropna().sort_values()
            mejor[(var, conj)] = (fila.index[0], fila.iloc[0])
    variables = sorted({var for var, _ in mejor},
                       key=lambda x: (nombre_variable("anual" if x in conjuntos.INDICADORES else "mensual_ue", x)[0], x))
    filas, colores = [], []
    for var in variables:
        conj_ref = next(c for c in CONJUNTOS if (var, c) in mejor)
        tema, desc = nombre_variable(conj_ref, var)
        fila, col = [tema, desc.split(",")[0]], ["white", "white"]
        for conj in CONJUNTOS:
            if (var, conj) in mejor:
                m, e = mejor[(var, conj)]
                fila.append(f"{CORTO_METODO.get(m, nombre(m))}\n({num(e)})")
                col.append(VERDE if m.startswith("kalman") else AMARILLO)
            else:
                fila.append("·")
                col.append("white")
        filas.append(fila)
        colores.append(col)
    inf.tabla(["Tema", "Variable", *(CORTO[c] for c in CONJUNTOS)], filas,
              anchos=[0.09, 0.19] + [0.72 / len(CONJUNTOS)] * len(CONJUNTOS), colores=colores, tam=5.6,
              alineacion=["left", "left"] + ["center"] * len(CONJUNTOS))
    inf.nota("Error medio de todos los escenarios de la variable (media de sus series), con los métodos de la "
             "herramienta. El detalle, con el segundo método y cómo quedan Kalman y la interpolación, está en el apartado "
             "«Por variable».")


def introduccion(inf, d=None, dm=None):
    Informe.titulo(inf, "0. Introducción: qué se ha hecho y qué es cada cosa")   # sin numerar: va antes del 1
    inf.titulo("Para qué es este informe", 2)
    inf.parrafo("La herramienta de imputación del Laboratorio de señales rellena los datos que faltan en una serie "
                "temporal con 19 métodos distintos. Antes de fiarse de ella hay que responder dos preguntas:")
    inf.numerada([
        "¿Calcula bien? Es decir, ¿cada método da lo que dice su definición, igual que lo calcularían MATLAB o R?",
        "¿Qué método acierta más? Y, sobre todo, ¿depende del tipo de datos (mensuales, anuales, con estacionalidad…) y "
        "del tipo de hueco (un dato suelto, un año entero, una crisis…)? ¿Con qué seguridad se puede decir?",
    ])
    inf.parrafo("Este informe responde a las dos con datos reales y con comprobaciones independientes, y acaba en una "
                "tabla de decisión: «para este tipo de datos y este hueco, usa este método; lo decimos con seguridad alta, "
                "media o es un empate; y la herramienta lo calcula bien porque…».")
    inf.parrafo("Para medir cuánto acierta cada método se quitan datos que sí se conocen (por ejemplo, marzo valía "
                "108), se imputan y se mide la diferencia. Repetido en miles de series y huecos, eso dice qué método se "
                "equivoca menos y en qué situaciones.")
    inf.titulo("Todo lo que se ha hecho, paso a paso", 2)
    inf.tabla(["Paso", "Qué se hizo", "Para qué", "Resultado"], [
        ["1. Tests contra referencias",
         "A cada método se le dan los mismos datos que a una librería de referencia y se exige el mismo resultado:\n"
         "· interpolaciones (lineal, spline, PCHIP, makima): scipy;\n"
         "· último/siguiente valor, media, mediana: pandas;\n"
         "· regresión, media estacional y Kalman: statsmodels;\n"
         "· EM e imputación múltiple: el paquete norm de R.\n"
         "Con series de 60 datos y 6 tipos de hueco, cada uno con 3 series distintas:\n"
         "1) uno suelto (el dato 20);\n"
         "2) un bloque de 10 seguidos;\n"
         "3) al principio (los 5 primeros);\n"
         "4) al final (los 8 últimos);\n"
         "5) junto a los bordes (el 2.º y 3.º y los penúltimos), donde cuentan las pendientes de los extremos;\n"
         "6) varios a la vez (4 huecos de distinto largo).\n"
         "Más de 240 tests automáticos.",
         "¿Hace bien la cuenta cada método, también en los casos raros (bordes, huecos al principio o al final)?",
         "Todos pasan. Se metieron 5 errores a propósito (p. ej. un 1 % de error en un borde de makima, un 2 % más en la "
         "desviación del EM) y los tests cazaron los 5."],
        ["2. Comprobación a mano",
         "En el comercio minorista de España (2005-2024) se quitaron datos de 3 formas:\n"
         "· 12 meses sueltos, repartidos entre 2006 y 2023;\n"
         "· un bloque de 6 meses seguidos;\n"
         "· la crisis de 2008 (12 meses, de 2008-09 a 2009-08).\n"
         "Los 15 métodos deterministas se programaron de nuevo en MATLAB según su definición; Kalman y los 2 métodos "
         "aleatorios (regresión estocástica, imputación múltiple) se calcularon en R (imputeTS y norm), sin mirar el "
         "código de la herramienta.",
         "¿Lo confirma alguien que no escribió el código?",
         "Coinciden: diferencias de redondeo en los 15 de MATLAB; en los aleatorios, la misma distribución que R (200 "
         "repeticiones)."],
        ["3. Comprobación por escenarios (mensual)",
         "Los mismos huecos que el banco de pruebas: 972 casos = 18 series × 14 escenarios (los 9 propios y los 5 de "
         "PyGrinder) × repeticiones, imputados en MATLAB y en R.",
         "¿Coincide en todos los tipos de hueco, no solo en 3?",
         "15 métodos iguales que MATLAB, 6 iguales que R; Kalman tan preciso como el de R."],
        ["4. Precisión con datos mensuales",
         "18 series de Eurostat (6 países: España, Alemania, Francia, Italia, Portugal y Países Bajos × comercio "
         "minorista, producción industrial y paro), con precios y confianza del consumidor como explicativas.\n"
         "14 escenarios:\n"
         "· 9 propios: meses sueltos al azar (MCAR), según el paro (MAR) y cuando la serie está baja (MNAR); bloques "
         "de 3, 6 y 12 meses; crisis de 2008, confinamiento de 2020 y últimos 6 meses;\n"
         "· 5 de PyGrinder: al azar, según las explicativas, los valores más altos, más en una época y tramos de 6 "
         "meses.\n"
         "Los 19 métodos de la herramienta frente a HyperImpute (14 modelos) y una criba de 46 redes de PyPOTS.",
         "¿Qué método acierta más con datos reales?",
         "Kalman, con diferencia: se equivoca entre 2 y 3 veces menos. Ninguna librería externa lo mejora."],
        ["5. Banco de pruebas ampliado",
         "7 conjuntos de datos de todo tipo:\n"
         "· mensual (UE, 27 países), original y desestacionalizada;\n"
         "· trimestral (UE: PIB, consumo, inversión, exportaciones, empleo), original y desestacionalizada;\n"
         "· anual (Banco Mundial, 60 países × 22 indicadores de economía, salud, educación, demografía, medio ambiente y "
         "tecnología) y anual corta (últimos 15 años);\n"
         "· diaria (calidad del aire en 8 estaciones de Pekín).\n"
         "En cada uno, 9 o 10 escenarios con el tamaño adaptado a la frecuencia: un 10 % de puntos sueltos (MCAR, MAR, "
         "MNAR), 3 bloques (p. ej. 2, 4 y 8 trimestres), las épocas difíciles (crisis, pandemia, invierno) y el final. "
         "106.941 casos con la herramienta y 17.475 con HyperImpute (missforest), en una noche (unas 17 horas).",
         "¿Depende el mejor método del tipo de datos? ¿Se puede extrapolar a cualquier serie?",
         "Sí: lo decide sobre todo la estacionalidad (y, en las series cortas, el largo)."],
        ["6. Análisis con nivel de seguridad",
         "Cada serie se describe por sus características (largo, estacionalidad, suavidad, saltos, cuánto la explican "
         "sus explicativas). Para cada tipo de datos y de hueco, el mejor método se compara serie a serie con cada uno "
         "de los demás: porcentaje de series que gana e intervalo del 95 % de la diferencia (bootstrap, 2.000 "
         "remuestreos).",
         "¿Es seguro o podría ser suerte?",
         "La tabla de decisión, con seguridad alta, media o empate, por conjunto y por características."],
        ["7. Comprobación externa (trimestral y anual)",
         "Muestras fijas de 20 series trimestrales y 20 anuales, con los escenarios de su frecuencia y 2 repeticiones "
         "(300 y 296 casos), imputadas de nuevo en MATLAB y R con los mismos scripts que en el paso 3.",
         "¿Calcula bien también fuera de lo mensual (sin estacionalidad, periodo 4)?",
         "Iguales que MATLAB y R (redondeo); Kalman tan preciso como el de R."],
    ], anchos=[0.15, 0.49, 0.16, 0.2], tam=6.3, negrita_col0=True, alineacion=["left", "left", "left", "left"])
    inf.titulo("Qué es HyperImpute y por qué se compara con él", 2)
    inf.parrafo("Para saber si la herramienta imputa bien no basta con compararla consigo misma: hay que enfrentarla a "
                "lo mejor que existe fuera. HyperImpute es una librería de Python de código abierto del van der Schaar Lab "
                "(Universidad de Cambridge), publicada en 2022 en ICML, uno de los principales congresos de aprendizaje "
                "automático (Jarrett y otros, «HyperImpute: Generalized Iterative Imputation with Automatic Model "
                "Selection»). Reúne en un solo paquete los métodos de imputación más usados en la investigación.")
    inf.parrafo("Cómo imputa. Ve los datos como una tabla: cada fila es una fecha y cada columna una variable (la serie "
                "a imputar y sus explicativas). Imputa por rondas:", 8.8)
    inf.numerada([
        "Rellena provisionalmente cada hueco con la media de su columna.",
        "Para cada columna con huecos, entrena un modelo que la predice a partir de las demás columnas de la misma fila, "
        "y con él sustituye los valores provisionales.",
        "Repite las rondas hasta que los valores imputados dejan de cambiar. La versión «hyperimpute» elige además, "
        "columna a columna, qué modelo funciona mejor.",
    ], tam=8.5)
    inf.parrafo("Ejemplo: para imputar el PIB del primer trimestre de 2009, missforest busca, en los trimestres en que sí "
                "se conoce el PIB, los que tienen un empleo, un consumo y una inversión parecidos a los de ese trimestre, y "
                "promedia su PIB. Lo hace con un bosque aleatorio: cientos de árboles de decisión del tipo «si el "
                "empleo < X y el consumo > Y, el PIB vale Z».", 8.5)
    inf.vinetas([
        "Qué modelos tiene: los clásicos (media, mediana, EM, ICE, MICE, missforest, softimpute, sinkhorn) y redes "
        "neuronales (GAIN, MIWAE, MIRACLE), más el propio hyperimpute, que los combina. En el estudio mensual se "
        "probaron 14; el mejor fue missforest, y es el que se ha usado en el banco de pruebas ampliado.",
        "Su punto fuerte: aprovecha muy bien las relaciones entre variables, aunque no sean lineales.",
        "Su punto débil con series temporales: no sabe que las filas van en orden. Para él, enero de 2009 no está «al "
        "lado» de diciembre de 2008, así que no usa los datos vecinos ni la estacionalidad. Solo mira las demás "
        "variables de la misma fecha. Por eso pierde frente a Kalman, sobre todo en series con estacionalidad y en "
        "bloques largos, y se queda cerca en las anuales, donde la estacionalidad no existe.",
        "Cómo se ha usado: con los mismos huecos, la misma serie y las mismas explicativas que la herramienta, con sus "
        "parámetros por defecto.",
    ], tam=8.3)
    inf.parrafo("PyPOTS, la otra alternativa externa, sí está pensada para series temporales: es una librería de redes "
                "neuronales (transformers, redes recurrentes, modelos de difusión) para series con huecos. En el estudio "
                "mensual se cribaron 46 de sus modelos y ninguno mejoró a Kalman: con 240 datos por serie, las redes "
                "no tienen bastante para aprender. Por eso no se repitió en el banco ampliado.", 8.5)
    inf.titulo("Qué es cada cosa", 2)
    inf.parrafo("Los términos que aparecen en el informe, de lo más general a lo más técnico:", 8.5)
    inf.tabla(["Término", "Qué es", "Ejemplo"], [
        ["Serie (o explicada)", "La variable a la que le faltan datos y que se quiere rellenar.",
         "El PIB trimestral de España."],
        ["Explicativas", "Otras series de las mismas fechas que ayudan a estimar la que falta. Algunos métodos las usan "
         "(regresión, EM, imputación múltiple, Kalman con explicativas) y otros no.",
         "El empleo y el consumo, para imputar el PIB."],
        ["Conjunto", "Un grupo de series de la misma fuente y frecuencia. Hay 7 (apartado «Los datos»).",
         "Anual del Banco Mundial: 60 países × 22 indicadores."],
        ["Escenario", "Una forma concreta de quitar datos para la prueba.",
         "Bloque de 12 meses; la crisis de 2008; el 10 % al azar."],
        ["Caso", "Una serie con unos huecos concretos: serie × escenario × repetición.",
         "Paro de Italia, bloque de 6 meses, repetición 3."],
        ["Repetición", "Los escenarios al azar se repiten con huecos distintos (5 o 10 veces), para no depender de la "
         "suerte de dónde cayó el hueco.", "10 sorteos distintos de qué meses faltan."],
        ["MCAR, MAR, MNAR", "Los tres tipos de hueco de la literatura: al azar (MCAR); faltan más cuando otra variable "
         "tiene cierto valor (MAR); faltan más según el propio dato (MNAR, el más difícil).",
         "MNAR: no se publica el dato de un mes malo."],
        ["Estacionalidad", "Un patrón que se repite cada año (o cada semana en datos diarios).",
         "Ventas que suben en diciembre todos los años."],
        ["Desestacionalizar", "Quitar ese patrón a la serie (lo hace Eurostat) para ver solo la tendencia.",
         "Ventas de diciembre «como si fuera un mes normal»."],
        ["Suavidad", "Cuánto se parece cada dato al anterior (de 0 a 1).", "Población: 0,99; crecimiento del PIB: 0,1."],
        ["RMSE estandarizado (error)", "El error típico de lo imputado dividido entre lo que varía la serie. 0 es "
         "perfecto; 1 es como rellenar con la media.", "Paro que varía 4 puntos, error de 0,8 puntos: 0,20."],
        ["Seguridad", "Si el mejor método gana de verdad: alta (gana en ≥ 80 % de las series y la diferencia no es "
         "casualidad), media (no es casualidad, pero gana en menos series) o empate.",
         "Kalman con explicativas en bloques trimestrales: alta."],
        ["Bootstrap / intervalo del 95 %", "Repetir el cálculo 2.000 veces sorteando las series, para ver cuánto podría "
         "variar la diferencia por azar. Si el intervalo no incluye el 0, no es casualidad.",
         "Diferencia 0,026, intervalo de 0,018 a 0,033."],
        ["Interpolación (lineal, PCHIP, makima, spline)", "Rellenar con una línea o una curva que pasa por los datos de "
         "alrededor. PCHIP y makima son curvas que no se pasan de los datos; la spline cúbica sí puede.",
         "Entre 104 y 110, la lineal pone 107."],
        ["Medias móviles", "La media de los datos cercanos (los de antes, o los de antes y después; ponderada = pesan "
         "más los más cercanos).", "Media de los 3 meses anteriores y los 3 siguientes."],
        ["Media estacional", "La tendencia más lo que suele valer ese mes en otros años.", "Diciembre: tendencia + pico "
         "medio de diciembre."],
        ["Regresión, EM, imputación múltiple", "Estiman el dato a partir de las explicativas. El EM y la imputación "
         "múltiple, además, tienen en cuenta la incertidumbre.", "PIB = a + b × empleo."],
        ["Kalman", "Un modelo que separa la serie en nivel, pendiente y estacionalidad, y los sigue en el tiempo; con "
         "explicativas, las añade al modelo. Da también un intervalo de confianza.", "Sabe que en diciembre toca pico."],
        ["HyperImpute", "Librería de imputación de la Universidad de Cambridge (explicada arriba). En la primera prueba "
         "(mensual) se probaron sus 14 modelos; en el banco ampliado, solo el mejor, missforest (bosques aleatorios).",
         "missforest: 0,78 de error en mensual, frente a 0,32 de Kalman."],
        ["PyPOTS y PyGrinder", "PyPOTS: librería de redes neuronales para series con huecos (se cribaron 46 modelos). "
         "PyGrinder: su generador de huecos, usado para 5 escenarios del estudio mensual.", "—"],
        ["MATLAB, R, imputeTS", "Programas de cálculo independientes de la herramienta, usados para comprobar que da lo "
         "mismo. imputeTS es el paquete de R que tiene Kalman para imputar.", "—"],
    ], anchos=[0.2, 0.52, 0.28], tam=6.2, negrita_col0=True, alineacion=["left", "left", "left"])
    if d is not None:
        inf.titulo("Tablas resumen: qué funciona en cada caso, frente a HyperImpute y PyPOTS", 2)
        tablas_resumen(inf, d, dm)
    inf.titulo("Cómo leer el informe", 2)
    inf.vinetas([
        "Si solo hay tiempo para una página: el apartado 1, la tabla de decisión.",
        "Para una serie nueva que no está en el estudio: el apartado 2 (guía en 4 preguntas) y el de «Por características "
        "de la serie».",
        "Para saber si la herramienta es de fiar: el apartado 3 y el de «Comprobación externa con MATLAB y R».",
        "Parte II: el detalle del primer estudio (mensual), con gráficos de cada escenario y de lo que imputa cada método, "
        "y el porqué de cada resultado.",
        "Parte III: las tablas con el error de cada método en cada escenario, para consultar un caso concreto.",
    ])


def ejemplo_cambio_tendencia():
    """Una serie que sube +2 por paso hasta 120 y luego baja −2, con 5 datos quitados en la cima, imputada con el mismo
    Kalman que la herramienta (statsmodels, nivel y pendiente), solo hacia delante, en línea recta y con spline."""
    import warnings
    from scipy.interpolate import CubicSpline
    from statsmodels.tsa.statespace.structural import UnobservedComponents
    rng = np.random.default_rng(1)
    real = np.r_[np.arange(100, 121, 2.0), 120 - np.arange(1, 12) * 2.0] + rng.normal(0, 0.3, 22)
    y = real.copy()
    hueco = np.arange(9, 14)
    y[hueco] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modelo = UnobservedComponents(y, "local linear trend").fit(disp=0)
    t = np.arange(len(y))
    ok = ~np.isnan(y)
    return {"t": t, "real": real, "y": y, "hueco": hueco,
            "kalman": modelo.smoothed_state[0][hueco], "delante": modelo.predicted_state[0][hueco],
            "lineal": np.interp(hueco, t[ok], y[ok]),
            "spline": CubicSpline(t[ok], y[ok], bc_type="natural")(hueco),
            "pendientes": modelo.smoothed_state[1][[7, 15]]}


def kalman_cambio_tendencia(inf):
    e = ejemplo_cambio_tendencia()
    inf.titulo("Cómo imputa Kalman un cambio de tendencia", 2)
    inf.parrafo("Kalman ve la serie como dos piezas que va siguiendo dato a dato: el nivel (dónde está la serie ahora, "
                "p. ej. 116) y la pendiente (cuánto sube o baja en cada paso, p. ej. +2). Con estacionalidad hay una "
                "tercera pieza, el patrón de cada mes; con explicativas, también lo que dicen las otras series. Recorre "
                "la serie dos veces:")
    inf.numerada([
        "Hacia delante (filtro). Al llegar al hueco no hay datos, así que sigue con la última pendiente: 116, 118, "
        "120, 122… Si se quedara aquí, seguiría subiendo para siempre.",
        "Hacia atrás (suavizado). Ahora usa los datos de después del hueco: ve que al otro lado la serie está más baja "
        "y bajando, y corrige el tramo del medio para que encaje con los dos lados.",
    ])
    inf.parrafo(f"Ejemplo: una serie sube +2 por paso hasta 120 y luego baja −2; se quitan los 5 datos de la cima. "
                f"Kalman estima que antes subía {num(e['pendientes'][0])} por paso y después baja "
                f"{num(e['pendientes'][1])}, y une las dos pendientes con una curva que sube, se aplana y baja.")

    def dibujar(fig, caja):
        ax = ejes_en(fig, caja, izq=0.08, abajo=0.14)
        t, h = e["t"], e["hueco"]
        ax.plot(t, e["real"], color="#bbbbbb", lw=1, ls="--", label="Real (lo que se quitó, en gris)")
        ax.plot(t, e["y"], "o-", color="#1a1a1a", ms=3, lw=1, label="Datos conocidos")
        unir = lambda v: (np.r_[h[0] - 1, h, h[-1] + 1], np.r_[e["y"][h[0] - 1], v, e["y"][h[-1] + 1]])  # noqa: E731
        ax.plot(*unir(e["kalman"]), "o-", color=AZUL, ms=3.5, lw=1.6, label="Kalman")
        ax.plot(*unir(e["lineal"]), "s-", color=GRIS, ms=3, lw=1.2, label="Interpolación lineal")
        ax.plot(np.r_[h[0] - 1, h], np.r_[e["y"][h[0] - 1], e["delante"]], "^:", color=NARANJA, ms=3, lw=1.2,
                label="Kalman solo hacia delante")
        ax.axvspan(h[0] - 0.5, h[-1] + 0.5, color="#f6d5d5", alpha=0.5, lw=0)
        ax.set_xlabel("Paso (p. ej. mes)", fontsize=7)
        ax.tick_params(labelsize=6.5)
        ax.legend(fontsize=6.5, frameon=False, loc="lower center", ncol=3)
        limpiar(ax)
    inf.grafico(0.27, dibujar)
    filas = [[n] + [num(v, 1) for v in e[k]] for n, k in [("Real", "real"), ("Kalman", "kalman"),
                                                         ("Kalman solo hacia delante", "delante"),
                                                         ("Interpolación lineal", "lineal"), ("Spline cúbica", "spline")]]
    filas[0] = ["Real"] + [num(v, 1) for v in e["real"][e["hueco"]]]
    inf.tabla(["", "Hueco 1", "2", "3", "4", "5"], filas, anchos=[0.3] + [0.14] * 5, tam=7, negrita_col0=True)
    err = lambda k: np.max(np.abs(e[k] - e["real"][e["hueco"]]))  # noqa: E731
    inf.vinetas([
        f"Kalman dibuja la cima: se equivoca como mucho {num(err('kalman'), 1)} puntos, en el pico.",
        f"La interpolación lineal traza una recta de un lado a otro y se come la cima: falla hasta "
        f"{num(err('lineal'), 1)} puntos.",
        f"Solo hacia delante, Kalman no sabría que hubo un giro y seguiría subiendo (hasta {num(e['delante'][-1], 1)}). "
        "El paso hacia atrás es la clave.",
        "Lo que no puede: saber cuándo exactamente giró. Reparte el giro de forma suave a lo largo del hueco; si en la "
        "realidad fue de golpe, lo suaviza (por eso en el pico se queda corto). Y si el shock empieza y acaba dentro del "
        "hueco (el confinamiento de 2020), los datos de ambos lados no lo delatan: ahí solo ayudan las explicativas.",
        "En un hueco corto como este la spline cúbica da casi lo mismo (suavizar con una pendiente que cambia poco a "
        "poco se parece mucho a una spline). La diferencia sale en huecos largos con datos reales: la spline pasa "
        "exactamente por cada dato, ruido incluido, y prolonga el tirón del borde (2,87 en la crisis de 2008); Kalman "
        "separa el ruido de la tendencia y añade la estacionalidad (0,44).",
    ], tam=8.3)


def resumen(inf, d):
    inf.titulo("1. Resumen: la tabla de decisión")
    inf.parrafo("El mejor método depende sobre todo de una cosa: si la serie tiene estacionalidad. Con estacionalidad "
                "(mensual o trimestral sin desestacionalizar), Kalman gana con claridad. Sin ella (anual, o "
                "desestacionalizada), una interpolación sencilla acierta casi lo mismo que Kalman. Y en todos los "
                "tipos de datos, la herramienta calcula igual que MATLAB y R, e imputa igual o mejor que HyperImpute.",
                9.8, negrita=True)
    inf.parrafo("Cada celda dice el método con menos error para ese tipo de datos y de hueco, su error medio entre "
                "paréntesis (0 = perfecto; 0,20 = se equivoca un 20 % de lo que varía la serie) y la seguridad:", 8.3)
    inf.vinetas([
        "seguridad alta (verde): gana a todos los demás en al menos el 80 % de las series, y la diferencia no es casualidad;",
        "seguridad media (amarillo): gana a todos de forma clara en el promedio, pero no en el 80 % de las series;",
        "empate (gris): hay métodos que aciertan lo mismo; se nombran tras el signo ≈ y cualquiera de ellos sirve.",
    ], tam=8)
    filas, colores = [], []
    for conj in CONJUNTOS:
        fs = [fila_decision(d, conj, g) for g in GRUPOS]
        filas.append([f"{CORTO[conj]}\n({int(fs[0].series)} series)"] + [celda(f) for f in fs])
        colores.append(["white"] + [COLOR_SEG.get(f.seguridad, "white") if f is not None else "white" for f in fs])
    inf.tabla(["Tipo de datos", "Puntos sueltos", "Bloques seguidos", "Episodios (crisis, pandemia…)", "Final de la serie"],
              filas, anchos=[0.14, 0.215, 0.215, 0.215, 0.215], colores=colores, tam=6.4, negrita_col0=True,
              alineacion=["left", "center", "center", "center", "center"])
    inf.titulo("En una frase por tipo de datos", 3)
    me = {g: fila_decision(d, "mensual_ue", g) for g in GRUPOS}
    tr = {g: fila_decision(d, "trimestral_ue", g) for g in GRUPOS}
    inf.vinetas([
        f"Mensual y trimestral con estacionalidad → Kalman con explicativas (o Kalman, si no hay explicativas). Es el mejor "
        f"en los 8 casos; en trimestral, su error en bloques es {num(tr['bloques'].error)} frente a "
        f"{num(tr['bloques'].error_segundo)} del segundo, con seguridad alta.",
        "Trimestral desestacionalizada → sigue ganando Kalman con explicativas (seguridad alta en bloques): las "
        "explicativas del mismo trimestre (empleo, consumo…) ayudan aunque no haya estacionalidad.",
        "Mensual desestacionalizada → empate entre la interpolación lineal, las medias móviles y Kalman. Sin estacionalidad, "
        "Kalman pierde su ventaja: aquí lo sencillo basta.",
        "Anual (20 a 60 datos) → PCHIP, makima o interpolación lineal, empatados; Kalman queda a unas centésimas. Las series "
        "anuales son suaves y una curva entre los vecinos ya acierta.",
        "Anual corta (menos de 20 datos) → interpolación lineal. Con tan pocos datos, los métodos que estiman algo "
        "(Kalman, regresión) no tienen con qué.",
        "Diaria → Kalman con explicativas (seguridad alta en puntos sueltos: 0,35 frente a 0,49 de la regresión). Los "
        "contaminantes y la temperatura de la misma estación se explican unos a otros.",
        "Final de la serie → casi siempre empate: ningún método prevé bien lo que viene. Kalman sin explicativas es el "
        "más seguro en mensual y trimestral; en anual, cualquiera de las interpolaciones (que repiten el último dato).",
    ], tam=8)


def guia(inf, d):
    inf.titulo("2. Guía rápida: cómo elegir el método para una serie nueva")
    inf.parrafo("Para una serie que no está en el estudio, basta con mirar tres cosas: su frecuencia, si tiene "
                "estacionalidad y si hay otras series relacionadas (explicativas). Las respuestas salen de los 7 "
                "conjuntos, y valen para cualquier tipo de datos con esas características: no dependen de que la serie "
                "sea de economía, salud o medio ambiente.")
    inf.tabla(["Pregunta", "Si la respuesta es sí", "Si la respuesta es no"], [
        ["1. ¿Se repite un patrón cada año (o cada semana)?\nEj.: ventas que suben en diciembre todos los años",
         "Kalman, con el periodo de la serie (12 en mensual, 4 en trimestral, 7 en diaria). Si no se puede usar Kalman: "
         "media estacional", "Pasa a la pregunta 2"],
        ["2. ¿Hay series relacionadas medidas en las mismas fechas?\nEj.: el empleo para imputar el PIB",
         "Kalman con explicativas, si la serie es larga (más de 60 datos). En las anuales no compensa: pregunta 3",
         "Pasa a la pregunta 3"],
        ["3. ¿La serie cambia poco de un dato al siguiente?\nEj.: población, esperanza de vida, paro",
         "Interpolación: PCHIP o makima (curvas que no se pasan de los datos) o la lineal; aciertan lo mismo",
         "Interpolación lineal o media móvil ponderada. Si es casi ruido (p. ej. crecimiento del PIB), media o mediana"],
        ["4. ¿El hueco está al final de la serie?",
         "Kalman sin explicativas o último valor. Ningún método es fiable: mirar los intervalos", "—"],
    ], anchos=[0.34, 0.36, 0.3], tam=6.8, negrita_col0=True, alineacion=["left", "left", "left"])
    inf.titulo("Qué evitar", 3)
    inf.vinetas([
        "La spline cúbica en huecos largos o en un cambio de tendencia: prolonga la curvatura del borde y se dispara (fue el "
        "peor método en la crisis de 2008 en las series mensuales).",
        "La media y la mediana en series con tendencia: rellenan con el nivel medio de toda la serie y no con el de esa "
        "época. En los datos mensuales se equivocan entre 2 y 5 veces más que Kalman.",
        "Kalman o regresión en series de menos de 20 datos: estiman con muy poco y pierden frente a una simple línea.",
    ], tam=8.3)
    inf.titulo("Cuánto importa elegir bien", 3)
    filas = []
    for conj in CONJUNTOS:
        for g in ["puntos sueltos", "bloques"]:
            f = fila_decision(d, conj, g)
            media = error_de(d, conj, g, "media")
            filas.append([CORTO[conj], GRUPO_CORTO[g], f"{nombre(f.recomendado)} ({num(f.error)})", num(media),
                          f"{media / f.error:.1f} veces".replace(".", ",")])
    inf.tabla(["Tipo de datos", "Hueco", "Mejor método (error)", "Error de la media", "La media se equivoca"], filas,
              anchos=[0.18, 0.15, 0.33, 0.16, 0.18], tam=6.6)
    inf.nota("La media de la serie es el método más simple: se usa como referencia para ver cuánto se gana eligiendo bien.")


def herramienta_bien(inf, d):
    inf.titulo("3. Por qué la herramienta lo hace bien")
    inf.parrafo("«Hacerlo bien» tiene dos partes: calcular cada método como dice su definición, y que el método "
                "elegido acierte. Las dos están comprobadas, con datos de todas las frecuencias.", 9.2)
    c = d["comprobacion"]
    total_m = sum(v["casos"] for v in c.values())
    k = {n: c[n]["kalman"] for n in c}
    max_m = max(float(c[n]["matlab"]["max_dif"].max()) for n in c)
    inf.numerada([
        f"Calcula igual que MATLAB. Los 15 métodos deterministas se han programado de nuevo en MATLAB y se han comparado "
        f"en {total_m} casos de huecos (mensuales, trimestrales y anuales). La mayor diferencia es "
        f"0,00005 en 13 de ellos: el redondeo a 4 decimales con que la herramienta devuelve los resultados (si el "
        f"valor exacto es 76,11864, la herramienta da 76,1186). En la regresión y el EM llega a {num(max_m, 4)}, en "
        f"series de valores muy grandes (PIB per cápita): una parte entre cien millones.",
        "Calcula igual que R. Los 6 métodos que R tiene ya hechos (interpolación, spline, último y siguiente valor, media "
        "y mediana) dan lo mismo, con la misma diferencia de redondeo. El EM y la imputación múltiple se comprobaron "
        "contra el paquete norm de R en los tests.",
        f"Su Kalman acierta lo mismo que el de R. Kalman no puede dar exactamente lo mismo en dos programas (cada uno "
        f"estima los parámetros por tanteo y se para en un punto algo distinto), así que se compara cuánto acierta. "
        f"Error medio con R frente a la herramienta: mensual {num(k['escenarios']['error_r'])} / "
        f"{num(k['escenarios']['error_herr'])}; trimestral {num(k['escenarios_trimestral_ue']['error_r'])} / "
        f"{num(k['escenarios_trimestral_ue']['error_herr'])}; anual {num(k['escenarios_anual']['error_r'])} / "
        f"{num(k['escenarios_anual']['error_herr'])}. En mensual la herramienta acierta más en el "
        f"{k['escenarios']['gana_herr']:.0f} % de los casos; en trimestral y anual, cada uno gana en la mitad.",
        "Pasa más de 240 tests automáticos contra scipy, pandas, statsmodels y R, con huecos de 6 formas (sueltos, bloques, al "
        "principio, al final, junto a los bordes y varios a la vez). Se metieron 5 errores a propósito y los tests "
        "detectaron los 5.",
        "Acierta más que la alternativa externa más fuerte. Frente a HyperImpute (missforest, el mejor de sus modelos "
        "en la comparación anterior), el mejor método de la herramienta gana o empata en todos los tipos de datos "
        "(apartado «Frente a las alternativas externas»).",
    ], tam=8.5)
    inf.tabla(["Comprobación", "Mensual", "Trimestral", "Anual"], [
        ["Casos de huecos", *(str(c[n]["casos"]) for n in c)],
        ["MATLAB: métodos iguales (máx. diferencia)",
         *(f"{len(c[n]['matlab']['metodos']) - (1 if c[n]['matlab']['comparados'].get('media_estacional', 1) == 0 else 0)}"
           f" ({num(float(c[n]['matlab']['max_dif'].max()), 5)})" for n in c)],
        ["R: métodos iguales (máx. diferencia)", *(f"{len(c[n]['r']['metodos'])} ({num(float(c[n]['r']['max_dif'].max()), 5)})"
                                                  for n in c)],
        ["Kalman: error con R / herramienta", *(f"{num(k[n]['error_r'], 3)} / {num(k[n]['error_herr'], 3)}" for n in c)],
        ["Kalman: casos en que la herramienta acierta más", *(f"{k[n]['gana_herr']:.0f} %" for n in c)],
        ["Kalman: diferencia típica entre los dos", *(f"{k[n]['dif_mediana']:.1f} %".replace(".", ",") for n in c)],
    ], anchos=[0.4, 0.2, 0.2, 0.2], tam=7, negrita_col0=True)
    inf.nota("Diferencia de Kalman: la mayor diferencia entre R y la herramienta en cada caso, en % de lo que varía la "
             "serie (su desviación típica). En las anuales no hay media estacional (no hay estaciones). La mayor "
             "diferencia de MATLAB en la regresión anual (0,0004) es del PIB per cápita, que vale unos 42.000: una "
             "parte entre cien millones. Las series diarias no se comprobaron por fuera: usan el mismo código, con "
             "periodo 7.")


def metodo_y_seguridad(inf, d):
    inf.titulo("4. Cómo se ha hecho y cómo leer la seguridad")
    inf.parrafo("Para cada serie real se quitan datos que sí se conocen, se imputan con cada método y se compara lo "
                "imputado con lo real. Así se sabe cuánto se equivoca cada método, con datos de verdad.")
    inf.titulo("El error", 3)
    inf.parrafo("Se usa el RMSE estandarizado: el error típico de lo imputado, dividido entre lo que varía la serie (su "
                "desviación típica). Así se pueden juntar series de unidades muy distintas. Ejemplo: si el paro varía "
                "unos 4 puntos y un método se equivoca de media 0,8 puntos, su error es 0,8 / 4 = 0,20. Un error de 1 "
                "equivale a rellenar con la media de la serie.")
    inf.titulo("La seguridad", 3)
    inf.parrafo("Para decir «este método es mejor» no basta con que su error medio sea menor: podría ser suerte. Por "
                "eso, el mejor método se compara con cada uno de los demás serie a serie, en los mismos huecos:")
    inf.vinetas([
        "Se cuenta en qué porcentaje de series acierta más. Ejemplo: en los bloques trimestrales, Kalman con "
        "explicativas se equivoca menos que Kalman sin ellas en el 81 % de las 137 series.",
        "Se calcula un intervalo del 95 % de la diferencia media, remuestreando las series 2.000 veces (bootstrap). "
        "Si el intervalo no incluye el 0, la diferencia no es casualidad. Ejemplo: en esos mismos bloques, Kalman sin explicativas se "
        "equivoca 0,026 más, con intervalo de 0,018 a 0,033: no incluye el 0.",
        "Alta: gana en al menos el 80 % de las series y el intervalo no toca el 0, frente a todos los demás métodos. "
        "Media: el intervalo no toca el 0, pero gana en menos del 80 %. Empate: con algún método el intervalo toca el 0; "
        "esos métodos son igual de buenos.",
    ], tam=8.3)
    inf.titulo("El volumen de casos", 3)
    filas = [[TITULO[c], f"{TAREAS[c]:,}".replace(",", "."), f"{TAREAS_HI[c]:,}".replace(",", ".") if c in TAREAS_HI else "—"]
             for c in CONJUNTOS]
    filas.append(["Total", f"{sum(TAREAS.values()):,}".replace(",", "."), f"{sum(TAREAS_HI.values()):,}".replace(",", ".")])
    inf.tabla(["Conjunto", "Casos con los 19 métodos de la herramienta", "Casos con HyperImpute"], filas,
              anchos=[0.46, 0.3, 0.24], tam=7)
    inf.nota("Un caso es una serie con unos huecos concretos (serie × escenario × repetición). Los escenarios al azar se "
             "repiten 5 veces (10 en mensual y trimestral) con huecos distintos. Calculado en una noche, 8 procesos.")


def datos(inf, d):
    inf.titulo("5. Los datos: 7 conjuntos")
    inf.parrafo("Se buscaron datos de tipos muy distintos para que las conclusiones se puedan extrapolar: frecuencias de "
                "diaria a anual, series de 15 a más de 1.400 datos, con y sin estacionalidad, suaves y ruidosas, y de "
                "temas variados (economía, empleo, salud, educación, demografía, medio ambiente, tecnología).")
    car = d["caracteristicas"]
    filas = []
    fuentes = {"mensual_ue": "Eurostat: comercio, producción industrial, paro, precios, confianza; 27 países",
               "mensual_ue_sa": "Las mismas, desestacionalizadas por Eurostat",
               "trimestral_ue": "Eurostat: PIB, consumo, inversión, exportaciones, empleo, paro; 27 países",
               "trimestral_ue_sa": "Las mismas, desestacionalizadas por Eurostat",
               "anual": "Banco Mundial: 22 indicadores de 60 países, 1990-2023",
               "anual_corta": "Las mismas, solo los últimos 15 años",
               "diaria": "Calidad del aire de Pekín (PM2.5, ozono, temperatura…), 8 estaciones, 2013-2017"}
    for c in CONJUNTOS:
        s = car[car.conjunto == c]
        filas.append([TITULO[c], fuentes[c], str(len(s)), f"{int(s.datos.median())}",
                      f"{100 * (s.estacionalidad >= 0.3).mean():.0f} %", f"{100 * (s.suavidad >= 0.9).mean():.0f} %"])
    inf.tabla(["Conjunto", "Fuente y variables", "Series", "Datos (mediana)", "Con estacio-\nnalidad", "Suaves"], filas,
              anchos=[0.2, 0.37, 0.08, 0.11, 0.13, 0.11], tam=6.6, negrita_col0=True)
    inf.nota("Con estacionalidad: la parte estacional explica al menos un 30 % de lo que varía la serie sin su "
             "tendencia. Suave: cada dato se parece mucho al anterior (suavidad ≥ 0,9). Las explicativas de cada serie son "
             "las demás variables de su país (o estación); en el anual, las 4 más correlacionadas con ella.")
    inf.grafico(0.5, g_ejemplos)


def huecos(inf, d):
    inf.titulo("6. Los huecos: 4 grupos de escenarios")
    inf.parrafo("En cada conjunto se quitan datos de 9 a 10 formas, con los mismos nombres en todas las frecuencias, y se "
                "agrupan en 4 tipos para la decisión:")
    inf.tabla(["Grupo", "Escenarios", "Mensual", "Trimestral", "Anual", "Diaria"], [
        ["Puntos sueltos", "Un 10 % de datos: al azar (MCAR); más cuando otra variable está alta (MAR); más cuando la "
         "propia serie está baja (MNAR)", "10 %", "10 %", "10 %", "10 %"],
        ["Bloques", "Un tramo seguido, corto, medio o largo, en un sitio al azar", "3, 6 y 12 meses",
         "2, 4 y 8 trimestres", "2, 3 y 5 años (2, 3 y 4 en la corta)", "7, 30 y 90 días"],
        ["Episodios", "Una época difícil y concreta", "Crisis 2008-09; pandemia 2020",
         "Crisis 2008-09; pandemia 2020", "2008-09 (crisis); 2020", "Invierno de 2016 (contaminación alta)"],
        ["Final de la serie", "Los últimos datos (lo que en la práctica aún no se ha publicado)", "Últimos 6 meses",
         "Últimos 2 trimestres", "2022-2023", "Últimos 14 días"],
    ], anchos=[0.13, 0.33, 0.14, 0.14, 0.14, 0.12], tam=6.5, negrita_col0=True,
        alineacion=["left", "left", "center", "center", "center", "center"])
    inf.nota("Los huecos nunca tocan los primeros datos de la serie (un margen de un año, o de 30 días en la diaria), para "
             "que todos los métodos tengan algo antes. El final de la serie es la excepción a propósito.")


EXPLICACIONES = {
    "mensual_ue": "Kalman con explicativas gana en todo salvo en el final de la serie, donde Kalman sin explicativas "
                  "es algo mejor (las explicativas tampoco se conocen del todo hacia el final). La clave es la "
                  "estacionalidad: si falta diciembre, Kalman sabe que toca el pico de Navidad, mientras que una "
                  "interpolación promedia noviembre y enero y se queda corta.",
    "mensual_ue_sa": "Al quitar la estacionalidad, la ventaja de Kalman desaparece: en puntos sueltos, bloques y "
                     "final gana la interpolación lineal o la media móvil ponderada, empatadas entre sí o con "
                     "Kalman. Solo en los episodios "
                     "(crisis, pandemia) Kalman con explicativas sigue ganando: ahí ayudan las otras series.",
    "trimestral_ue": "El caso más claro del estudio: Kalman con explicativas gana con seguridad alta en bloques y "
                     "media en el resto. El PIB, el consumo, la inversión y el empleo de un trimestre se mueven "
                     "juntos, y Kalman aprovecha esa relación además de la estacionalidad.",
    "trimestral_ue_sa": "Aun desestacionalizadas, Kalman con explicativas sigue ganando (alta en bloques): la relación "
                        "entre las variables del trimestre sigue ahí. En el final de la serie, empate.",
    "anual": "Las interpolaciones (PCHIP, makima, lineal) empatan entre sí, y Kalman queda a unas centésimas. Las "
             "series anuales del Banco Mundial son muy suaves: lo que pasa entre dos años se parece mucho a una "
             "línea o una curva suave entre ellos. Las explicativas apenas ayudan, porque con unos 30 datos la "
             "relación entre países y años es poco estable.",
    "anual_corta": "Con 15 datos gana lo más simple: la interpolación lineal, o la spline en los episodios. Los "
                   "métodos que estiman parámetros (Kalman, regresión, EM) tienen muy poco con qué estimar.",
    "diaria": "Kalman con explicativas gana en puntos sueltos con seguridad alta y en bloques con seguridad media; en "
              "los episodios empata con el EM y la regresión, y en el final de la serie gana el EM, empatado con "
              "la regresión y Kalman con explicativas: con datos diarios muy "
              "ruidosos, lo que dicen las demás variables del mismo día pesa más que la historia de la serie.",
}


def por_conjunto(inf, d):
    inf.titulo("7. Resultados por tipo de datos", pagina_nueva=False)
    inf.parrafo("Para cada conjunto, los 7 mejores métodos en cada grupo de huecos. La barra es el error medio y la línea "
                "fina, el intervalo del 95 % de su diferencia con el mejor (★). Los marcados con ≈ empatan con el mejor. "
                "En azul, Kalman.", 8.3)
    for c in CONJUNTOS:
        inf.sitio(0.47)
        inf.titulo(TITULO[c], 2)
        inf.parrafo(EXPLICACIONES[c], 8.3)
        inf.grafico(0.33, g_ranking(d, c))


def por_tipo(inf, d):
    inf.titulo("8. Por características de la serie")
    inf.parrafo("Lo mismo, pero agrupando las series por cómo son y no por su conjunto. Es la tabla para extrapolar: "
                "para una serie nueva, se busca la fila con su largo, su estacionalidad y su suavidad. Solo las filas "
                "con al menos 20 series.", 8.5)
    t = d["por_tipo"]
    t = t[t.series >= 20]
    claves = t[["largo", "estacionalidad", "suavidad"]].drop_duplicates()
    orden_largo = {"corta (<20 datos)": 0, "media (20-60)": 1, "larga (>60)": 2}
    claves = claves.sort_values(["largo", "estacionalidad", "suavidad"], key=lambda s: s.map(orden_largo).fillna(0)
                                if s.name == "largo" else s)
    filas, colores = [], []
    for _, k in claves.iterrows():
        sub = t[(t.largo == k.largo) & (t.estacionalidad == k.estacionalidad) & (t.suavidad == k.suavidad)]
        fs = {g: sub[sub.grupo == g].iloc[0] if (sub.grupo == g).any() else None for g in GRUPOS}
        n = int(sub.series.max())
        filas.append([f"{k.largo}, {k.estacionalidad}, {k.suavidad} ({n})"] + [celda(fs[g], 1) for g in GRUPOS])
        colores.append(["white"] + [COLOR_SEG.get(fs[g].seguridad, "white") if fs[g] is not None else "white"
                                    for g in GRUPOS])
    inf.tabla(["Tipo de serie (n.º de series)", "Puntos sueltos", "Bloques", "Episodios", "Final"], filas,
              anchos=[0.18, 0.205, 0.205, 0.205, 0.205], colores=colores, tam=6, negrita_col0=True,
              alineacion=["left", "center", "center", "center", "center"])
    inf.parrafo("Lo que se ve:", 8.5, negrita=True)
    inf.vinetas([
        "Las series largas con estacionalidad (fuerte o media) son de Kalman con explicativas, casi siempre con seguridad "
        "media o alta.",
        "Las series largas sin estacionalidad pero suaves también son de Kalman con explicativas (son, sobre todo, las "
        "desestacionalizadas trimestrales), aunque con menos margen.",
        "Las series cortas o medias sin estacionalidad son de las interpolaciones (makima, PCHIP, lineal, polinómica), "
        "con empate entre ellas. Da igual cuál se elija.",
        "Las series irregulares (casi ruido, como el crecimiento del PIB anual) tienen errores altos con cualquier "
        "método (más de 1 en el final de la serie): ahí lo honesto es fiarse poco de cualquier imputación.",
    ], tam=8.2)


def desestacionalizar(inf, d):
    inf.titulo("9. ¿Cambia algo al desestacionalizar?")
    inf.parrafo("Sí, y es lo que más cambia la recomendación. Las mismas series, originales y desestacionalizadas por "
                "Eurostat:", 8.5)
    inf.grafico(0.27, g_desestacionalizar(d))
    k_o = np.mean([error_de(d, "mensual_ue", g, "kalman_explicativas") for g in GRUPOS])
    i_o = np.mean([error_de(d, "mensual_ue", g, "interpolacion") for g in GRUPOS])
    k_s = np.mean([error_de(d, "mensual_ue_sa", g, "kalman_explicativas") for g in GRUPOS])
    i_s = np.mean([error_de(d, "mensual_ue_sa", g, "interpolacion") for g in GRUPOS])
    inf.vinetas([
        f"En las mensuales originales, la interpolación lineal se equivoca {num(i_o)} y Kalman con explicativas "
        f"{num(k_o)} ({num(i_o / k_o, 1)} veces menos). Desestacionalizadas, {num(i_s)} y {num(k_s)}: casi lo mismo.",
        "Por qué: la interpolación no sabe nada de estaciones. Con la estacionalidad quitada, la serie es suave y "
        "una línea entre los vecinos acierta casi siempre.",
        "Consecuencia práctica: si se trabaja con datos desestacionalizados, una interpolación es suficiente. Si se "
        "trabaja con datos originales, conviene Kalman con el periodo correcto.",
    ], tam=8.3)


DESCRIPCION_HI = {
    "hi_sklearn_missforest": "Bosque aleatorio por columna (versión de scikit-learn)",
    "hi_missforest": "Bosque aleatorio por columna (versión propia)",
    "hi_hyperimpute": "Elige y combina automáticamente el mejor modelo por columna",
    "hi_sinkhorn": "Transporte óptimo: hace que lo imputado se parezca en distribución a lo conocido",
    "hi_ice": "Regresiones encadenadas (cada columna con las demás), por rondas",
    "hi_sklearn_ice": "Lo mismo, versión de scikit-learn",
    "hi_EM": "Esperanza-maximización con una normal multivariante",
    "hi_gain": "Red generativa adversaria (GAN) adaptada a imputar",
    "hi_softimpute": "Completa la tabla como una matriz de rango bajo",
    "hi_median": "Mediana de la columna", "hi_mean": "Media de la columna",
    "hi_miwae": "Autocodificador variacional (red neuronal)",
    "hi_mice": "Imputación múltiple por ecuaciones encadenadas",
    "hi_miracle": "Red neuronal con estructura causal",
}


def alternativas_mensual(inf):
    """Resultados de la primera prueba (mensual): los 14 modelos de HyperImpute y la criba de PyPOTS."""
    resultados = os.path.join(CARPETA, "resultados")
    g = pd.read_csv(os.path.join(resultados, "hyperimpute_resumen_global.csv"))
    seg = pd.read_csv(os.path.join(resultados, "hyperimpute_detalle.csv"), usecols=["metodo", "segundos"]) \
        .groupby("metodo").segundos.mean()
    err = g.groupby("metodo").rmse_est.mean()
    gana_esc = g.loc[g.groupby("escenario").rmse_est.idxmin()].metodo.value_counts()
    inf.titulo("Primera prueba (mensual): los 14 modelos de HyperImpute", 2)
    inf.parrafo("En el estudio mensual (18 series de Eurostat, 14 escenarios, 5 repeticiones en los escenarios al azar) "
                "se probaron los 14 modelos que trae HyperImpute, con los mismos huecos que la herramienta. Error medio en "
                "los 14 escenarios, con los métodos de la herramienta como referencia:", 8.5)
    referencia = ["kalman_explicativas", "kalman", "media_movil_pond", "interpolacion"]
    orden = sorted([m for m in err.index if m.startswith("hi_")] + referencia, key=lambda m: err[m])
    filas, colores = [], []
    for m in orden:
        es_hi = m.startswith("hi_")
        filas.append([nombre(m), DESCRIPCION_HI.get(m, "Método de la herramienta"), num(err[m]),
                      num(seg.get(m, np.nan), 2) if es_hi or m.startswith("kalman") else "< 0,01",
                      str(int(gana_esc.get(m, 0)))])
        colores.append(["white"] * 5 if es_hi else ["#e3edfb"] * 5)
    inf.tabla(["Método", "Qué hace", "Error medio", "Segundos por caso", "Escenarios que gana"], filas,
              anchos=[0.25, 0.43, 0.1, 0.11, 0.11], colores=colores, tam=6.5,
              alineacion=["left", "left", "center", "center", "center"])
    inf.nota("En azul, métodos de la herramienta. «Escenarios que gana»: en cuántos de los 14 escenarios es el de menos "
             "error entre todos (herramienta y HyperImpute). El detalle escenario a escenario está en la parte II.")
    mejor_hi = min((m for m in err.index if m.startswith("hi_")), key=lambda m: err[m])
    inf.vinetas([
        f"El mejor de HyperImpute es {nombre(mejor_hi)} ({num(err[mejor_hi])}): queda al nivel de los métodos sencillos "
        f"de la herramienta (media móvil ponderada {num(err['media_movil_pond'])}, interpolación "
        f"{num(err['interpolacion'])}) y muy lejos de Kalman ({num(err['kalman_explicativas'])}, menos de la mitad de "
        "error).",
        "Sus modelos «de moda» (redes neuronales como GAIN, MIWAE o MIRACLE) quedan por detrás de los clásicos: con "
        "series de 240 datos no tienen bastante para aprender, y MIRACLE se dispara.",
        "Media, mediana y EM de HyperImpute dan exactamente lo mismo que los de la herramienta: otra comprobación de que "
        "la herramienta calcula bien.",
        "Por eso, en el banco ampliado solo se usó missforest (la versión de scikit-learn): es el mejor y uno de los "
        "más rápidos.",
    ], tam=8.2)

    pp = pd.read_csv(os.path.join(resultados, "pypots_criba_resumen_global.csv"))
    t = pp.pivot_table(index="metodo", columns="escenario", values="rmse_est")
    t["media"] = t.mean(axis=1)
    t = t.sort_values("media")
    redes = [m for m in t.index if m.startswith("pp_")]
    inf.titulo("Primera prueba (mensual): la criba de PyPOTS", 2)
    inf.parrafo(f"PyPOTS sí está hecha para series temporales (redes que miran la serie entera). Se cribaron {len(redes)} "
                "modelos en 6 series, con meses sueltos al azar y bloques de 6 meses. Los 5 mejores frente a la "
                "herramienta:", 8.5)
    mostrar = [m for m in t.index if not m.startswith("pp_")][:3] + redes[:5]
    mostrar = sorted(mostrar, key=lambda m: t.media[m])
    inf.tabla(["Método", "Meses sueltos al azar", "Bloque de 6 meses", "Media"],
              [[nombre(m), num(t.loc[m, "puntos_al_azar"]), num(t.loc[m, "bloque_6"]), num(t.media[m])] for m in mostrar],
              anchos=[0.4, 0.2, 0.2, 0.2], colores=[["#e3edfb"] * 4 if not m.startswith("pp_") else ["white"] * 4
                                                    for m in mostrar], tam=6.8)
    inf.nota(f"Ninguna de las {len(redes)} redes mejora a Kalman; la mejor, FreTS, empata con la media estacional en meses "
             "sueltos y pierde en bloques. Por eso PyPOTS no se repitió en el banco ampliado. Detalle en la parte II.")


def hyperimpute(inf, d):
    inf.titulo("10. Frente a las alternativas externas (HyperImpute y PyPOTS)")
    inf.parrafo("La herramienta se ha comparado con alternativas externas dos veces: en la primera prueba, con series "
                "mensuales, se probaron todos los modelos de HyperImpute (14) y una criba de PyPOTS (46 redes); en el "
                "banco ampliado, con 7 tipos de datos, el mejor de todos ellos (missforest de HyperImpute).")
    alternativas_mensual(inf)
    inf.titulo("Banco ampliado: missforest en los 7 tipos de datos", 2)
    inf.parrafo("Con los mismos huecos, en una muestra de cada conjunto (300 series anuales y todas las mensuales, "
                "trimestrales y diarias):", 8.5)
    dibujar, filas = g_hyperimpute(d)
    inf.grafico(0.36, dibujar)
    gana = sum(1 for _, a, b in filas if a < b)
    inf.vinetas([
        f"El mejor método de la herramienta tiene menos error que HyperImpute en {gana} de las {len(filas)} "
        "combinaciones de tipo de datos y hueco.",
        "La única en que HyperImpute queda primero son los bloques diarios, y por poco: es un empate (el intervalo de "
        "la diferencia incluye el 0).",
        "Donde más pierde HyperImpute es en las mensuales y trimestrales, que tienen estacionalidad: missforest "
        "predice cada dato a partir de las demás variables del mismo momento, sin mirar la historia de la serie. En "
        "las anuales la distancia es pequeña.",
        "Además es mucho más lento: unos 3 segundos por caso en las series anuales, frente a centésimas de segundo de "
        "las interpolaciones.",
    ], tam=8.3)


def comprobacion_externa(inf, d):
    inf.titulo("11. Comprobación externa con MATLAB y R")
    inf.parrafo("Los mismos huecos del banco de pruebas, exportados para MATLAB R2022b y R 4.4.1 (paquete imputeTS), que "
                "los imputan por su cuenta. Mensual: 972 casos (6 países × 3 series × 14 escenarios); trimestral y "
                "anual: una muestra fija de 20 series, 2 repeticiones de los escenarios al azar.")
    c = d["comprobacion"]
    metodos = list(c["escenarios"]["matlab"]["max_dif"].index)
    filas = []
    for m in metodos:
        fila = [nombre(m)]
        for n in c:
            v = c[n]["matlab"]["max_dif"].get(m, np.nan)
            casos = c[n]["matlab"]["comparados"].get(m, 0)
            fila.append("no aplica" if casos == 0 else f"{num(float(v), 5)} ({casos})")
        for n in c:
            v = c[n]["r"]["max_dif"].get(m, np.nan)
            casos = c[n]["r"]["comparados"].get(m, 0)
            fila.append("—" if np.isnan(v) and casos == 0 else f"{num(float(v), 5)} ({casos})")
        filas.append(fila)
    inf.tabla(["Método", "MATLAB\nmensual", "MATLAB\ntrimestral", "MATLAB\nanual", "R\nmensual", "R\ntrimestral",
               "R\nanual"], filas, anchos=[0.22] + [0.13] * 6, tam=6.4)
    inf.nota("Mayor diferencia entre MATLAB (o R) y la herramienta en todos los casos (entre paréntesis, cuántos casos se "
             "compararon). 0,00005 es el redondeo a 4 decimales; 0,00000, que dan exactamente lo mismo (pasa en los "
             "métodos que copian un dato, cuando los datos tienen pocos decimales). «—»: R no tiene ese método ya hecho "
             "(solo se comparan los 6 que tiene). El EM solo se compara cuando las explicativas están completas "
             "(entonces es una regresión), y la media estacional no aplica en las anuales.")
    inf.titulo("Kalman: la herramienta frente a R", 3)
    inf.parrafo("Cada punto es un caso: su error con R y con la herramienta. Si caen sobre la diagonal, aciertan lo "
                "mismo; por debajo, acierta más la herramienta. En trimestral y anual caen sobre la diagonal; en "
                "mensual hay más dispersión, y más puntos por debajo que por encima.", 8.3)
    inf.grafico(0.24, g_kalman_r(d))
    k = {n: c[n]["kalman"] for n in c}
    inf.parrafo(f"Las diferencias punto a punto son mayores en las trimestrales (típica {num(k['escenarios_trimestral_ue']['dif_mediana'], 1)} % "
                f"de lo que varía la serie; el 95 % por debajo del {num(k['escenarios_trimestral_ue']['dif_95'], 0)} %) que en "
                f"las anuales (típica {num(k['escenarios_anual']['dif_mediana'], 1)} %). Con estacionalidad el modelo tiene "
                "más parámetros, hay varias combinaciones casi igual de buenas, y cada programa se puede quedar con "
                "una distinta; R avisa de problemas de convergencia en algunas series. En las mensuales (periodo 12, 240 "
                f"datos) la diferencia típica sube al {num(k['escenarios']['dif_mediana'], 0)} %: con 12 estaciones el "
                "ajuste es más difícil y, lo más probable, el optimizador de R se para antes de tiempo más a menudo; ahí la herramienta acierta más (error "
                f"{num(k['escenarios']['error_herr'])} frente a {num(k['escenarios']['error_r'])}).", 8.3)


def limitaciones(inf):
    inf.titulo("12. Limitaciones")
    inf.vinetas([
        "Parámetros por defecto: cada método con sus valores por defecto (k = 3 en las medias móviles; el periodo, el de "
        "la frecuencia). Ajustándolos, alguno podría mejorar un poco.",
        "Explicativas fijas: en cada serie, todas las demás variables de su país (o las 4 más correlacionadas, en el "
        "anual). Con explicativas mejor elegidas, la regresión y el EM podrían mejorar.",
        "El criterio es el acierto punto a punto. No se mide si el método conserva la variabilidad de la serie, que es "
        "lo que busca la imputación múltiple.",
        "HyperImpute solo con missforest (su mejor modelo antes) y en una muestra; PyPOTS se descartó en la comparación "
        "anterior (ninguna red mejoró a Kalman) y no se ha repetido.",
        "La comprobación externa usa una muestra de 20 series en trimestral y anual (unos 300 casos cada una); las "
        "series diarias no se comprobaron por fuera.",
        "Las series diarias son pocas (24, de una sola ciudad): las conclusiones diarias son las menos generales.",
        "La seguridad «alta» o «media» se refiere a estas series. Para un tipo de datos muy distinto (p. ej. series con "
        "muchos ceros o recuentos pequeños), conviene repetir la prueba.",
    ], tam=8.5)


def anexo(inf):
    inf.titulo("13. Anexo: archivos y cómo repetirlo", pagina_nueva=False)
    inf.tabla(["Archivo", "Qué es", "Cómo se lanza"], [
        ["benchmark/conjuntos.py", "Los 7 conjuntos: descarga y lectura", "C:\\vb\\Scripts\\python.exe benchmark/conjuntos.py"],
        ["benchmark/comparar.py", "Los escenarios y el cálculo de cada caso", "--conjunto <nombre> --repeticiones N"],
        ["benchmark/lanzar_noche.sh", "Todas las ejecuciones, una detrás de otra (unas 17 h)", "bash benchmark/lanzar_noche.sh"],
        ["benchmark/analisis_ampliado.py", "Características, ranking con seguridad y decisión",
         "C:\\vb\\Scripts\\python.exe benchmark/analisis_ampliado.py"],
        ["benchmark/resultados/ampliado/decision.csv", "La tabla de decisión (parte I)", "(lo genera el análisis)"],
        ["benchmark/resultados/ampliado/por_tipo.csv", "La tabla por características (parte I)", "(ídem)"],
        ["benchmark/resultados/ampliado/ranking.csv", "Todos los métodos, con intervalo y seguridad", "(ídem)"],
        ["benchmark/exportar_escenarios.py", "Casos para MATLAB y R", "--conjunto anual --repeticiones 2"],
        ["benchmark/comprobacion/comprobar_escenarios.m / .R", "Comprobación externa", "con carpeta = escenarios_<conjunto>"],
        ["benchmark/informe_final.py", "Este informe", "C:\\vb\\Scripts\\python.exe benchmark/informe_final.py"],
        ["tests/test_contra_referencias.py, test_contra_r.py, test_imputacion_kalman.py",
         "Tests contra scipy, pandas, statsmodels y R", ".venv\\Scripts\\python.exe -m pytest"],
        ["benchmark/exportar_comprobacion.py; comprobacion/comprobar.m, comprobar_aleatorios.R, comprobar_kalman.R",
         "Comprobación a mano (3 casos de España)", "Run en MATLAB / Source en R"],
        ["benchmark/informe_completo.py", "La parte II por separado (informe anterior)",
         "C:\\vb\\Scripts\\python.exe benchmark/informe_completo.py"],
    ], anchos=[0.36, 0.34, 0.3], tam=6.4, alineacion=["left", "left", "left"])
    inf.parrafo("Fuentes: Eurostat (API de difusión; tablas sts, une, prc_hicp, ei_bsco y namq), Banco Mundial (API de "
                "WDI) y el conjunto Beijing Multi-Site Air Quality (UCI, vía TSDB).", 8)


ESC_CORTO = {"puntos_al_azar": "MCAR", "puntos_mar": "MAR", "puntos_mnar_bajos": "MNAR\nbajos",
             "crisis_2008": "Crisis\n2008", "pandemia_2020": "Pande-\nmia 2020", "invierno_2016": "Invierno\n2016",
             "final": "Final"}


def tablas_escenarios(inf):
    """Para cada conjunto, el error medio de cada método en cada escenario (con HyperImpute donde se probó)."""
    import comparar
    inf.titulo("Errores por escenario en cada conjunto")
    inf.parrafo("El error medio (RMSE estandarizado) de cada método en cada escenario, en todas las series y repeticiones "
                "del conjunto. En verde, el mejor de cada columna; en amarillo, los que se quedan a menos de un 5 % de "
                "él. Los métodos van de menos a más error medio. HyperImpute (missforest) se probó en una muestra de "
                "series: su fila se calcula solo en ellas, así que la comparación justa con él está en el apartado "
                "«Frente a las alternativas externas».", 8.3)
    resultados = os.path.join(CARPETA, "resultados")
    for conj in CONJUNTOS:
        g = pd.read_csv(os.path.join(resultados, f"{conj}_resumen_global.csv"))
        ruta_hi = os.path.join(resultados, f"{conj}_hi_resumen_global.csv")
        if os.path.exists(ruta_hi):
            hi = pd.read_csv(ruta_hi)
            g = pd.concat([g, hi[hi.metodo.str.startswith("hi_")]])
        tabla = g.pivot_table(index="metodo", columns="escenario", values="rmse_est")
        escenarios = [e for e in comparar.escenarios_de(conj) if e in tabla.columns]
        tabla = tabla[escenarios]
        tabla = tabla.loc[tabla.mean(axis=1).sort_values().index]
        corto, medio, largo = conjuntos.CONFIG[conj]["bloques"]
        unidad = {"anual": "a", "anual_corta": "a", "diaria": "d"}.get(conj, "m" if "mensual" in conj else "t")
        nombres = {**ESC_CORTO, "bloque_corto": f"Bloque\n{corto} {unidad}", "bloque_medio": f"Bloque\n{medio} {unidad}",
                   "bloque_largo": f"Bloque\n{largo} {unidad}"}
        mejor = tabla.min()
        filas, colores = [], []
        for m, fila in tabla.iterrows():
            filas.append([nombre(m)] + [num(v) for v in fila])
            colores.append(["white"] + [GRIS_F if np.isnan(v) else VERDE if v == mejor[e] else
                                        (AMARILLO if v <= 1.05 * mejor[e] else "white") for e, v in fila.items()])
        inf.sitio(0.2)
        inf.titulo(TITULO[conj], 2)
        ancho_m = 0.22
        inf.tabla(["Método"] + [nombres.get(e, e) for e in escenarios], filas,
                  anchos=[ancho_m] + [(1 - ancho_m) / len(escenarios)] * len(escenarios), colores=colores, tam=5.8,
                  alineacion=["left"] + ["center"] * len(escenarios))
    inf.nota("Unidades de los bloques: m = meses, t = trimestres, a = años, d = días. «—»: el método no imputa en ese "
             "escenario (p. ej. la media estacional en las series anuales).")


def main():
    d = cargar()
    dm = ic.cargar_todo()                                   # los datos del estudio mensual (parte II)
    with PdfPages(SALIDA) as pdf:
        inf = InformeNumerado(pdf)
        portada(inf)
        introduccion(inf, d, dm)
        inf.parte("Parte I\nQué método usar con cada tipo de datos",
                  "7 conjuntos de datos reales (mensuales, trimestrales, anuales y diarios, con y sin desestacionalizar), "
                  "19 métodos de la herramienta y HyperImpute, más de 120.000 casos. Para cada tipo de datos y de hueco, "
                  "el método recomendado y con qué seguridad; y por qué la herramienta lo calcula bien.")
        resumen(inf, d)
        guia(inf, d)
        herramienta_bien(inf, d)
        metodo_y_seguridad(inf, d)
        datos(inf, d)
        huecos(inf, d)
        por_conjunto(inf, d)
        por_tipo(inf, d)
        por_variable(inf, d)
        desestacionalizar(inf, d)
        hyperimpute(inf, d)
        comprobacion_externa(inf, d)
        inf.parte("Parte II\nEstudio detallado con series mensuales",
                  "El primer estudio, completo: 18 series mensuales de Eurostat (6 países × comercio minorista, "
                  "producción industrial y paro), 14 escenarios (9 propios y 5 de PyGrinder), las comprobaciones a mano "
                  "en MATLAB y R, la comparación con HyperImpute y la criba de PyPOTS. Aquí se explica cada método y "
                  "cada escenario en detalle, con gráficos de los huecos y de lo que imputa cada método.")
        ic.resumen(inf, dm)
        ic.proceso(inf)
        ic.medida(inf)
        ic.datos(inf, dm)
        ic.escenarios(inf, dm)
        ic.metodos(inf)
        kalman_cambio_tendencia(inf)
        ic.comprobacion1(inf)
        ic.comprobacion2(inf, dm)
        ic.comprobacion3(inf, dm)
        ic.precision(inf, dm)
        ic.por_escenario(inf, dm)
        ic.por_serie(inf, dm)
        ic.intervalos(inf, dm)
        ic.pypots(inf, dm)
        ic.recomendaciones(inf)
        inf.parte("Parte III\nTablas, limitaciones y anexo",
                  "El error de cada método en cada escenario de cada conjunto, lo que el estudio no cubre y cómo "
                  "repetirlo todo.")
        tablas_escenarios(inf)
        limitaciones(inf)
        anexo(inf)
        inf.cerrar()
        pdf.infodict()["Title"] = "Qué método de imputación usar con cada tipo de datos: informe final"
    print(f"Guardado en {SALIDA} ({inf.pagina} páginas)")


if __name__ == "__main__":
    main()
