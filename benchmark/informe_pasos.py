"""Informe paso a paso: todo el banco de pruebas contado como un camino, con todo el detalle de informe_completo.pdf e
informe_final.pdf, pero ordenado por pasos. Cada paso empieza con la pregunta que responde, qué se hizo, con qué datos y
un ejemplo con números; luego vienen los resultados completos (tablas y gráficos) y qué quiere decir.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas):
    C:\\vb\\Scripts\\python.exe benchmark/informe_pasos.py
Escribe benchmark/informe_pasos.pdf. Reutiliza los apartados y gráficos de informe_completo.py e informe_final.py.
"""
import datetime
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
import informe_completo as ic  # noqa: E402
import informe_final as fi  # noqa: E402
from informe_completo import GRIS_OSCURO, IZQ, VERDE, Informe, num  # noqa: E402

SALIDA = os.path.join(CARPETA, "informe_pasos.pdf")
AZUL_F = "#e3edfb"
RENOMBRAR = {"Resumen y veredicto": "Resumen de los resultados mensuales",
             "Qué método usar en cada caso": "Qué método usar con series mensuales",
             "Por tipo de serie": "Por serie: comercio, producción industrial y paro",
             "Resumen: la tabla de decisión": "La tabla de decisión"}


class Pasos(Informe):
    """Los apartados de los otros informes entran dentro de un paso: su título principal pasa a ser un subtítulo (sin
    su número antiguo) y no fuerza página nueva."""

    def __init__(self, pdf):
        self.dentro = False
        super().__init__(pdf)

    def titulo(self, t, nivel=1, pagina_nueva=True):
        if nivel == 1 and self.dentro:
            t = re.sub(r"^\d+\.\s*", "", t)
            t = RENOMBRAR.get(t, t)
            nivel, pagina_nueva = 2, False
        super().titulo(t, nivel, pagina_nueva)

    def paso(self, numero, titulo, pregunta, respuesta):
        """Empieza un paso: título, la pregunta que responde y la respuesta corta, en un recuadro."""
        self.dentro = False
        self.titulo(f"Paso {numero}. {titulo}")
        self.dentro = True
        self.tabla(["La pregunta", "La respuesta corta"], [[pregunta, respuesta]], anchos=[0.5, 0.5],
                   colores=[[AZUL_F, VERDE]], tam=8.2, alineacion=["left", "left"])

    def bloque(self, t):
        """Separador grande dentro de un paso (antes de los resultados completos)."""
        self.sitio(0.12)
        self.y -= 0.01
        self.fig.text(IZQ, self.y, t, fontsize=12.5, fontweight="bold", va="top", color="#2a6fdb")
        self.y -= 0.035

    def apartado(self, t):
        self.titulo(t, 3)


# =============================================================== portada y antes de empezar

