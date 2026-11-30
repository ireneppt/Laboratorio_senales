"""Los conjuntos de datos del banco de pruebas ampliado: qué series hay, de dónde salen y cómo se les quitan datos.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas):
    C:\\vb\\Scripts\\python.exe benchmark/conjuntos.py                 # descarga todos los conjuntos
    C:\\vb\\Scripts\\python.exe benchmark/conjuntos.py anual trimestral  # solo esos

Conjuntos (cada uno, una carpeta en benchmark/datos/<conjunto>/ con un CSV por país o estación):
- mensual_ue, mensual_ue_sa: Eurostat, 27 países de la UE, 2005-01 a 2024-12; comercio minorista, producción industrial,
  paro, precios y confianza del consumidor; sin desestacionalizar (NSA) y desestacionalizadas (SA).
- trimestral_ue, trimestral_ue_sa: Eurostat, 27 países, 2000-T1 a 2024-T4; PIB, consumo de los hogares, inversión,
  exportaciones, empleo y paro; NSA y SA.
- anual: Banco Mundial (Indicadores del Desarrollo Mundial), ~60 países, 1990 a 2023; 22 indicadores de economía,
  empleo, salud, educación, demografía, medio ambiente y tecnología.
- anual_corta: las mismas series anuales, solo de 2009 a 2023 (15 años): series muy cortas.
- diaria: calidad del aire y meteorología de Pekín (12 estaciones, 2013-03 a 2017-02), media diaria; del conjunto
  «beijing_multisite_air_quality» de TSDB (ecosistema PyPOTS).

En cada conjunto se imputan las series con al menos un 80 % de datos («explicadas»). Las explicativas de cada una son
las otras variables de su país (o estación): todas si son pocas (Eurostat), o las 4 más correlacionadas con ella
(Banco Mundial y Pekín, donde hay muchas más variables que datos).
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(CARPETA, "datos")
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
BANCO_MUNDIAL = "https://api.worldbank.org/v2/country/{paises}/indicator/{indicador}?format=json&date={desde}:{hasta}&per_page=20000"

UE = ["AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "EL", "ES", "FI", "FR", "HR", "HU", "IE", "IT", "LT", "LU", "LV",
      "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"]

MENSUAL = {   # columna: (tabla, filtros NSA, filtros SA)
    "comercio_minorista": ("sts_trtu_m", {"indic_bt": "VOL_SLS", "nace_r2": "G47", "unit": "I21"}, "NSA", "SCA"),
    "produccion_industrial": ("sts_inpr_m", {"indic_bt": "PRD", "nace_r2": "B-D", "unit": "I21"}, "NSA", "SCA"),
    "paro": ("une_rt_m", {"age": "TOTAL", "sex": "T", "unit": "PC_ACT"}, "NSA", "SA"),
    "precios_ipca": ("prc_hicp_midx", {"coicop": "CP00", "unit": "I15"}, None, None),
    "confianza_consumidor": ("ei_bsco_m", {"indic": "BS-CSMCI", "unit": "BAL"}, "NSA", "SA"),
}
TRIMESTRAL = {
    "pib": ("namq_10_gdp", {"na_item": "B1GQ", "unit": "CLV10_MEUR"}, "NSA", "SCA"),
    "consumo_hogares": ("namq_10_gdp", {"na_item": "P31_S14", "unit": "CLV10_MEUR"}, "NSA", "SCA"),
    "inversion": ("namq_10_gdp", {"na_item": "P51G", "unit": "CLV10_MEUR"}, "NSA", "SCA"),
    "exportaciones": ("namq_10_gdp", {"na_item": "P6", "unit": "CLV10_MEUR"}, "NSA", "SCA"),
    "empleo": ("namq_10_pe", {"na_item": "EMP_DC", "unit": "THS_PER"}, "NSA", "SCA"),
    "paro": ("une_rt_q", {"age": "Y15-74", "sex": "T", "unit": "PC_ACT"}, "NSA", "SA"),
}
INDICADORES = {   # columna: (código del Banco Mundial, tema, descripción)
    "pib_per_capita": ("NY.GDP.PCAP.KD", "economía", "PIB por habitante, dólares constantes de 2015"),
    "crecimiento_pib": ("NY.GDP.MKTP.KD.ZG", "economía", "Crecimiento anual del PIB, %"),
    "inflacion": ("FP.CPI.TOTL.ZG", "economía", "Inflación, precios de consumo, % anual"),
    "exportaciones": ("NE.EXP.GNFS.ZS", "economía", "Exportaciones de bienes y servicios, % del PIB"),
    "inversion": ("NE.GDI.TOTL.ZS", "economía", "Formación bruta de capital, % del PIB"),
    "inversion_extranjera": ("BX.KLT.DINV.WD.GD.ZS", "economía", "Inversión extranjera directa, entradas netas, % del PIB"),
    "gasto_publico": ("GC.XPN.TOTL.GD.ZS", "economía", "Gasto público, % del PIB"),
    "paro": ("SL.UEM.TOTL.ZS", "empleo", "Paro, % de la población activa (estimación OIT)"),
    "actividad_femenina": ("SL.TLF.CACT.FE.ZS", "empleo", "Tasa de actividad femenina, % de mujeres de 15 o más años"),
    "esperanza_vida": ("SP.DYN.LE00.IN", "salud", "Esperanza de vida al nacer, años"),
    "mortalidad_infantil": ("SP.DYN.IMRT.IN", "salud", "Mortalidad infantil, por 1.000 nacidos vivos"),
    "gasto_sanitario": ("SH.XPD.CHEX.GD.ZS", "salud", "Gasto sanitario corriente, % del PIB"),
    "matricula_secundaria": ("SE.SEC.ENRR", "educación", "Matriculación en secundaria, % bruto"),
    "matricula_universidad": ("SE.TER.ENRR", "educación", "Matriculación en educación terciaria, % bruto"),
    "fecundidad": ("SP.DYN.TFRT.IN", "demografía", "Fecundidad, hijos por mujer"),
    "poblacion_urbana": ("SP.URB.TOTL.IN.ZS", "demografía", "Población urbana, % del total"),
    "mayores_65": ("SP.POP.65UP.TO.ZS", "demografía", "Población de 65 o más años, % del total"),
    "energia_renovable": ("EG.FEC.RNEW.ZS", "medio ambiente", "Energía renovable, % del consumo final"),
    "superficie_forestal": ("AG.LND.FRST.ZS", "medio ambiente", "Superficie forestal, % del territorio"),
    "electricidad_renovable": ("EG.ELC.RNEW.ZS", "medio ambiente", "Electricidad renovable, % de la producida"),
    "internet": ("IT.NET.USER.ZS", "tecnología", "Usuarios de internet, % de la población"),
    "moviles": ("IT.CEL.SETS.P2", "tecnología", "Suscripciones de telefonía móvil, por 100 habitantes"),
}
PAISES_BM = ["ESP", "DEU", "FRA", "ITA", "PRT", "NLD", "BEL", "AUT", "IRL", "GRC", "POL", "CZE", "HUN", "ROU", "SWE", "FIN",
             "DNK", "NOR", "CHE", "GBR", "ISL", "USA", "CAN", "MEX", "CHL", "COL", "PER", "ARG", "BRA", "URY", "CRI", "JPN",
             "KOR", "AUS", "NZL", "TUR", "ISR", "CHN", "IND", "IDN", "THA", "VNM", "PHL", "MYS", "BGD", "PAK", "ZAF", "EGY",
             "MAR", "TUN", "NGA", "KEN", "GHA", "ETH", "SEN", "BOL", "ECU", "DOM", "JOR", "LKA"]
DIARIA_VARIABLES = ["PM2.5", "PM10", "SO2", "NO2", "CO", "O3", "TEMP", "PRES", "DEWP", "WSPM"]
DIARIA_EXPLICADAS = ["PM2.5", "O3", "TEMP"]
DIARIA_ESTACIONES = 8                         # las 8 primeras estaciones (por tiempo de cálculo)


# ---------------------------------------------------------------- configuración de cada conjunto
# frecuencia, periodo (None = sin estacionalidad), margen (puntos de cada extremo que no tocan los escenarios al azar),
# bloques (largos de los tres bloques), fijos (tramos de fechas) y explicativas (todas o las k más correlacionadas).

CONFIG = {
    "mensual_ue": dict(frecuencia="mensual", periodo=12, margen=12, bloques=(3, 6, 12), explicativas="todas",
                       fijos={"crisis_2008": ("2008-09", "2009-08"), "pandemia_2020": ("2020-03", "2020-08"),
                              "final": ("2024-07", "2024-12")}),
    "trimestral_ue": dict(frecuencia="trimestral", periodo=4, margen=4, bloques=(2, 4, 8), explicativas="todas",
                          fijos={"crisis_2008": ("2008-Q4", "2009-Q3"), "pandemia_2020": ("2020-Q2", "2020-Q3"),
                                 "final": ("2024-Q3", "2024-Q4")}),
    "anual": dict(frecuencia="anual", periodo=None, margen=2, bloques=(2, 3, 5), explicativas=4,
                  fijos={"crisis_2008": ("2008", "2009"), "pandemia_2020": ("2020", "2020"), "final": ("2022", "2023")}),
    "anual_corta": dict(frecuencia="anual", periodo=None, margen=1, bloques=(2, 3, 4), explicativas=4,
                        fijos={"crisis_2008": ("2009", "2009"), "pandemia_2020": ("2020", "2020"), "final": ("2022", "2023")}),
    "diaria": dict(frecuencia="diaria", periodo=7, margen=30, bloques=(7, 30, 90), explicativas=4,
                   fijos={"invierno_2016": ("2016-12-01", "2016-12-31"), "final": ("2017-02-15", "2017-02-28")}),
}
CONFIG["mensual_ue_sa"] = dict(CONFIG["mensual_ue"])
CONFIG["trimestral_ue_sa"] = dict(CONFIG["trimestral_ue"])


# ---------------------------------------------------------------- lectura (la usa comparar.py)

def unidades(conjunto):
    carpeta = os.path.join(DATOS, conjunto)
    return sorted(f[:-4] for f in os.listdir(carpeta) if f.endswith(".csv"))


def cargar(conjunto, unidad):
    """(fechas, {variable: array}) de un país o estación."""
    with open(os.path.join(DATOS, conjunto, f"{unidad}.csv"), encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    fechas = [fila["fecha"] for fila in filas]
    series = {c: np.array([float(fila[c]) if fila[c] not in ("", None) else np.nan for fila in filas])
              for c in filas[0] if c != "fecha"}
    return fechas, series


def explicadas(conjunto, unidad):
    """Las variables de esta unidad que se imputan: las que tienen al menos un 80 % de datos (en diaria, las elegidas)."""
    _, series = cargar(conjunto, unidad)
    candidatas = DIARIA_EXPLICADAS if conjunto == "diaria" else list(series)
    if conjunto.startswith("mensual"):
        candidatas = ["comercio_minorista", "produccion_industrial", "paro"]
    return [c for c in candidatas if c in series and np.mean(~np.isnan(series[c])) >= 0.8]


def explicativas_de(conjunto, series, explicada):
    """Las explicativas de una explicada: todas las demás o, si el conjunto lo pide, las k más correlacionadas."""
    otras = [c for c in series if c != explicada and np.mean(~np.isnan(series[c])) >= 0.5]
    k = CONFIG[conjunto]["explicativas"]
    if k == "todas" or len(otras) <= k:
        return otras
    y = series[explicada]

    def correlacion(c):
        juntos = ~np.isnan(y) & ~np.isnan(series[c])
        if juntos.sum() < 5 or np.std(series[c][juntos]) == 0:
            return 0.0
        return abs(float(np.corrcoef(y[juntos], series[c][juntos])[0, 1]))
    return sorted(otras, key=correlacion, reverse=True)[:k]


# ---------------------------------------------------------------- descargas

def _json(url, intentos=4):
    for intento in range(intentos):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return json.load(r)
        except Exception:
            if intento == intentos - 1:
                raise
            time.sleep(3 * (intento + 1))


def _eurostat(tabla, filtros, pais, desde, hasta):
    parametros = {"format": "JSON", "lang": "EN", "geo": pais, "sinceTimePeriod": desde, "untilTimePeriod": hasta,
                  **filtros}
    datos = _json(EUROSTAT + tabla + "?" + urllib.parse.urlencode(parametros))
    if not datos.get("value"):
        return {}
    tamanos = dict(zip(datos["id"], datos["size"]))
    if any(n != 1 for d, n in tamanos.items() if d != "time"):
        raise ValueError(f"{tabla} ({pais}): más de una serie {tamanos}")
    posicion = {p: t for t, p in datos["dimension"]["time"]["category"]["index"].items()}
    return {posicion[int(p)]: v for p, v in datos["value"].items()}


def _periodos(frecuencia, desde, hasta):
    a, b = int(desde[:4]), int(hasta[:4])
    if frecuencia == "mensual":
        return [f"{y}-{m:02d}" for y in range(a, b + 1) for m in range(1, 13)]
    if frecuencia == "trimestral":
        return [f"{y}-Q{q}" for y in range(a, b + 1) for q in range(1, 5)]
    return [str(y) for y in range(a, b + 1)]


def _escribir(conjunto, unidad, fechas, columnas):
    carpeta = os.path.join(DATOS, conjunto)
    os.makedirs(carpeta, exist_ok=True)
    nombres = list(columnas)
    with open(os.path.join(carpeta, f"{unidad}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["fecha", *nombres])
        for fecha in fechas:
            w.writerow([fecha, *("" if columnas[c].get(fecha) is None else columnas[c][fecha] for c in nombres)])


def descargar_eurostat(conjunto, variables, frecuencia, desde, hasta, ajuste):
    fechas = _periodos(frecuencia, desde, hasta)
    for pais in UE:
        columnas = {}
        for nombre, (tabla, filtros, nsa, sa) in variables.items():
            s_adj = nsa if ajuste == "NSA" else sa
            f = dict(filtros, **({"s_adj": s_adj} if s_adj else {}))
            try:
                columnas[nombre] = _eurostat(tabla, f, pais, desde, hasta)
            except Exception as error:
                print(f"   {pais} {nombre}: {error}")
                columnas[nombre] = {}
        _escribir(conjunto, pais, fechas, columnas)
        print(f"{conjunto} {pais}: " + " ".join(f"{c}={len(v)}" for c, v in columnas.items()), flush=True)


def descargar_banco_mundial(desde=1990, hasta=2023):
    columnas = {p: {} for p in PAISES_BM}
    for nombre, (codigo, _, _) in INDICADORES.items():
        url = BANCO_MUNDIAL.format(paises=";".join(PAISES_BM), indicador=codigo, desde=desde, hasta=hasta)
        datos = _json(url)
        for fila in datos[1] or []:
            pais = fila["countryiso3code"]
            if pais in columnas and fila["value"] is not None:
                columnas[pais].setdefault(nombre, {})[fila["date"]] = fila["value"]
        print(f"anual {nombre}: {sum(len(c.get(nombre, {})) for c in columnas.values())} datos", flush=True)
    fechas = [str(y) for y in range(desde, hasta + 1)]
    for pais, cols in columnas.items():
        _escribir("anual", pais, fechas, {n: cols.get(n, {}) for n in INDICADORES})
        _escribir("anual_corta", pais, fechas[-15:], {n: cols.get(n, {}) for n in INDICADORES})


def descargar_pekin():
    import pandas as pd
    import tsdb
    datos = tsdb.load("beijing_multisite_air_quality")
    tabla = datos["X"] if isinstance(datos, dict) else datos
    tabla = tabla.copy()
    tabla["fecha"] = pd.to_datetime(tabla[["year", "month", "day"]]).dt.strftime("%Y-%m-%d")
    estaciones = sorted(tabla["station"].unique())[:DIARIA_ESTACIONES]
    for estacion in estaciones:
        t = tabla[tabla["station"] == estacion]
        diaria = t.groupby("fecha")[DIARIA_VARIABLES].mean()      # media de las horas con dato (NaN si no hay ninguna)
        columnas = {v: {f: float(x) for f, x in diaria[v].items() if not np.isnan(x)} for v in DIARIA_VARIABLES}
        _escribir("diaria", estacion.replace(" ", "_"), list(diaria.index), columnas)
        print(f"diaria {estacion}: {len(diaria)} días", flush=True)


def main():
    pedidos = sys.argv[1:] or ["mensual", "trimestral", "anual", "diaria"]
    if "mensual" in pedidos:
        descargar_eurostat("mensual_ue", MENSUAL, "mensual", "2005-01", "2024-12", "NSA")
        descargar_eurostat("mensual_ue_sa", MENSUAL, "mensual", "2005-01", "2024-12", "SA")
    if "trimestral" in pedidos:
        descargar_eurostat("trimestral_ue", TRIMESTRAL, "trimestral", "2000-Q1", "2024-Q4", "NSA")
        descargar_eurostat("trimestral_ue_sa", TRIMESTRAL, "trimestral", "2000-Q1", "2024-Q4", "SA")
    if "anual" in pedidos:
        descargar_banco_mundial()
    if "diaria" in pedidos:
        descargar_pekin()
    for conjunto in CONFIG:
        if os.path.isdir(os.path.join(DATOS, conjunto)):
            total = sum(len(explicadas(conjunto, u)) for u in unidades(conjunto))
            print(f"{conjunto}: {len(unidades(conjunto))} unidades, {total} series a imputar")


if __name__ == "__main__":
    main()
