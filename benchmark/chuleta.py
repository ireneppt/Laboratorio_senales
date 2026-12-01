"""Chuleta para presentar resultados_imputacion.pdf: por bloque de diapositivas, qué decir, los números clave y las
preguntas probables. Uso: C:\\vb\\Scripts\\python.exe benchmark/chuleta.py  ->  benchmark/chuleta.pdf
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
from informe_completo import AZUL, GRIS_F, Informe  # noqa: E402

SALIDA = os.path.join(CARPETA, "chuleta.pdf")
T = 6.9   # tamaño de letra de las tablas


class Chuleta(Informe):
    def _cerrar(self):
        self.fig.text(0.07, 0.025, "Chuleta · resultados de la imputación", fontsize=6.5, color="#999999")
        self.fig.text(0.93, 0.025, str(self.pagina), fontsize=7, color="#999999", ha="right")
        self.pdf.savefig(self.fig)
        if os.environ.get("INFORME_PNG"):
            self.fig.savefig(os.path.join(os.environ["INFORME_PNG"], f"c{self.pagina:02d}.png"), dpi=70)
        import matplotlib.pyplot as plt
        plt.close(self.fig)
        self.fig = None

    def bloque(self, titulo, filas):
        """Un bloque de diapositivas: tabla de dos columnas (qué / qué decir y números)."""
        self.sitio(0.06)
        self.titulo(titulo, 3)
        self.tabla(["Tema", "Qué decir y números clave"], filas, anchos=[0.2, 0.8], tam=T, negrita_col0=True, alineacion=["left", "left"],
                   colores=[[GRIS_F, "white"]] * len(filas))


def main():
    with PdfPages(SALIDA) as pdf:
        c = Chuleta(pdf)
        c.titulo("Chuleta: imputación, qué decir en cada diapositiva", 1)
        c.parrafo("La idea en una frase: la herramienta calcula igual que MATLAB, R y las librerías de referencia, y su "
                  "Kalman es el método que más acierta cuando la serie tiene estacionalidad o series relacionadas; sin "
                  "ellas, una interpolación sencilla acierta lo mismo.", 8.3, negrita=True)
        c.parrafo("El error (RMSE estandarizado): cuánto se equivoca en proporción a lo que varía la serie. 0 = perfecto; "
                  "0,20 = se equivoca un 20 % de lo que varía normalmente; 1 = como rellenar con la media. Ejemplo: el "
                  "paro varía 4 puntos y el método falla 0,8 puntos → 0,8 / 4 = 0,20.", 7.6)

        c.bloque("Diap. 2-4 · Paso 1: tests contra referencias", [
            ["Qué", "Cada método frente a una librería que hace la misma cuenta (scipy, pandas, statsmodels, paquete norm "
                    "de R). Más de 240 tests automáticos."],
            ["Datos", "3 series inventadas de 60 datos × 6 huecos: 1 suelto (dato 20), bloque de 10, 5 primeros, 8 "
                      "últimos, junto a los bordes, 4 huecos a la vez. Inventadas porque aquí solo importa la cuenta."],
            ["Resultado", "Iguales hasta el 9.º decimal (0,000000001). Aleatorios: misma distribución (±25 % de "
                          "dispersión). Se metieron 5 errores a propósito (p. ej. 1 % en un borde de makima, 2 % en el "
                          "EM): los tests cazaron los 5."],
        ])
        c.bloque("Diap. 5-10 · Paso 2: comprobación a mano con MATLAB y R", [
            ["Datos", "Comercio minorista de España, mensual 2005-2024 (240 meses), 4 explicativas (producción, paro, "
                      "precios, confianza). 3 casos: 12 meses sueltos, 6 meses seguidos (2016-09 a 2017-02), crisis "
                      "2008 (2008-09 a 2009-08)."],
            ["MATLAB", "15 métodos programados desde cero. Mayor diferencia 0,00005 = redondeo: la herramienta guarda 4 "
                       "decimales (76,11864 → 76,1186)."],
            ["R, aleatorios", "200 imputaciones de cada mes en cada programa. z = (media R − media herr.) / "
                              "√(desvR²/200 + desvH²/200). Ej.: 101,30 vs 101,05, desv. 2,0 y 2,1 → z = 0,25/0,205 = "
                              "1,22. Por azar |z| < 2; un error daría 4-5. Salió |z| ≤ 1,85 y dispersión 0,93-1,02 "
                              "(cerca de 1). R contra sí mismo con otra semilla da z parecidas."],
            ["R, Kalman", "No puede ser idéntico (cada programa estima por tanteo). Correlación ≥ 0,987 y mismo error."],
        ])
        c.bloque("Diap. 11-13 · Paso 3: por escenarios (972 casos)", [
            ["Qué", "Lo mismo que el paso 2 con todos los huecos del paso 4: 18 series × 14 escenarios × repeticiones."],
            ["Resultado", "15 métodos = MATLAB y 6 = R (máx. 0,00005). Kalman: 0,26 herramienta vs 0,29 R; la "
                          "herramienta acierta más en el 66 % de los casos."],
            ["Si preguntan", "EM 702 casos: solo cuando las explicativas están completas. Siguiente valor 954: si el "
                             "hueco está al final no hay valor siguiente (ninguno imputa, coinciden). «—»: R no tiene "
                             "ese método hecho."],
        ])
        c.bloque("Diap. 14-31 · Paso 4: precisión con datos mensuales", [
            ["Datos", "18 series de Eurostat 2005-2024: España, Alemania, Francia, Italia, Portugal, Países Bajos × "
                      "comercio, producción industrial y paro. Sin desestacionalizar a propósito."],
            ["Escenarios", "14: 9 propios (sueltos MCAR/MAR/MNAR; bloques 3, 6, 12; crisis 2008; confinamiento 2020; "
                           "últimos 6 meses) + 5 de PyGrinder (librería de huecos de PyPOTS). Al azar: 5 repeticiones."],
            ["Resultado", "Kalman con explicativas 0,32 · Kalman 0,35 · mejor sencillo (media móvil ponderada) 0,75 · "
                          "mejor HyperImpute 0,78. Kalman gana los 14 escenarios (12 con explicativas, 2 sin)."],
            ["Destacar", "Spline cúbica en la crisis 2,87 (se dispara). Confinamiento: todos > 0,8 (Kalman 0,83). "
                         "MNAR valor: lo peor (faltan los picos). Paro (suave): Kalman 0,19 vs interpolación 0,25; "
                         "comercio (estacional): 0,29 vs 0,62 de la media estacional."],
        ])
        c.bloque("Diap. 32-35 · Paso 5: HyperImpute y PyPOTS", [
            ["HyperImpute", "Librería de Cambridge con 14 modelos (media, EM, MICE, missforest, redes GAIN/MIWAE/"
                            "MIRACLE…). Trata los datos como tabla sin orden: no usa vecinos ni estacionalidad. Mejor: "
                            "missforest 0,78 (= métodos sencillos). Redes peor; MIRACLE 4,16. Su EM, media y mediana "
                            "dan igual que los de la herramienta (otra comprobación)."],
            ["PyPOTS", "Redes para series temporales. Criba: 46 modelos, 6 series (comercio), 2 escenarios. Mejor "
                       "FreTS 0,53 vs Kalman 0,36. Con 240 datos por serie las redes no tienen bastante para aprender."],
        ])
        c.bloque("Diap. 36-57 · Paso 6: más datos (banco ampliado)", [
            ["Datos", "7 conjuntos: mensual UE (78 series) y desestac. (79); trimestral UE (137) y desestac. (131); "
                      "anual Banco Mundial 60 países × 22 indicadores (1.136); anual corta 15 años (1.270); diaria "
                      "Pekín (24). 106.941 casos + 17.475 con HyperImpute, en una noche."],
            ["Huecos", "4 grupos adaptados a la frecuencia: 10 % sueltos; 3 bloques (p. ej. 2, 4, 8 trimestres); "
                       "episodios (crisis, pandemia, invierno 2016); final."],
            ["Resultado", "Con estacionalidad (mensual, trimestral) gana Kalman. Trimestral bloques: 0,14 vs 0,16, "
                          "seguridad alta. Anual: PCHIP/makima/lineal ≈ Kalman (0,30-0,33). Anual corta: lineal 0,50 "
                          "vs Kalman 0,53. Diaria: Kalman+expl. 0,35 vs 0,49."],
            ["Desestac.", "Mensual: interpolación 0,57 → 0,29 al desestacionalizar; Kalman 0,28 → 0,29. Sin "
                          "estaciones, la interpolación alcanza a Kalman."],
            ["HyperImpute", "La herramienta gana en 15 de 16 combinaciones; empata en bloques diarios (0,40 vs 0,41)."],
            ["Por variable", "Kalman gana en tendencias lentas (población urbana, mayores de 65, mortalidad infantil: "
                             "0,02). En ruido (crecimiento del PIB 1,39, inflación 0,68) nadie acierta. Decide cómo es "
                             "la serie, no el tema."],
            ["Seguridad", "Alta: gana en ≥ 80 % de las series y no es casualidad. Media: no es casualidad, gana en "
                          "menos. Empate: podría ser casualidad. Ej.: trimestral bloques, Kalman+expl. mejor que Kalman "
                          "en 111/137 series (81 %); diferencia 0,026, intervalo 95 % de 0,018 a 0,033 (no toca 0)."],
        ])
        c.bloque("No está en las diapositivas, por si preguntan · Paso 8: MATLAB y R fuera de lo mensual", [
            ["Qué", "20 series trimestrales (300 casos) y 20 anuales (296). MATLAB y R: máx. 0,00005 (redondeo); en "
                    "regresión anual 0,00036 sobre un PIB per cápita de 42.000 (1 parte entre 100 millones)."],
            ["Kalman", "Error R / herramienta: trimestral 0,213 / 0,216; anual 0,237 / 0,239. Cada uno gana en la "
                       "mitad de los casos."],
        ])
        c.bloque("Diap. 70-72 · Kalman", [
            ["Por qué gana", "Usa a la vez vecinos, el mismo mes de otros años y las otras series; separa nivel, "
                             "pendiente y estacionalidad; recorre la serie adelante y atrás (une los dos lados del "
                             "hueco); separa ruido de señal (no pasa por cada dato como la spline); aprende de cada "
                             "serie cuánto fiarse."],
            ["Ejemplo", "Comercio España, diciembre 2015 = 114,3 (nov. 92,4; ene. 99,3). Interpolación lineal 95,9 "
                        "(falla 18,4). Kalman 114,8 (falla 0,5): sabe que en diciembre toca el pico."],
            ["Cuándo no", "Sin estacionalidad: empata (anual 0,33 vs 0,32). < 20 datos: pierde (0,53 vs 0,50; "
                          "episodios 0,79 vs 0,67). Ruido: nadie acierta. Shock dentro del hueco (COVID): mejor, pero "
                          "0,83. Final de la serie: empate (no hay datos después para corregir)."],
            ["Cambio de tendencia", "Hacia delante seguiría la pendiente; hacia atrás ve que al otro lado baja y dibuja "
                                    "la curva. Ejemplo: cima real 120 → Kalman 117, lineal 114,7, solo hacia delante "
                                    "125,8."],
        ])
        c.bloque("Preguntas probables", [
            ["¿Por qué no IA?", "46 redes probadas, ninguna mejora a Kalman; necesitan muchos más datos y tardan más."],
            ["¿Con o sin explicativas?", "Con, si hay series relacionadas (trimestral 0,13 vs 0,18). Al final de la "
                                         "serie, sin (las explicativas también faltan ahí)."],
            ["¿Es lento?", "1 s por caso frente a < 0,01 de la interpolación: irrelevante para una serie."],
            ["¿Limitaciones?", "Parámetros por defecto; diaria solo 24 series de una ciudad; HyperImpute ampliado solo "
                               "missforest; PyPOTS solo criba; datos muy distintos (recuentos con ceros) sin probar."],
        ])
        c.cerrar()
    print(f"Guardado en {SALIDA} ({c.pagina} páginas)")


if __name__ == "__main__":
    main()