def portada(inf):
    inf.y = 0.8
    inf.fig.text(IZQ, inf.y, "El banco de pruebas,\npaso a paso", fontsize=26, fontweight="bold", va="top")
    inf.fig.text(IZQ, inf.y - 0.11, "Cómo se comprobó que la herramienta de imputación calcula bien y qué método\n"
                 "conviene para cada tipo de datos, contado en el orden en que se hizo y con todo el detalle", fontsize=11,
                 color=GRIS_OSCURO, va="top")
    inf.fig.text(IZQ, inf.y - 0.17, f"Laboratorio de señales · {datetime.date.today().strftime('%d/%m/%Y')}", fontsize=9,
                 color=GRIS_OSCURO, va="top")
    inf.y = 0.56
    inf.titulo("El camino en una tabla", 2)
    inf.tabla(["Paso", "Qué se quería saber", "Respuesta"], [
        ["1. Tests contra referencias", "¿Cada método hace bien la cuenta?", "Sí: da lo mismo que scipy, pandas, "
         "statsmodels y R."],
        ["2. Comprobación a mano", "¿Lo confirma alguien que no escribió el código?", "Sí: MATLAB y R, en 3 casos "
         "de España."],
        ["3. Comprobación por escenarios", "¿Y en todos los tipos de hueco?", "Sí: 972 casos, iguales que MATLAB y R."],
        ["4. Precisión con datos mensuales", "¿Qué método acierta más?", "Kalman, con menos de la mitad de error."],
        ["5. Frente a otras librerías", "¿Hay algo fuera mejor que la herramienta?", "No: ni HyperImpute (14 modelos) "
         "ni PyPOTS (46 redes)."],
        ["6. Banco de pruebas ampliado", "¿Depende el mejor método del tipo de datos?", "Sí: sobre todo de la "
         "estacionalidad."],
        ["7. Nivel de seguridad", "¿Es seguro o podría ser suerte?", "Tabla de decisión con seguridad alta, media o "
         "empate."],
        ["8. Comprobación fuera de lo mensual", "¿Calcula bien con datos trimestrales y anuales?", "Sí: iguales que "
         "MATLAB y R."],
    ], anchos=[0.27, 0.38, 0.35], tam=7.4, negrita_col0=True, alineacion=["left", "left", "left"])
    inf.parrafo("Los pasos 1 a 3 y el 8 responden a «¿calcula bien?»; los pasos 4 a 7, a «¿qué método uso?». Al final, la "
                "conclusión con las tablas resumen, las limitaciones y cómo repetirlo todo.", 8.5, color=GRIS_OSCURO)


def antes(inf):
    inf.titulo("Antes de empezar: dos preguntas y cómo se mide el error")
    inf.dentro = True
    inf.parrafo("La herramienta rellena los datos que faltan en una serie con 19 métodos (medias, interpolaciones, "
                "medias móviles, regresión, EM, imputación múltiple, Kalman…). Antes de fiarse de ella hay dos preguntas "
                "distintas, y se comprueban de forma distinta:")
    inf.numerada([
        "¿Calcula bien? Cada método tiene una definición (por ejemplo, la interpolación lineal traza una recta entre los "
        "vecinos). Hay que comprobar que la herramienta hace exactamente eso. Se comprueba comparando con otros programas "
        "que hacen la misma cuenta: si dan lo mismo, la cuenta está bien.",
        "¿Qué método acierta más? Un método puede estar bien calculado y aun así ser malo para unos datos (la media de "
        "la serie está bien calculada, pero rellena diciembre como si fuera un mes cualquiera). Se comprueba con datos "
        "reales: se quitan datos que sí se conocen, se imputan y se mira cuánto se equivoca cada método.",
    ])
    inf.grafico(0.17, ic.g_proceso)
    ic.medida(inf)
    inf.apartado("Qué quiere decir 0,20, 0,50 o 1")
    inf.vinetas([
        "0 es perfecto.",
        "0,20 quiere decir que se equivoca un 20 % de lo que varía la serie normalmente: bastante bien.",
        "1 es como rellenar con la media de la serie: mal.",
    ])


# =============================================================== pasos

def paso1(inf):
    inf.paso(1, "Tests contra referencias", "¿Cada método hace bien la cuenta, también en los casos raros (huecos al "
             "principio, al final, junto a los bordes)?",
             "Sí. Más de 240 tests automáticos pasan, y cazaron los 5 errores que se metieron a propósito.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Para cada método se buscó una librería conocida y fiable que haga la misma cuenta (scipy, pandas, "
                "statsmodels o el paquete norm de R), se les dieron los mismos datos y se exigió el mismo resultado, "
                "hasta el noveno decimal.")
    inf.apartado("Con qué datos")
    inf.parrafo("Series inventadas, de 60 datos, generadas con números al azar (aquí no importa si la serie es real: "
                "solo se comprueba la cuenta). A cada una se le hicieron 6 tipos de hueco, cada uno en 3 series "
                "distintas:")
    inf.numerada([
        "Un dato suelto (el 20).", "Un bloque de 10 datos seguidos.", "Al principio: los 5 primeros.",
        "Al final: los 8 últimos.", "Junto a los bordes: el 2.º y el 3.º y los penúltimos (ahí cuentan las pendientes "
        "de los extremos, un sitio donde es fácil equivocarse).", "Varios a la vez: 4 huecos de distinto largo.",
    ], tam=8.5)
    inf.apartado("Un ejemplo")
    inf.parrafo("Una serie tiene 104 en el dato 19 y 110 en el 21, y falta el 20. La interpolación lineal de la "
                "herramienta tiene que dar 107, y la de scipy también. Si la herramienta diera 107,0001, el test "
                "fallaría. Y para comprobar que los tests sirven, se metieron 5 errores a propósito en los métodos: un "
                "test que siempre pasa no detecta nada.", 8.5)
    inf.bloque("Resultados completos")
    ic.comprobacion1(inf)
    inf.apartado("Qué quiere decir")
    inf.parrafo("Las cuentas están bien hechas: cada método hace lo que dice su definición, igual que las librerías de "
                "referencia. Pero los tests los escribimos nosotros: falta que lo confirme alguien de fuera (paso 2).")


