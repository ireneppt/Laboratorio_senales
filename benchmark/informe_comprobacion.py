"""Junta en un PDF la comprobación a mano de los métodos de imputación: MATLAB (15 métodos) y R (los 2 aleatorios).

Uso (desde la raíz del proyecto), en este orden:
    python benchmark/exportar_comprobacion.py           # los datos con huecos y lo que imputa el programa
    (MATLAB) comprobar.m, para cada caso                 # escribe <caso>_comparacion.csv
    (R) comprobar_aleatorios.R, para cada caso           # escribe <caso>_aleatorios_comparacion.csv
    python benchmark/informe_comprobacion.py            # este script: benchmark/comprobacion/informe_comprobacion.pdf

Solo lee los CSV que dejan esos pasos; no vuelve a imputar nada. Necesita numpy y matplotlib.
"""
import csv
import datetime
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comprobacion")
SALIDA = os.path.join(CARPETA, "informe_comprobacion.pdf")

CASOS = {
    "meses_sueltos": "12 meses sueltos, repartidos entre 2006 y 2023",
    "bloque_6": "un bloque de 6 meses seguidos (2016-09 a 2017-02)",
    "crisis_2008": "un bloque de 12 meses seguidos en plena crisis (2008-09 a 2009-08)",
}
NOMBRES = {
    "interpolacion": "Interpolación lineal", "pchip": "Interpolación PCHIP", "makima": "Interpolación makima",
    "polinomica": "Spline cúbica natural", "ultimo_valor": "Último valor conocido", "siguiente_valor": "Siguiente valor conocido",
    "media": "Media", "mediana": "Mediana", "regresion": "Regresión", "em": "EM",
    "media_movil": "Media móvil centrada", "media_movil_atras": "Media móvil (solo anteriores)",
    "media_movil_pond": "Media móvil ponderada centrada", "media_movil_pond_atras": "Media móvil ponderada (solo anteriores)",
    "media_estacional": "Media estacional",
    "regresion_estocastica": "Regresión estocástica", "imputacion_multiple": "Imputación múltiple (MCMC)",
}
TOLERANCIA = 1e-3        # el programa redondea a 4 decimales: diferencias de hasta 5e-5 son solo redondeo

A4 = (8.27, 11.69)
GRIS, NEGRO, NARANJA = "#9a9a9a", "#222222", "#d9600f"
VERDE, ROJO = "#d9f0d9", "#f6d5d5"
plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.titleweight": "bold", "figure.dpi": 100})


# ---------------------------------------------------------------- lectura

def leer(nombre):
    ruta = os.path.join(CARPETA, nombre)
    if not os.path.exists(ruta):
        raise SystemExit(f"Falta {ruta}: genera antes los resultados de MATLAB y R (ver el principio de este script)")
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fecha(texto):
    return datetime.datetime.strptime(texto, "%Y-%m")


def cargar(caso):
    entrada = leer(f"{caso}_entrada.csv")
    serie = {
        "fechas": [fecha(f["fecha"]) for f in entrada],
        "original": np.array([float(f["original"]) for f in entrada]),
        "hueco": np.array([f["con_huecos"] == "" for f in entrada]),
    }
    matlab = {}
    for fila in leer(f"{caso}_comparacion.csv"):
        matlab.setdefault(fila["metodo"], []).append(fila)
    r = {}
    for fila in leer(f"{caso}_aleatorios_comparacion.csv"):
        r.setdefault(fila["metodo"], []).append(fila)
    return serie, matlab, r


def columna(filas, clave):
    return np.array([float(f[clave]) for f in filas])


def resumen_matlab(filas):
    original, mia, programa = columna(filas, "original"), columna(filas, "mia"), columna(filas, "programa")
    return {"max_dif": float(np.max(np.abs(mia - programa))),
            "rmse_mia": float(np.sqrt(np.mean((mia - original) ** 2))),
            "rmse_prog": float(np.sqrt(np.mean((programa - original) ** 2)))}


def resumen_r(filas):
    z, razon = np.abs(columna(filas, "z")), columna(filas, "razon_sd")
    return {"z_max": float(z.max()), "razon_media": float(razon.mean()), "razon_min": float(razon.min()), "razon_max": float(razon.max())}


# ---------------------------------------------------------------- piezas de página

