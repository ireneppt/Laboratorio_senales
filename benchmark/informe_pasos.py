"""Informe paso a paso: todo el banco de pruebas contado como un camino, para entenderlo de principio a fin. En cada paso:
la pregunta, qué se hizo, con qué datos, un ejemplo con números, qué salió y qué quiere decir.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas):
    C:\\vb\\Scripts\\python.exe benchmark/informe_pasos.py
Escribe benchmark/informe_pasos.pdf. Usa los mismos resultados y gráficos que informe_completo.py e informe_final.py.
"""
import datetime
import os
import sys

import matplotlib

matplotlib.use("Agg")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
import informe_completo as ic  # noqa: E402
import informe_final as fi  # noqa: E402
from informe_completo import AZUL, GRIS_OSCURO, IZQ, VERDE, Informe, num  # noqa: E402

SALIDA = os.path.join(CARPETA, "informe_pasos.pdf")
AZUL_F = "#e3edfb"


class Pasos(Informe):
    def paso(self, numero, titulo, pregunta, respuesta):
        """Empieza un paso: título, la pregunta que responde y la respuesta corta, en un recuadro."""
        self.titulo(f"Paso {numero}. {titulo}")
        self.tabla(["La pregunta", "La respuesta corta"], [[pregunta, respuesta]], anchos=[0.5, 0.5],
                   colores=[[AZUL_F, VERDE]], tam=8.2, alineacion=["left", "left"])

    def apartado(self, t):
        self.titulo(t, 3)


def portada(inf):
    inf.y = 0.8
    inf.fig.text(IZQ, inf.y, "El banco de pruebas,\npaso a paso", fontsize=26, fontweight="bold", va="top")
    inf.fig.text(IZQ, inf.y - 0.11, "Cómo se comprobó que la herramienta de imputación calcula bien y qué método\n"
                 "conviene para cada tipo de datos, contado en el orden en que se hizo", fontsize=11,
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
    inf.parrafo("Los pasos 1 a 3 y el 8 responden a «¿calcula bien?»; los pasos 4 a 7, a «¿qué método uso?».", 8.5,
                color=GRIS_OSCURO)


def antes(inf):
    inf.titulo("Antes de empezar: dos preguntas y cómo se mide el error")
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
    inf.apartado("Cómo se mide el error")
    inf.parrafo("Se usa el RMSE estandarizado. Ejemplo: se quitan 3 meses que valían 100, 110 y 90, y un método imputa "
                "102, 105 y 96. Los errores son 2, −5 y 6. El RMSE es la raíz de la media de sus cuadrados: "
                "√((4 + 25 + 36) / 3) = 4,65 puntos. Para poder juntar series de unidades distintas (un índice que va de "
                "80 a 130, un paro que va de 3 a 26) se divide entre lo que varía la serie (su desviación típica). Si la "
                "serie varía unos 15 puntos, el error estandarizado es 4,65 / 15 = 0,31.")
    inf.vinetas([
        "0 es perfecto.",
        "0,20 quiere decir que se equivoca un 20 % de lo que varía la serie normalmente: bastante bien.",
        "1 es como rellenar con la media de la serie: mal.",
    ])


def paso1(inf):
    inf.paso(1, "Tests contra referencias", "¿Cada método hace bien la cuenta, también en los casos raros (huecos al "
             "principio, al final, junto a los bordes)?",
             "Sí. Más de 240 tests automáticos pasan, y cazaron los 5 errores que se metieron a propósito.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Para cada método se buscó una librería conocida y fiable que haga la misma cuenta, se les dieron los "
                "mismos datos y se exigió el mismo resultado, hasta el noveno decimal:")
    inf.tabla(["Métodos de la herramienta", "Se comparan con"], [
        ["Interpolación lineal, spline cúbica, PCHIP, makima", "scipy (la librería científica de Python)"],
        ["Último y siguiente valor, media, mediana", "pandas"],
        ["Medias móviles", "una versión escrita paso a paso, aparte"],
        ["Media estacional, regresión, Kalman", "statsmodels (la librería de estadística de Python)"],
        ["EM, regresión estocástica, imputación múltiple", "el paquete norm de R"],
    ], anchos=[0.5, 0.5], tam=7.4)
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
                "fallaría.", 8.5)
    inf.apartado("¿Y si los tests no detectan nada?")
    inf.parrafo("Un test que siempre pasa no sirve. Para comprobarlo, se metieron 5 errores a propósito en los métodos y "
                "se miró si los tests fallaban:")
    inf.tabla(["Error metido", "¿Lo cazaron?"], [
        ["Las pendientes de PCHIP cambiadas", "Sí"],
        ["Un 1 % de error en el borde de makima", "Al principio no. Se añadió el caso «junto a los bordes» y ya sí"],
        ["La desviación de la regresión sin la incertidumbre de la recta", "Sí"],
        ["Un 2 % de más en la desviación del EM", "Sí"],
        ["La dispersión de la imputación múltiple alterada", "Sí"],
    ], anchos=[0.55, 0.45], tam=7.2)
    inf.apartado("Qué quiere decir")
    inf.parrafo("Las cuentas están bien hechas: cada método hace lo que dice su definición, igual que las librerías de "
                "referencia. Pero los tests los escribimos nosotros: falta que lo confirme alguien de fuera (paso 2).")