def paso2(inf, dm):
    inf.paso(2, "Comprobación a mano con MATLAB y R", "¿Lo confirma alguien que no escribió el código, con datos "
             "reales?", "Sí. MATLAB da lo mismo en los 15 métodos deterministas; R saca la misma distribución en los "
             "aleatorios y un Kalman equivalente.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Se cogió una serie real, se le quitaron datos de 3 formas y se imputaron en tres sitios: la herramienta, "
                "MATLAB y R. Los métodos se programaron en MATLAB desde cero, según su definición, sin mirar el código de "
                "la herramienta. Si dos personas distintas, con programas distintos, llegan al mismo número, la cuenta "
                "está bien.")
    inf.apartado("Con qué datos")
    inf.parrafo("El comercio minorista de España, de 2005 a 2024 (240 meses), de Eurostat. Como explicativas, la "
                "producción industrial, el paro, los precios y la confianza del consumidor de España. Los 3 casos:")
    inf.vinetas(["12 meses sueltos, repartidos entre 2006 y 2023;", "un bloque de 6 meses seguidos (2016-09 a 2017-02);",
                 "la crisis de 2008: 12 meses seguidos, de 2008-09 a 2009-08."])
    inf.apartado("Cómo se comparan los métodos aleatorios: la z")
    inf.parrafo("La regresión estocástica y la imputación múltiple son aleatorias: cada vez dan un valor algo distinto. "
                "No se puede pedir el mismo número, sino la misma distribución. Para cada mes quitado se imputó 200 veces "
                "con la herramienta y 200 con R, y se compararon las medias con la z:")
    inf.parrafo("z = (media de R − media de la herramienta) / √(desv_R² / 200 + desv_herr² / 200)", 8.8, negrita=True,
                sangria=0.03)
    inf.parrafo("Ejemplo: R da de media 101,30 (desviación 2,0) y la herramienta 101,05 (desviación 2,1). La diferencia "
                "es 0,25; lo que puede variar por azar es √(2,0²/200 + 2,1²/200) = 0,205. z = 0,25 / 0,205 = 1,22. Si "
                "los dos hacen lo mismo, z sale casi siempre entre −2 y 2; un error de verdad daría 4, 5 o más. La "
                "«dispersión» es la desviación de la herramienta entre la de R: debe salir cerca de 1.", 8.5)
    inf.apartado("Y Kalman")
    inf.parrafo("Kalman no puede dar exactamente lo mismo en dos programas: los dos estiman los parámetros del modelo por "
                "tanteo y se paran en un punto algo distinto. Lo que se pide es que imputen casi lo mismo y acierten lo "
                "mismo.", 8.5)
    inf.bloque("Resultados completos")
    ic.comprobacion2(inf, dm)
    inf.apartado("Qué quiere decir")
    inf.parrafo("Alguien de fuera, con otros programas, llega a los mismos números. Pero son solo 3 casos de una serie: "
                "falta ver todos los tipos de hueco (paso 3).")