def pagina():
    figura = plt.figure(figsize=A4)
    return figura


def titulo(figura, texto, sub=None, y=0.955):
    figura.text(0.07, y, texto, fontsize=15, fontweight="bold", va="top")
    if sub:
        figura.text(0.07, y - 0.03, sub, fontsize=9, color="#555555", va="top")


def parrafo(figura, texto, y, tamano=9):
    figura.text(0.07, y, texto, fontsize=tamano, va="top", wrap=True, linespacing=1.45)


def tabla(figura, caja, cabecera, filas, colores=None, anchos=None, tamano=7.5):
    eje = figura.add_axes(caja)
    eje.axis("off")
    t = eje.table(cellText=filas, colLabels=cabecera, cellColours=colores, colWidths=anchos, loc="upper center",
                  cellLoc="center")
    t.auto_set_font_size(False)
    t.set_fontsize(tamano)
    t.scale(1, 1.35)
    for (fila, _), celda in t.get_celdas().items() if hasattr(t, "get_celdas") else t.get_celld().items():
        celda.set_edgecolor("#cccccc")
        if fila == 0:
            celda.set_facecolor("#eeeeee")
            celda.set_text_props(fontweight="bold")
    return t


def zona_de(serie):
    indices = np.flatnonzero(serie["hueco"])
    return np.arange(max(0, indices[0] - 24), min(len(serie["original"]), indices[-1] + 25))


def dibujar_serie(eje, serie, zona):
    fechas = [serie["fechas"][i] for i in zona]
    eje.plot(fechas, serie["original"][zona], color=GRIS, lw=0.8, label="original")
    conocidos = [i for i in zona if not serie["hueco"][i]]
    eje.plot([serie["fechas"][i] for i in conocidos], serie["original"][conocidos], "o", color=NEGRO, ms=1.8,
             label="conocido")
    eje.xaxis.set_major_locator(mdates.YearLocator(base=2 if len(zona) < 120 else 4))
    eje.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    eje.grid(alpha=0.3)


# ---------------------------------------------------------------- páginas

def portada(pdf, datos):
    figura = pagina()
    titulo(figura, "Comprobación de los métodos de imputación",
           f"Laboratorio de señales · {datetime.date.today().strftime('%d/%m/%Y')}")
    parrafo(figura, (
        "Se ha comprobado, con herramientas independientes del programa, que cada método de imputación calcula lo que dice.\n"
        "Datos: comercio minorista de España (Eurostat, volumen de ventas, mensual, 2005-2024), con cuatro explicativas:\n"
        "producción industrial, paro, precios (IPCA) y confianza del consumidor. Se han quitado datos en tres casos:\n"
        + "".join(f"   ·  {caso.replace('_', ' ')}: {texto}\n" for caso, texto in CASOS.items()) +
        "\n"
        "MATLAB (15 métodos): se imputa con funciones de MATLAB, sin mirar el programa, y se compara punto a punto.\n"
        "R (los 2 métodos aleatorios): no se pueden comparar punto a punto, porque cada lenguaje saca números al azar\n"
        "distintos. Se comparan sus distribuciones: 200 imputaciones de cada hueco en R (lm + ruido normal; paquete norm)\n"
        "frente a 200 del programa."), 0.88)

    # tabla MATLAB
    figura.text(0.07, 0.625, "MATLAB: diferencia máxima entre tu imputación y la del programa", fontsize=10, fontweight="bold")
    metodos = list(datos["bloque_6"][1])
    filas, colores = [], []
    for m in metodos:
        valores = [datos[c][1][m]["max_dif"] for c in CASOS]
        filas.append([NOMBRES.get(m, m)] + [f"{v:.6f}" for v in valores])
        colores.append(["white"] + [VERDE if v < TOLERANCIA else ROJO for v in valores])
    tabla(figura, [0.07, 0.25, 0.86, 0.365], ["Método", *[c.replace("_", " ") for c in CASOS]], filas, colores,
          [0.4, 0.2, 0.2, 0.2])

    # tabla R
    figura.text(0.07, 0.215, "R: misma distribución que el programa", fontsize=10, fontweight="bold")
    filas, colores = [], []
    for m in ["regresion_estocastica", "imputacion_multiple"]:
        celdas, tonos = [NOMBRES[m]], ["white"]
        for c in CASOS:
            s = datos[c][2][m]
            celdas.append(f"|z| máx {s['z_max']:.2f} · sd {s['razon_media']:.2f}")
            tonos.append(VERDE if s["z_max"] < 3.5 and 0.8 < s["razon_media"] < 1.25 else ROJO)
        filas.append(celdas)
        colores.append(tonos)
    tabla(figura, [0.07, 0.13, 0.86, 0.08], ["Método", *[c.replace("_", " ") for c in CASOS]], filas, colores,
          [0.31, 0.23, 0.23, 0.23])

    todo_bien = all(datos[c][1][m]["max_dif"] < TOLERANCIA for c in CASOS for m in metodos)
    parrafo(figura, (
        ("Conclusión: los 17 métodos coinciden con MATLAB y R en los tres casos. " if todo_bien else
         "Atención: hay diferencias por encima de la tolerancia (en rojo). ") +
        f"En MATLAB, diferencias por\ndebajo de {TOLERANCIA:g} (verde) son solo redondeo: el programa guarda 4 decimales. "
        "En R, |z| es cuántos errores típicos\nseparan la media de R y la del programa (por debajo de 3-4 es azar) y sd es "
        "la razón de dispersiones\nprograma / R (tiene que estar cerca de 1)."), 0.105, 8.5)
    pdf.savefig(figura)
    plt.close(figura)


