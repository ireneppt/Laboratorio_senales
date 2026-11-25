"""Descarga de Eurostat las series reales del banco de pruebas (capa 2) y las guarda en benchmark/datos/.

Uso (desde la raíz del proyecto):  python benchmark/descargar_eurostat.py

España, mensual, de 2005-01 a 2024-12, sin desestacionalizar (la estacionalidad es parte de lo que la herramienta tiene
que tratar). Solo usa la biblioteca estándar de Python y la API pública de Eurostat (no hace falta registrarse).

Genera:
- datos/eurostat_es_mensual.csv: una columna por serie (fecha en formato AAAA-MM; vacío donde Eurostat no tiene dato);
- datos/eurostat_es_mensual.json: de dónde sale cada columna (tabla, filtros, unidad) y cuándo se descargó.
"""
import csv
import datetime
import json
import os
import urllib.parse
import urllib.request

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
DESDE, HASTA = "2005-01", "2024-12"
PAIS = "ES"

# columna: (tabla, filtros, descripción). Cada filtro deja un solo valor por dimensión: así sale una sola serie.
SERIES = {
    "comercio_minorista": ("sts_trtu_m", {"indic_bt": "VOL_SLS", "nace_r2": "G47", "s_adj": "NSA", "unit": "I21"},
                           "Comercio al por menor (sin vehículos), volumen de ventas, índice 2021 = 100"),
    "produccion_industrial": ("sts_inpr_m", {"indic_bt": "PRD", "nace_r2": "B-D", "s_adj": "NSA", "unit": "I21"},
                              "Producción industrial (minería, manufacturas y energía), índice 2021 = 100"),
    "paro": ("une_rt_m", {"age": "TOTAL", "sex": "T", "s_adj": "NSA", "unit": "PC_ACT"},
             "Tasa de paro, % de la población activa"),
    "precios_ipca": ("prc_hicp_midx", {"coicop": "CP00", "unit": "I15"},
                     "Índice de precios de consumo armonizado (IPCA), general, índice 2015 = 100"),
    "confianza_consumidor": ("ei_bsco_m", {"indic": "BS-CSMCI", "s_adj": "NSA", "unit": "BAL"},
                             "Indicador de confianza del consumidor, saldo de respuestas"),
}

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")


def meses(desde, hasta):
    anio, mes = map(int, desde.split("-"))
    fin = tuple(map(int, hasta.split("-")))
    while (anio, mes) <= fin:
        yield f"{anio:04d}-{mes:02d}"
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)


def descargar(tabla, filtros):
    """Una serie de Eurostat como {AAAA-MM: valor}. Falla si los filtros no dejan exactamente una serie."""
    parametros = {"format": "JSON", "lang": "EN", "geo": PAIS, "sinceTimePeriod": DESDE, "untilTimePeriod": HASTA, **filtros}
    url = API + tabla + "?" + urllib.parse.urlencode(parametros)
    with urllib.request.urlopen(url, timeout=120) as respuesta:
        datos = json.load(respuesta)
    tamanos = dict(zip(datos["id"], datos["size"]))
    sobran = {dim: n for dim, n in tamanos.items() if dim != "time" and n != 1}
    if sobran:
        raise ValueError(f"{tabla}: los filtros dejan más de una serie {sobran}")
    posicion_a_mes = {posicion: mes for mes, posicion in datos["dimension"]["time"]["category"]["index"].items()}
    return {posicion_a_mes[int(posicion)]: valor for posicion, valor in datos["value"].items()}


def main():
    os.makedirs(CARPETA, exist_ok=True)
    columnas = {}
    for nombre, (tabla, filtros, _) in SERIES.items():
        columnas[nombre] = descargar(tabla, filtros)
        print(f"{nombre:24s} {len(columnas[nombre]):4d} meses con dato")
    fechas = list(meses(DESDE, HASTA))
    with open(os.path.join(CARPETA, "eurostat_es_mensual.csv"), "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["fecha", *SERIES])
        for fecha in fechas:
            escritor.writerow([fecha, *("" if columnas[c].get(fecha) is None else columnas[c][fecha] for c in SERIES)])
    descripcion = {
        "fuente": "Eurostat, API de difusión (https://ec.europa.eu/eurostat/web/main/data/web-services)",
        "pais": PAIS, "desde": DESDE, "hasta": HASTA,
        "descargado": datetime.date.today().isoformat(),
        "series": {nombre: {"tabla": tabla, "filtros": filtros, "descripcion": texto,
                            "faltan": [fecha for fecha in fechas if columnas[nombre].get(fecha) is None]}
                   for nombre, (tabla, filtros, texto) in SERIES.items()},
    }
    with open(os.path.join(CARPETA, "eurostat_es_mensual.json"), "w", encoding="utf-8") as f:
        json.dump(descripcion, f, ensure_ascii=False, indent=2)
    print(f"Guardado en {CARPETA} ({len(fechas)} meses)")


if __name__ == "__main__":
    main()