def paso3(inf, dm):
    inf.paso(3, "Comprobación por escenarios con MATLAB y R", "¿Coincide también en todos los tipos de hueco, con "
             "muchas series, y en los detalles que los 3 casos no tocaban?",
             "Sí. En 972 casos, 15 métodos iguales que MATLAB y 6 iguales que R; Kalman tan preciso como el de R.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Lo mismo que en el paso 2, pero en vez de 3 casos, con todos los huecos del estudio mensual (los del "
                "paso 4): 18 series × 14 escenarios, con sus repeticiones, 972 casos. Se exportaron los datos con los "
                "huecos, MATLAB y R imputaron cada caso por su cuenta y se compararon con la herramienta.")
    inf.apartado("Con qué datos")
    inf.parrafo("Las 18 series mensuales de Eurostat del paso 4: comercio minorista, producción industrial y paro de "
                "España, Alemania, Francia, Italia, Portugal y Países Bajos (2005-2024). Aquí entran detalles que los 3 "
                "casos no tenían: huecos al principio o al final de la serie, explicativas que también tienen huecos, y "
                "series que empiezan sin datos (el paro de Alemania empieza en 2007).", 8.5)
    inf.bloque("Resultados completos")
    ic.comprobacion3(inf, dm)
    inf.apartado("Qué quiere decir")
    inf.parrafo("Con esto, «calcula bien» está comprobado para datos mensuales. Ahora toca la otra pregunta: de todos "
                "los métodos, ¿cuál acierta más?")


def paso4(inf, dm):
    g = dm["global"]
    media = g.groupby("metodo").rmse_est.mean()
    inf.paso(4, "Precisión con datos mensuales", "Con datos reales, ¿qué método se equivoca menos?",
             f"Kalman con explicativas ({num(media['kalman_explicativas'])} de error), seguido de Kalman "
             f"({num(media['kalman'])}). El mejor método sencillo se queda en {num(media['media_movil_pond'])}: más del "
             "doble.")
    inf.apartado("Qué hicimos")
    inf.numerada([
        "Se cogieron series reales y completas.",
        "Se les quitaron datos que sí se conocen, de 14 formas distintas (los escenarios).",
        "Cada método de la herramienta imputó esos huecos.",
        "Se comparó lo imputado con el dato real y se calculó el error.",
        "Los escenarios al azar se repitieron 5 veces con huecos distintos, para no depender de la suerte de dónde caía "
        "el hueco.",
    ], tam=8.5)
    inf.apartado("Un ejemplo")
    inf.parrafo("Al comercio minorista de España se le quita diciembre de 2015, que valía 114,3 (noviembre, 92,4; enero, "
                "99,3). La interpolación lineal promedia noviembre y enero y pone 95,9: se equivoca en 18,4 puntos. "
                "Kalman, que sabe que en diciembre toca el pico de Navidad, pone 114,8: se equivoca en 0,5. (Calculado "
                "con la herramienta.) Repetido en las 18 series, los 14 escenarios y las repeticiones, se ve quién se "
                "equivoca menos en general.", 8.5)
    inf.bloque("Los datos, los escenarios y los métodos")
    ic.datos(inf, dm)
    ic.escenarios(inf, dm)
    ic.metodos(inf)
    fi.kalman_cambio_tendencia(inf)
    inf.bloque("Resultados completos")
    ic.resumen(inf, dm)
    ic.precision(inf, dm)
    ic.por_escenario(inf, dm)
    ic.por_serie(inf, dm)
    ic.intervalos(inf, dm)
    ic.recomendaciones(inf)
    inf.apartado("Qué quiere decir")
    inf.parrafo("Con series mensuales, Kalman es la mejor opción: usa los vecinos y el mismo mes de otros años, y con "
                "explicativas, lo que pasó en otras series ese mes. Pero esto es dentro de la herramienta: ¿hay algo fuera "
                "que lo haga mejor? (paso 5). ¿Y vale para datos que no sean mensuales? (paso 6).")