def paginas_matlab(pdf, caso, serie, resumen, filas_por_metodo):
    figura = pagina()
    titulo(figura, f"MATLAB · {caso.replace('_', ' ')}", CASOS[caso])
    filas, colores = [], []
    for m, s in resumen.items():
        filas.append([NOMBRES.get(m, m), f"{s['max_dif']:.6f}", f"{s['rmse_mia']:.4f}", f"{s['rmse_prog']:.4f}"])
        colores.append(["white", VERDE if s["max_dif"] < TOLERANCIA else ROJO, "white", "white"])
    tabla(figura, [0.07, 0.42, 0.86, 0.46], ["Método", "máx |mía − programa|", "RMSE mía", "RMSE programa"], filas,
          colores, [0.4, 0.2, 0.2, 0.2], tamano=8)
    parrafo(figura, (
        "RMSE: el error de la imputación frente al dato real que se quitó, en puntos del índice. Si los dos RMSE son iguales,\n"
        "MATLAB y el programa imputan lo mismo. En las páginas siguientes, cada método con su gráfico: a la izquierda\n"
        "la imputación de MATLAB y a la derecha la del programa (círculos naranjas), sobre la serie original (gris)."), 0.37)
    pdf.savefig(figura)
    plt.close(figura)

    zona = zona_de(serie)
    huecos = [serie["fechas"][i] for i in np.flatnonzero(serie["hueco"])]
    metodos = list(filas_por_metodo)
    for inicio in range(0, len(metodos), 5):
        figura, ejes = plt.subplots(5, 2, figsize=A4, squeeze=False)
        figura.subplots_adjust(left=0.07, right=0.97, top=0.95, bottom=0.04, hspace=0.45, wspace=0.12)
        figura.suptitle(f"MATLAB · {caso.replace('_', ' ')} · gráficos", x=0.07, ha="left", fontsize=11, fontweight="bold")
        for fila in range(5):
            if inicio + fila >= len(metodos):
                ejes[fila, 0].axis("off")
                ejes[fila, 1].axis("off")
                continue
            m = metodos[inicio + fila]
            datos = filas_por_metodo[m]
            for lado, (clave, quien) in enumerate([("mia", "Mía (MATLAB)"), ("programa", "Programa")]):
                eje = ejes[fila, lado]
                dibujar_serie(eje, serie, zona)
                eje.plot(huecos, columna(datos, clave), "o", mfc="white", mec=NARANJA, mew=1.5, ms=5, zorder=3, label="imputado")
                eje.set_title(f"{quien} — {NOMBRES.get(m, m)}", loc="left")
            bajo = min(ejes[fila, 0].get_ylim()[0], ejes[fila, 1].get_ylim()[0])
            alto = max(ejes[fila, 0].get_ylim()[1], ejes[fila, 1].get_ylim()[1])
            ejes[fila, 0].set_ylim(bajo, alto)
            ejes[fila, 1].set_ylim(bajo, alto)
        ejes[0, 0].legend(loc="upper left", fontsize=6.5, frameon=False, ncol=3)
        pdf.savefig(figura)
        plt.close(figura)


