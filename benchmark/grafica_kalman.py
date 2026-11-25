"""Gráfica: Kalman frente al mejor método de la herramienta, por tipo de hueco (resultados de comparar.py).

Uso (desde la raíz del proyecto):  python benchmark/grafica_kalman.py
Lee benchmark/resultados/resumen_global.csv y escribe benchmark/resultados/kalman_vs_herramienta.png. Necesita
matplotlib.
"""
import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

RESULTADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados")
GRUPOS = {"Meses sueltos": ["puntos_al_azar", "puntos_mar", "puntos_mnar_bajos"],
          "Bloques\n(3, 6 y 12 meses)": ["bloque_3", "bloque_6", "bloque_12"],
          "Crisis 2008\n(12 meses)": ["crisis_2008"], "Confinamiento 2020\n(6 meses)": ["confinamiento_2020"],
          "Últimos 6 meses\n(nowcasting)": ["ultimos_6_meses"]}
CORTO = {"Media móvil ponderada centrada": "Media móvil ponderada", "Media móvil centrada": "Media móvil"}


def main():
    with open(os.path.join(RESULTADOS, "resumen_global.csv"), encoding="utf-8") as f:
        g = list(csv.DictReader(f))

    def media(metodo, escenarios):
        v = [float(r["rmse_est"]) for r in g if r["metodo"] == metodo and r["escenario"] in escenarios and r["rmse_est"]]
        return float(np.mean(v)) if len(v) == len(escenarios) else None

    nombres = {r["metodo"]: r["nombre"] for r in g}
    herramienta = {r["metodo"] for r in g if r["origen"] == "herramienta"}
    filas = []
    for grupo, escenarios in GRUPOS.items():
        valores = {m: media(m, escenarios) for m in herramienta}
        valores = {m: v for m, v in valores.items() if v is not None}
        minimo = min(valores.values())
        empatados = [m for m, v in valores.items() if v - minimo < 1e-6]   # al final de la serie, varios repiten el último dato
        etiqueta = CORTO.get(nombres[empatados[0]], nombres[empatados[0]]) if len(empatados) == 1 else \
            f"Interpolaciones (empate de {len(empatados)})"
        filas.append((grupo, media("kalman_explicativas", escenarios), media("kalman", escenarios), minimo, etiqueta))

    fig, ax = plt.subplots(figsize=(10, 5.8), dpi=150)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.84, bottom=0.17)
    x = np.arange(len(filas))
    w = 0.26
    barras = [ax.bar(x - w, [f[1] for f in filas], w, color="#2a6fdb", label="Kalman con explicativas"),
              ax.bar(x, [f[2] for f in filas], w, color="#8fb4ee", label="Kalman sin explicativas"),
              ax.bar(x + w, [f[3] for f in filas], w, color="#a3a3a3",
                     label="Mejor método de la herramienta en ese tipo de hueco")]
    for grupo_barras in barras:
        for b in grupo_barras:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.015, f"{b.get_height():.2f}".replace(".", ","),
                    ha="center", va="bottom", fontsize=8.5)
    for i, f in enumerate(filas):                           # el nombre del mejor método, dentro de su barra
        ax.text(x[i] + w, 0.03, f[4], rotation=90, ha="center", va="bottom", fontsize=7, color="white")
    ax.axhline(1, color="#bbbbbb", ls="--", lw=1)
    ax.text(2.0, 0.985, "1 = error tan grande como la variación de la serie", ha="center", va="top", fontsize=8,
            color="#777777")
    ax.set_xticks(x)
    ax.set_xticklabels([f[0] for f in filas], fontsize=9)
    ax.set_ylabel("Error medio (RMSE estandarizado; 0 = perfecto)", fontsize=9)
    ax.set_ylim(0, 1.2)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0, 1.04))
    fig.text(0.08, 0.955, "Kalman se equivoca entre 2 y 3 veces menos que el mejor método de la herramienta",
             fontsize=13, fontweight="bold", va="top")
    fig.text(0.08, 0.905, "18 series reales de Eurostat (6 países × comercio, producción industrial y paro), mensual "
             "2005-2024, 20 repeticiones por tipo de hueco", fontsize=8.5, color="#555555", va="top")
    fig.text(0.08, 0.02, "Fuente: banco de pruebas, benchmark/resultados/resumen_global.csv. Kalman: modelo estructural "
             "(tendencia local + estacionalidad) de statsmodels.", fontsize=7.5, color="#777777")
    salida = os.path.join(RESULTADOS, "kalman_vs_herramienta.png")
    fig.savefig(salida)
    print(f"Guardado en {salida}")


if __name__ == "__main__":
    main()