def paso5(inf, dm):
    g = dm["global"]
    media = g.groupby("metodo").rmse_est.mean()
    mejor_hi = min((m for m in media.index if m.startswith("hi_")), key=lambda m: media[m])
    inf.paso(5, "Frente a otras librerías: HyperImpute y PyPOTS", "¿Hay algo fuera de la herramienta que impute mejor?",
             f"No. El mejor de HyperImpute ({ic.nombre(mejor_hi)}, {num(media[mejor_hi])}) queda al nivel de los métodos "
             "sencillos; ninguna de las 46 redes de PyPOTS mejora a Kalman.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Con los mismos datos y los mismos huecos del paso 4, se imputó también con dos librerías externas "
                "reconocidas, para comparar la herramienta con lo mejor que existe.")
    inf.apartado("Qué es HyperImpute")
    inf.parrafo("Una librería de Python de código abierto del van der Schaar Lab (Universidad de Cambridge), publicada en "
                "2022 en ICML. Reúne los métodos de imputación más usados en investigación: 14 modelos (media, mediana, "
                "EM, ICE, MICE, missforest, softimpute, sinkhorn y redes neuronales como GAIN, MIWAE o MIRACLE). Ve los "
                "datos como una tabla (cada fila una fecha, cada columna una variable) e imputa por rondas: rellena con "
                "la media, entrena un modelo que predice cada columna con las demás y repite hasta que no cambia.", 8.5)
    inf.parrafo("Ejemplo: para imputar el comercio de diciembre de 2015, missforest busca los meses con producción, paro, "
                "precios y confianza parecidos y promedia su comercio. Pero no sabe que diciembre va después de noviembre "
                "ni que en diciembre toca el pico: no usa los vecinos ni la estacionalidad. Por eso pierde frente a "
                "Kalman.", 8.5)
    inf.apartado("Qué es PyPOTS")
    inf.parrafo("Una librería de redes neuronales hechas para series temporales con huecos (transformers, redes "
                "recurrentes, modelos de difusión). Como entrenarlas es lento, se hizo una criba: 46 modelos, 6 series (el "
                "comercio minorista de cada país) y 2 escenarios (meses sueltos al azar y bloque de 6 meses).", 8.5)
    inf.bloque("Resultados completos")
    fi.alternativas_mensual(inf)
    ic.pypots(inf, dm)
    inf.apartado("Qué quiere decir")
    inf.parrafo("La herramienta no tiene nada que envidiar a las librerías de referencia: su Kalman se equivoca menos de "
                "la mitad que lo mejor de fuera. Para lo que viene, de todo HyperImpute solo se usa missforest, el mejor y "
                "de los más rápidos.")


def paso6(inf, d):
    inf.paso(6, "Banco de pruebas ampliado: 7 tipos de datos", "Lo de los pasos 4 y 5 es con series mensuales con "
             "estacionalidad. ¿Vale para cualquier tipo de datos, o el mejor método cambia?",
             "Cambia, y sobre todo según la estacionalidad: con ella gana Kalman; sin ella (anuales, desestacionalizadas), "
             "una interpolación acierta lo mismo, y con menos de 20 datos, más.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Lo mismo que en el paso 4 (quitar datos conocidos, imputar, medir el error), pero con datos de todo "
                "tipo, para que las conclusiones se puedan extrapolar a cualquier serie. Los huecos se adaptaron a cada "
                "frecuencia (un bloque «largo» son 12 meses en mensual, 8 trimestres en trimestral, 5 años en anual). Se "
                "calculó todo en una noche: 106.941 casos con la herramienta y 17.475 con HyperImpute (missforest).")
    inf.apartado("Un ejemplo")
    inf.parrafo("Al paro anual de España (Banco Mundial, 1990-2023) se le quitan 2008 y 2009, que valían 11,3 % y "
                "17,9 %; alrededor, 2007 = 8,2 % y 2010 = 19,9 %. Lo que imputa la herramienta: PCHIP 10,8 y 15,9; "
                "interpolación lineal 12,1 y 16,0; Kalman 11,4 y 15,7. Los tres se equivocan parecido (entre 0,2 y 2 "
                "puntos): en una serie anual no hay estaciones que aprovechar, y Kalman pierde su ventaja. Justo lo "
                "contrario que en el ejemplo mensual del paso 4.", 8.5)
    inf.bloque("Los datos y los huecos")
    fi.datos(inf, d)
    fi.huecos(inf, d)
    inf.bloque("Resultados completos")
    fi.por_conjunto(inf, d)
    fi.por_tipo(inf, d)
    fi.por_variable(inf, d)
    fi.desestacionalizar(inf, d)
    inf.titulo("Frente a HyperImpute (missforest), en los mismos datos")
    dibujar, filas = fi.g_hyperimpute(d)
    inf.grafico(0.36, dibujar)
    inf.nota(f"Azul: el mejor método de la herramienta; naranja: HyperImpute. La herramienta tiene menos error en "
             f"{sum(1 for _, a, b in filas if a < b)} de las {len(filas)} combinaciones; en los bloques diarios, empate.")
    inf.apartado("Qué quiere decir")
    inf.parrafo("No hay un método mejor para todo: depende del tipo de datos. Pero falta saber si esas diferencias son "
                "de verdad o podrían ser suerte (paso 7).")