def paso2(inf, dm):
    manual = dm["manual"]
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
    inf.apartado("Qué salió con MATLAB (los 15 métodos deterministas)")
    difs = []
    for caso in ic.CASOS_MANUALES:
        m = manual[caso]["matlab"]
        difs.append(float(np.max(np.abs(m.mia - m.programa))))
    inf.parrafo(f"La mayor diferencia entre MATLAB y la herramienta, en los 3 casos y los 15 métodos, es "
                f"{num(max(difs), 5)}. Es el redondeo: la herramienta guarda los resultados con 4 decimales (si el valor "
                "exacto es 76,11864, guarda 76,1186). En el gráfico, cada cruz es lo que imputa MATLAB y cada círculo lo "
                "que imputa la herramienta; caen uno dentro del otro.")
    inf.grafico(0.5, ic.g_caso_manual("bloque_6", manual["bloque_6"]))
    inf.nota("Caso «bloque de 6 meses». Gris: la serie real. ×: MATLAB (o R, en Kalman). ○: la herramienta.")
    inf.apartado("Qué salió con R (los 2 métodos aleatorios)")
    inf.parrafo("La regresión estocástica y la imputación múltiple son aleatorias: cada vez dan un valor algo distinto. "
                "No se puede pedir el mismo número, sino la misma distribución. Para cada mes quitado se imputó 200 veces "
                "con la herramienta y 200 con R, y se compararon las medias con la z:")
    inf.parrafo("z = (media de R − media de la herramienta) / √(desv_R² / 200 + desv_herr² / 200)", 8.8, negrita=True,
                sangria=0.03)
    inf.parrafo("Ejemplo: R da de media 101,30 (desviación 2,0) y la herramienta 101,05 (desviación 2,1). La diferencia "
                "es 0,25; lo que puede variar por azar es √(2,0²/200 + 2,1²/200) = 0,205. z = 0,25 / 0,205 = 1,22. Si "
                "los dos hacen lo mismo, z sale casi siempre entre −2 y 2; un error de verdad daría 4, 5 o más.", 8.5)
    filas = []
    for m in ["regresion_estocastica", "imputacion_multiple"]:
        fila = [ic.nombre(m)]
        for caso in ic.CASOS_MANUALES:
            sub = manual[caso]["r"][manual[caso]["r"].metodo == m]
            fila.append(f"|z| máx. {num(float(np.abs(sub.z).max()))} · dispersión {num(float(sub.razon_sd.mean()))}")
        filas.append(fila)
    inf.tabla(["Método", "12 meses sueltos", "Bloque de 6 meses", "Crisis de 2008"], filas,
              anchos=[0.25, 0.25, 0.25, 0.25], colores=[["white", VERDE, VERDE, VERDE]] * 2, tam=7)
    inf.nota("|z| máx.: la mayor z entre los meses del caso. Dispersión: desviación de la herramienta / desviación de R "
             "(debe salir cerca de 1). Comparando R consigo mismo con otra semilla salen z del mismo tamaño: es azar.")
    inf.apartado("Qué salió con R (Kalman)")
    k = [manual[c]["kalman"] for c in ic.CASOS_MANUALES]
    corr = min(float(np.corrcoef(x.r, x.statsmodels)[0, 1]) for x in k)
    inf.parrafo(f"Kalman no puede dar exactamente lo mismo en dos programas: los dos estiman los parámetros del modelo "
                f"por tanteo y se paran en un punto algo distinto. Lo que se pide es que imputen casi lo mismo y acierten "
                f"lo mismo. La correlación entre lo que imputa R y lo que imputa la herramienta es de {num(corr, 3)} o "
                f"más, y el error frente al dato real es del mismo tamaño.")
    inf.apartado("Qué quiere decir")
    inf.parrafo("Alguien de fuera, con otros programas, llega a los mismos números. Pero son solo 3 casos de una serie: "
                "falta ver todos los tipos de hueco (paso 3).")