def paginas_r(pdf, caso, serie, filas_por_metodo):
    figura = pagina()
    titulo(figura, f"R · {caso.replace('_', ' ')}", CASOS[caso] + " · regresión estocástica e imputación múltiple")
    filas, colores = [], []
    for m, datos in filas_por_metodo.items():
        for d in datos:
            z = float(d["z"])
            filas.append([NOMBRES[m], d["fecha"], f"{float(d['original']):.1f}", f"{float(d['media_mia']):.2f}",
                          f"{float(d['media_programa']):.2f}", f"{float(d['sd_mia']):.2f}", f"{float(d['sd_programa']):.2f}",
                          f"{z:+.2f}"])
            colores.append(["white"] * 7 + [VERDE if abs(z) < 3.5 else ROJO])
    alto = min(0.8, 0.028 * (len(filas) + 1))
    tabla(figura, [0.04, 0.88 - alto, 0.92, alto],
          ["Método", "Mes", "Original", "Media R", "Media programa", "sd R", "sd programa", "z"], filas, colores,
          [0.27, 0.09, 0.09, 0.1, 0.13, 0.09, 0.12, 0.08], tamano=7)
    parrafo(figura, (
        "Media y sd: de las 200 imputaciones de cada mes. z = (media R − media programa) / error típico de esa diferencia:\n"
        "si los dos lados sacan de la misma distribución, |z| sale casi siempre por debajo de 2 y nunca de 3-4."),
        0.86 - alto, 8.5)
    pdf.savefig(figura)
    plt.close(figura)

    zona = zona_de(serie)
    huecos = [serie["fechas"][i] for i in np.flatnonzero(serie["hueco"])]
    figura, ejes = plt.subplots(2, 2, figsize=(A4[0], A4[1] * 0.55), squeeze=False)
    figura.subplots_adjust(left=0.07, right=0.97, top=0.9, bottom=0.08, hspace=0.4, wspace=0.12)
    figura.suptitle(f"R · {caso.replace('_', ' ')} · gráficos (media de las 200 imputaciones ± 1,96 sd)", x=0.07,
                    ha="left", fontsize=11, fontweight="bold")
    for fila, (m, datos) in enumerate(filas_por_metodo.items()):
        for lado, (media, sd, quien) in enumerate([("media_mia", "sd_mia", "Mía (R)"), ("media_programa", "sd_programa", "Programa")]):
            eje = ejes[fila, lado]
            dibujar_serie(eje, serie, zona)
            eje.errorbar(huecos, columna(datos, media), yerr=1.96 * columna(datos, sd), fmt="o", mfc="white", mec=NARANJA, zorder=3,
                         ecolor=NARANJA, elinewidth=0.8, capsize=2, ms=4.5, label="media imputaciones ± 95 %")
            eje.set_title(f"{quien} — {NOMBRES[m]}", loc="left")
        bajo = min(ejes[fila, 0].get_ylim()[0], ejes[fila, 1].get_ylim()[0])
        alto_ = max(ejes[fila, 0].get_ylim()[1], ejes[fila, 1].get_ylim()[1])
        ejes[fila, 0].set_ylim(bajo, alto_)
        ejes[fila, 1].set_ylim(bajo, alto_)
    ejes[0, 0].legend(loc="upper left", fontsize=6.5, frameon=False)
    pdf.savefig(figura)
    plt.close(figura)


def main():
    datos = {}
    for caso in CASOS:
        serie, matlab, r = cargar(caso)
        datos[caso] = (serie, {m: resumen_matlab(f) for m, f in matlab.items()}, {m: resumen_r(f) for m, f in r.items()},
                       matlab, r)
    with PdfPages(SALIDA) as pdf:
        portada(pdf, datos)
        for caso, (serie, resumen, _, matlab, r) in datos.items():
            paginas_matlab(pdf, caso, serie, resumen, matlab)
            paginas_r(pdf, caso, serie, r)
        info = pdf.infodict()
        info["Title"] = "Comprobación de los métodos de imputación"
    print(f"Guardado en {SALIDA}")


if __name__ == "__main__":
    main()