def paso7(inf, d):
    inf.paso(7, "Nivel de seguridad y tabla de decisión", "Cuando un método sale mejor, ¿lo es de verdad o ha sido "
             "suerte de las series elegidas?",
             "Para cada tipo de datos y de hueco se dice el mejor método y si la seguridad es alta, media o un empate.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Que un método tenga menos error medio no basta: podría ganar por mucho en unas pocas series y perder en "
                "las demás. Por eso, el mejor de cada grupo se comparó serie a serie con cada uno de los demás, de dos "
                "formas:")
    inf.numerada([
        "Cuántas series gana. Ejemplo: en los bloques trimestrales, Kalman con explicativas se equivoca menos que Kalman "
        "sin explicativas en 111 de las 137 series (81 %).",
        "Si la diferencia podría ser azar. Se repite el cálculo 2.000 veces sorteando qué series entran (bootstrap). En "
        "el ejemplo, la diferencia media es 0,026 y en el 95 % de los sorteos queda entre 0,018 y 0,033. Como nunca "
        "llega a 0, no es casualidad.",
    ], tam=8.5)
    inf.tabla(["Seguridad", "Cuándo", "Cómo leerlo"], [
        ["Alta", "Gana a todos los demás en al menos el 80 % de las series, y la diferencia no es casualidad",
         "Usa este método"],
        ["Media", "La diferencia no es casualidad, pero gana en menos del 80 % de las series",
         "Usa este método; a veces otro acierta más"],
        ["Empate", "Con algún método la diferencia podría ser casualidad", "Cualquiera de los empatados sirve"],
    ], anchos=[0.14, 0.56, 0.3], tam=7.2, negrita_col0=True, colores=[[fi.COLOR_SEG["alta"]] * 3,
                                                                       [fi.COLOR_SEG["media"]] * 3,
                                                                       [fi.COLOR_SEG["empate"]] * 3],
              alineacion=["left", "left", "left"])
    inf.bloque("Resultados completos")
    fi.resumen(inf, d)
    fi.guia(inf, d)
    inf.apartado("Qué quiere decir, en 4 reglas")
    inf.numerada([
        "Con estacionalidad (mensual o trimestral sin desestacionalizar): Kalman con explicativas, o Kalman si no hay "
        "explicativas. Gana en todos los huecos.",
        "Sin estacionalidad (anual o desestacionalizada): una interpolación (lineal, PCHIP o makima) acierta lo mismo que "
        "Kalman. La excepción es la trimestral desestacionalizada, donde las explicativas siguen dando ventaja a Kalman.",
        "Con menos de 20 datos: interpolación lineal. Kalman no tiene datos suficientes para estimar su modelo.",
        "Al final de la serie, casi todo empata: ningún método prevé bien lo que viene.",
    ], tam=8.5)