def paso3(inf, dm):
    esc = dm["esc"]
    k = esc["kalman"]
    inf.paso(3, "Comprobación por escenarios con MATLAB y R", "¿Coincide también en todos los tipos de hueco, con "
             "muchas series, y en los detalles que los 3 casos no tocaban?",
             "Sí. En 972 casos, 15 métodos iguales que MATLAB y 6 iguales que R; Kalman tan preciso como el de R.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Lo mismo que en el paso 2, pero en vez de 3 casos, con todos los huecos del estudio mensual (los del "
                "paso 4): 18 series × 14 escenarios, con sus repeticiones, 972 casos. Se exportaron los datos con los "
                "huecos, MATLAB y R imputaron cada caso por su cuenta y se compararon con la herramienta.")
    inf.parrafo("Aquí entran detalles que los 3 casos no tenían: huecos al principio o al final de la serie, explicativas "
                "que también tienen huecos, y series que empiezan sin datos (el paro de Alemania empieza en 2007).", 8.5)
    inf.apartado("Qué salió")
    inf.vinetas([
        "MATLAB: los 15 métodos coinciden en todos los casos; la mayor diferencia es 0,00005 (el redondeo).",
        "R: los 6 métodos que trae hechos (interpolación, spline, último y siguiente valor, media, mediana) coinciden.",
        f"Kalman: error medio {num(k['herramienta'])} en la herramienta y {num(k['r'])} en R. La herramienta acierta más "
        f"en el {k['gana_herr']:.0f} % de los casos: el mismo modelo, algo mejor estimado.",
    ])
    inf.grafico(0.3, ic.g_dispersion_matlab(esc))
    inf.nota("Cada punto es un método en un caso: su error en MATLAB (o R) y en la herramienta. Si calculan lo mismo, "
             "caen sobre la diagonal. Izquierda: MATLAB, todos sobre la diagonal. Derecha: Kalman, cerca de la diagonal y "
             "más puntos por debajo (la herramienta se equivoca algo menos).")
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
    inf.apartado("Con qué datos")
    inf.parrafo("18 series mensuales de Eurostat, de 2005 a 2024: 6 países (España, Alemania, Francia, Italia, Portugal "
                "y Países Bajos) × 3 variables:")
    inf.vinetas([
        "comercio minorista: estacionalidad muy marcada (pico en diciembre);",
        "producción industrial: estacionalidad marcada (caída en agosto) y más ruido;",
        "paro: suave, de cambios lentos.",
    ], tam=8.5)
    inf.parrafo("Como explicativas de cada serie, las otras variables del mismo país, más los precios (IPCA) y la "
                "confianza del consumidor. Sin desestacionalizar, a propósito.", 8.5)
    inf.apartado("Los 14 escenarios (9 propios y 5 de PyGrinder)")
    inf.tabla(["Grupo", "Escenarios"], [
        ["Meses sueltos", "Al azar (MCAR); más cuando el paro es alto (MAR); más cuando la serie está baja "
         "(MNAR)"],
        ["Bloques", "3, 6 y 12 meses seguidos, en un sitio al azar"],
        ["Épocas difíciles", "Crisis de 2008 (2008-09 a 2009-08); confinamiento de 2020 (2020-03 a 2020-08)"],
        ["Final", "Los últimos 6 meses (2024-07 a 2024-12)"],
        ["De PyGrinder (5)", "Al azar; según las explicativas; faltan los valores más altos; faltan más en septiembre y "
         "octubre; tramos de 6 meses. PyGrinder es la librería de huecos de PyPOTS: así no todo depende de nuestro "
         "diseño"],
    ], anchos=[0.25, 0.75], tam=7, negrita_col0=True, alineacion=["left", "left"])
    inf.grafico(0.3, ic.g_mascaras(dm))
    inf.nota("En rojo, los meses quitados en el comercio minorista de España en cada escenario (primera repetición).")
    inf.apartado("Qué salió")
    inf.grafico(0.3, ic.g_resumen_escenarios(g))
    inf.nota("Error medio de cada escenario. Azul oscuro: Kalman con explicativas. Azul claro: Kalman. Gris: el mejor "
             "método de la herramienta sin Kalman. Naranja: el mejor de HyperImpute (paso 5).")
    inf.apartado("Por qué gana Kalman")
    inf.parrafo("Porque, además de los vecinos, usa el mismo mes de otros años. Si falta diciembre en el comercio, la "
                "interpolación promedia noviembre y enero y se queda muy por debajo del pico de Navidad; Kalman sabe que "
                "en diciembre toca un pico. Y con explicativas, si la producción y el empleo también cayeron ese mes, "
                "lo tiene en cuenta.")
    inf.apartado("Qué quiere decir")
    inf.parrafo("Con series mensuales, Kalman es la mejor opción. Pero esto es dentro de la herramienta: ¿hay algo fuera "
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
                "reconocidas, para comparar la herramienta con lo mejor que existe:")
    inf.vinetas([
        "HyperImpute, de la Universidad de Cambridge: reúne los métodos de imputación más usados en investigación (14 "
        "modelos: media, mediana, EM, MICE, missforest, redes neuronales…). Trata los datos como una tabla: para imputar "
        "un mes mira las demás variables de ese mes, pero no sabe que enero va después de diciembre.",
        "PyPOTS: redes neuronales hechas para series temporales (transformers, redes recurrentes…). Como entrenarlas es "
        "lento, se hizo una criba: 46 modelos, 6 series y 2 escenarios (meses sueltos al azar y bloque de 6 meses).",
    ], tam=8.5)
    inf.apartado("Qué salió")
    fi.alternativas_mensual(inf)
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
    inf.apartado("Con qué datos")
    inf.tabla(["Conjunto", "Qué es", "Series"], [
        ["Mensual (UE)", "Comercio, producción industrial y paro de los 27 países de la UE (Eurostat)", "78"],
        ["Mensual desestacionalizada", "Las mismas, con la estacionalidad quitada por Eurostat", "79"],
        ["Trimestral (UE)", "PIB, consumo, inversión, exportaciones y empleo de los 27 países", "137"],
        ["Trimestral desestacionalizada", "Las mismas, desestacionalizadas", "131"],
        ["Anual", "22 indicadores del Banco Mundial (economía, salud, educación, demografía, medio ambiente, tecnología) "
         "de 60 países, 1990-2023", "1.136"],
        ["Anual corta", "Las mismas, solo los últimos 15 años", "1.270"],
        ["Diaria", "Calidad del aire (PM2.5, ozono, temperatura) en 8 estaciones de Pekín, 2013-2017", "24"],
    ], anchos=[0.25, 0.63, 0.12], tam=7, negrita_col0=True, alineacion=["left", "left", "center"])
    inf.grafico(0.45, fi.g_ejemplos)
    inf.apartado("Los huecos, en 4 grupos")
    inf.tabla(["Grupo", "Qué es", "Ejemplo en trimestral"], [
        ["Puntos sueltos", "Un 10 % de datos: al azar (MCAR), según otra variable (MAR), cuando la serie está baja (MNAR)",
         "13 trimestres sueltos"],
        ["Bloques", "Un tramo seguido: corto, medio y largo", "2, 4 y 8 trimestres"],
        ["Episodios", "Una época difícil: crisis de 2008, pandemia de 2020 (en diaria, el invierno de 2016)",
         "2008-T4 a 2009-T3"],
        ["Final de la serie", "Los últimos datos, como lo que aún no se ha publicado", "Los 2 últimos trimestres"],
    ], anchos=[0.18, 0.55, 0.27], tam=7, negrita_col0=True, alineacion=["left", "left", "left"])
    inf.apartado("Qué salió")
    inf.parrafo("Dos ejemplos opuestos. El trimestral, con estacionalidad, donde gana Kalman con claridad:", 8.5)
    inf.grafico(0.33, fi.g_ranking(d, "trimestral_ue"))
    inf.parrafo("Y el anual, sin estacionalidad, donde las interpolaciones (PCHIP, makima, lineal) empatan con Kalman:", 8.5)
    inf.grafico(0.33, fi.g_ranking(d, "anual"))
    inf.nota("Barras: error medio de los 7 mejores métodos en cada grupo de huecos. ★: el mejor. ≈: empata con él. En "
             "azul, Kalman. Los gráficos de los 7 conjuntos están en el informe final.")
    inf.apartado("La prueba de que es la estacionalidad: las mismas series, con y sin ella")
    inf.grafico(0.26, fi.g_desestacionalizar(d))
    inf.parrafo("En las mensuales originales, la interpolación lineal se equivoca el doble que Kalman (0,57 frente a "
                "0,28). En las mismas series desestacionalizadas, aciertan lo mismo (0,29 y 0,29). La interpolación no "
                "sabe nada de estaciones; quitándolas, la serie es suave y una recta entre vecinos acierta.", 8.5)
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
    inf.apartado("Qué salió: la tabla de decisión")
    filas, colores = [], []
    for conj in fi.CONJUNTOS:
        fs = [fi.fila_decision(d, conj, g) for g in fi.GRUPOS]
        filas.append([fi.CORTO[conj]] + [fi.celda(f) for f in fs])
        colores.append(["white"] + [fi.COLOR_SEG.get(f.seguridad, "white") for f in fs])
    inf.tabla(["Tipo de datos", "Puntos sueltos", "Bloques", "Episodios", "Final de la serie"], filas,
              anchos=[0.14, 0.215, 0.215, 0.215, 0.215], colores=colores, tam=6.3, negrita_col0=True,
              alineacion=["left", "center", "center", "center", "center"])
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
    c = d["comprobacion"]
    k = {n: c[n]["kalman"] for n in c}
    inf.paso(8, "Comprobación fuera de lo mensual con MATLAB y R", "Los pasos 2 y 3 comprobaron las cuentas con series "
             "mensuales. ¿Calcula igual de bien con datos trimestrales (periodo 4) y anuales (sin estacionalidad)?",
             "Sí. Mismos números que MATLAB y R (salvo el redondeo), y Kalman tan preciso como el de R.")
    inf.apartado("Qué hicimos")
    inf.parrafo("Lo mismo que en el paso 3, con los conjuntos nuevos: una muestra fija de 20 series trimestrales y 20 "
                "anuales, con los escenarios de su frecuencia y 2 repeticiones (300 y 296 casos). Se exportaron y se "
                "imputaron en MATLAB y R con los mismos scripts.")
    inf.apartado("Qué salió")
    inf.tabla(["", "Mensual (paso 3)", "Trimestral", "Anual"], [
        ["Casos", *(str(c[n]["casos"]) for n in c)],
        ["MATLAB: mayor diferencia", *(num(float(c[n]["matlab"]["max_dif"].max()), 5) for n in c)],
        ["R: mayor diferencia", *(num(float(c[n]["r"]["max_dif"].max()), 5) for n in c)],
        ["Kalman: error con R / con la herramienta", *(f"{num(k[n]['error_r'], 3)} / {num(k[n]['error_herr'], 3)}"
                                                       for n in c)],
        ["Kalman: casos en que acierta más la herramienta", *(f"{k[n]['gana_herr']:.0f} %" for n in c)],
    ], anchos=[0.4, 0.2, 0.2, 0.2], tam=7.2, negrita_col0=True)
    inf.vinetas([
        "0,00005 es el redondeo a 4 decimales. La diferencia anual de 0,00036 es de la regresión en el PIB per cápita, "
        "que vale unos 42.000: una parte entre cien millones.",
        "Kalman: en trimestral y anual, R y la herramienta aciertan lo mismo y cada uno gana en la mitad de los casos; en "
        "mensual, la herramienta acierta algo más.",
    ], tam=8.5)
    inf.grafico(0.24, fi.g_kalman_r(d))
    inf.nota("Kalman, caso a caso: error con R (horizontal) y con la herramienta (vertical). Sobre la diagonal, aciertan "
             "lo mismo.")


def final(inf, d, dm):
    inf.titulo("Conclusión: lo que dicen los 8 pasos")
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
    inf.apartado("Lo que no está comprobado")
    inf.vinetas([
        "Las series diarias no se compararon con MATLAB ni R (usan el mismo código, con periodo 7).",
        "Las series diarias son pocas (24, de una ciudad).",
        "Cada método se usó con sus parámetros por defecto.",
        "Para datos muy distintos (por ejemplo, recuentos pequeños con muchos ceros) habría que repetir la prueba.",
    ], tam=8.5)
    inf.nota("El detalle de cada paso, con todos los gráficos y tablas, está en benchmark/informe_final.pdf.")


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