def paso8(inf, d):
    inf.paso(8, "Comprobación fuera de lo mensual con MATLAB y R", "Los pasos 2 y 3 comprobaron las cuentas con series "
             "mensuales. ¿Calcula igual de bien con datos trimestrales (periodo 4) y anuales (sin estacionalidad)?",
             "Sí. Mismos números que MATLAB y R (salvo el redondeo), y Kalman tan preciso como el de R.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Lo mismo que en el paso 3, con los conjuntos nuevos: una muestra fija de 20 series trimestrales y 20 "
                "anuales, con los escenarios de su frecuencia y 2 repeticiones (300 y 296 casos). Se exportaron y se "
                "imputaron en MATLAB y R con los mismos scripts.")
    inf.apartado("Con qué datos")
    inf.parrafo("Trimestrales: PIB, consumo, inversión, exportaciones y empleo de países de la UE (Eurostat). Anuales: "
                "indicadores del Banco Mundial (PIB per cápita, paro, esperanza de vida, población urbana, energía "
                "renovable…) de 60 países. Las series concretas salen de un sorteo fijo, así que se pueden repetir.", 8.5)
    inf.bloque("Resultados completos")
    fi.comprobacion_externa(inf, d)
    fi.herramienta_bien(inf, d)


def final(inf, d, dm):
    inf.dentro = False
    inf.titulo("Conclusión: lo que dicen los 8 pasos")
    inf.dentro = True
    inf.apartado("¿La herramienta calcula bien?")
    inf.parrafo("Sí, y comprobado de cuatro formas independientes: contra las librerías de referencia (paso 1), a mano "
                "con MATLAB y R (paso 2), en todos los tipos de hueco (paso 3) y con datos mensuales, trimestrales y "
                "anuales (paso 8). Las únicas diferencias son el redondeo a 4 decimales.")
    inf.apartado("¿Qué método uso?")
    inf.tabla(["Si tu serie es…", "Usa", "Seguridad"], [
        ["Mensual o trimestral, con estacionalidad", "Kalman con explicativas (o Kalman, si no hay explicativas)",
         "Alta o media"],
        ["Trimestral desestacionalizada", "Kalman con explicativas", "Alta o media"],
        ["Mensual desestacionalizada", "Interpolación lineal o Kalman (empatan)", "Empate"],
        ["Anual (20 a 60 datos)", "PCHIP, makima o interpolación lineal (Kalman casi igual)", "Empate o media"],
        ["Anual corta (menos de 20 datos)", "Interpolación lineal", "Media"],
        ["Diaria, con otras variables", "Kalman con explicativas", "Alta o media"],
        ["Hueco al final de la serie", "Kalman o una interpolación; ninguno es fiable", "Empate"],
    ], anchos=[0.36, 0.46, 0.18], tam=7.4, negrita_col0=True, alineacion=["left", "left", "center"])
    inf.apartado("¿Hay algo mejor fuera?")
    inf.parrafo("No. Ni los 14 modelos de HyperImpute ni las 46 redes de PyPOTS mejoran a Kalman de la herramienta; el "
                "mejor de fuera (missforest) solo empata una vez, en los bloques de las series diarias.")
    inf.titulo("Tablas resumen: qué funciona en cada caso, frente a HyperImpute y PyPOTS", 2)
    fi.tablas_resumen(inf, d, dm)
    fi.tablas_escenarios(inf)
    fi.limitaciones(inf)
    fi.anexo(inf)


def main():
    d = fi.cargar()
    dm = ic.cargar_todo()
    with PdfPages(SALIDA) as pdf:
        inf = Pasos(pdf)
        portada(inf)
        antes(inf)
        paso1(inf)
        paso2(inf, dm)
        paso3(inf, dm)
        paso4(inf, dm)
        paso5(inf, dm)
        paso6(inf, d)
        paso7(inf, d)
        paso8(inf, d)
        final(inf, d, dm)
        inf.cerrar()
        pdf.infodict()["Title"] = "El banco de pruebas, paso a paso"
    print(f"Guardado en {SALIDA} ({inf.pagina} páginas)")


if __name__ == "__main__":
    main()
