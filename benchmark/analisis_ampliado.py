"""Análisis del banco de pruebas ampliado: qué método conviene para cada tipo de datos y con qué seguridad.

Uso (desde la raíz del proyecto, con el entorno del banco de pruebas):
    C:\\vb\\Scripts\\python.exe benchmark/analisis_ampliado.py                 # los resultados de lanzar_noche.sh
    C:\\vb\\Scripts\\python.exe benchmark/analisis_ampliado.py --prefijo piloto_   # los del piloto

Lee resultados/<prefijo><conjunto>_detalle.csv de cada conjunto y escribe en resultados/ampliado/:
- caracteristicas.csv: cada serie descrita por sus características (frecuencia, largo, estacionalidad, suavidad,
  saltos, cuánto la explican sus explicativas), para poder extrapolar a series que no están en el estudio;
- por_serie.csv: error medio (RMSE estandarizado) de cada método en cada serie y escenario (media de las repeticiones);
- ranking.csv: por conjunto y grupo de escenarios, cada método con su error medio, cuántas series gana al mejor y el
  intervalo de confianza del 95 % de la diferencia con el mejor (bootstrap por series);
- decision.csv: la tabla final, conjunto (o tipo de serie) × grupo de escenarios → método recomendado, con su nivel
  de seguridad (alta, media o empate) y los métodos empatados con él;
- por_tipo.csv: lo mismo, pero agrupando las series por sus características y no por su conjunto.

Seguridad, comparando el mejor método con cada uno de los demás en las mismas series y los mismos huecos:
- alta: el mejor tiene menos error en al menos el 80 % de las series y el intervalo de la diferencia no toca el 0;
- media: el intervalo no toca el 0, pero gana en menos del 80 % de las series;
- empate: el intervalo toca el 0 (no se puede decir cuál de los dos es mejor).
"""
import argparse
import os
import sys
import warnings

import numpy as np
import pandas as pd

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
import conjuntos  # noqa: E402

RESULTADOS = os.path.join(CARPETA, "resultados")
SALIDA = os.path.join(RESULTADOS, "ampliado")
GRUPOS = {
    "puntos sueltos": ["puntos_al_azar", "puntos_mar", "puntos_mnar_bajos"],
    "bloques": ["bloque_corto", "bloque_medio", "bloque_largo"],
    "episodios (crisis, pandemia, invierno)": ["crisis_2008", "pandemia_2020", "invierno_2016"],
    "final de la serie": ["final"],
}
CONJUNTOS = ["anual", "anual_corta", "trimestral_ue", "trimestral_ue_sa", "mensual_ue", "mensual_ue_sa", "diaria"]
B = 2000                                  # remuestreos del bootstrap
UMBRAL_GANA = 0.8


def grupo_de(escenario):
    return next((g for g, e in GRUPOS.items() if escenario in e), escenario)


# ---------------------------------------------------------------- características de cada serie

def _rellenar(y):
    ok = ~np.isnan(y)
    return np.interp(np.arange(len(y)), np.flatnonzero(ok), y[ok])


def caracteristicas(conjunto, unidad, explicada):
    fechas, todas = conjuntos.cargar(conjunto, unidad)
    y = todas[explicada]
    periodo = conjuntos.CONFIG[conjunto]["periodo"]
    conocidos = ~np.isnan(y)
    z = _rellenar(y)
    # estacionalidad (0 a 1): cuánto de la variación, una vez quitada la tendencia, se explica por el momento del ciclo
    estacionalidad = 0.0
    if periodo:
        from statsmodels.tsa.seasonal import STL
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            stl = STL(z, period=periodo, robust=True).fit()
        resto = np.var(stl.resid)
        estacionalidad = float(max(0.0, 1 - resto / max(np.var(stl.resid + stl.seasonal), 1e-12)))
        sin_estacion = z - stl.seasonal
    else:
        sin_estacion = z
    # suavidad (0 a 1): 1 = cada dato casi igual al anterior (paro, población); 0 = ruido puro (crecimiento del PIB)
    d = np.diff(sin_estacion)
    suavidad = float(max(0.0, 1 - np.var(d) / max(2 * np.var(sin_estacion), 1e-12)))
    # saltos: el mayor cambio de un dato al siguiente, en veces el cambio típico (mediana)
    tipico = np.median(np.abs(d)) or np.mean(np.abs(d)) or 1.0
    saltos = float(np.max(np.abs(d)) / tipico) if len(d) else 0.0
    # explicativas: R² de la regresión de la serie sobre sus explicativas (puntos con todo conocido)
    nombres = conjuntos.explicativas_de(conjunto, todas, explicada)
    r2 = np.nan
    if nombres:
        X = np.column_stack([todas[c] for c in nombres])
        ok = conocidos & ~np.isnan(X).any(axis=1)
        if ok.sum() > len(nombres) + 3:
            A = np.column_stack([np.ones(ok.sum()), X[ok]])
            coef, *_ = np.linalg.lstsq(A, y[ok], rcond=None)
            r2 = float(1 - np.var(y[ok] - A @ coef) / max(np.var(y[ok]), 1e-12))
    return {"conjunto": conjunto, "pais": unidad, "explicada": explicada,
            "frecuencia": conjuntos.CONFIG[conjunto]["frecuencia"], "datos": int(conocidos.sum()),
            "estacionalidad": round(estacionalidad, 3), "suavidad": round(suavidad, 3), "saltos": round(saltos, 2),
            "r2_explicativas": None if np.isnan(r2) else round(r2, 3),
            "desestacionalizada": conjunto.endswith("_sa")}


def tipo_de(c):
    """Las características de una serie en palabras, para agrupar."""
    largo = "corta (<20 datos)" if c["datos"] < 20 else ("media (20-60)" if c["datos"] <= 60 else "larga (>60)")
    est = "sin estacionalidad" if c["estacionalidad"] < 0.3 else ("estacionalidad media" if c["estacionalidad"] < 0.6
                                                                  else "estacionalidad fuerte")
    suave = "suave" if c["suavidad"] >= 0.9 else ("intermedia" if c["suavidad"] >= 0.6 else "irregular")
    return largo, est, suave


# ---------------------------------------------------------------- comparación con seguridad

def comparar(tabla):
    """tabla: filas = series, columnas = métodos, valores = error medio. Devuelve el ranking con la seguridad."""
    tabla = tabla.dropna(axis=1, thresh=int(0.9 * len(tabla)))         # métodos que imputan casi todas las series
    tabla = tabla.dropna(axis=0)
    if tabla.shape[0] < 3 or tabla.shape[1] < 2:
        return None
    medias = tabla.mean().sort_values()
    mejor = medias.index[0]
    azar = np.random.default_rng(2026)
    indices = azar.integers(0, len(tabla), size=(B, len(tabla)))
    filas = []
    for m in medias.index:
        dif = (tabla[m] - tabla[mejor]).to_numpy()                       # > 0: m se equivoca más que el mejor
        remuestreo = dif[indices].mean(axis=1)
        bajo, alto = np.percentile(remuestreo, [2.5, 97.5])
        gana = float(np.mean(dif > 0)) if m != mejor else np.nan
        if m == mejor:
            seguridad = "—"
        elif bajo <= 0:
            seguridad = "empate"
        elif gana >= UMBRAL_GANA:
            seguridad = "alta"
        else:
            seguridad = "media"
        filas.append({"metodo": m, "error_medio": round(float(medias[m]), 4), "diferencia": round(float(dif.mean()), 4),
                      "ic95_bajo": round(float(bajo), 4), "ic95_alto": round(float(alto), 4),
                      "mejor_gana_en_%": None if np.isnan(gana) else round(100 * gana, 1), "seguridad_frente_al_mejor": seguridad,
                      "series": len(tabla)})
    return pd.DataFrame(filas)


def decision_de(ranking):
    """De un ranking, el método recomendado, su seguridad (frente al segundo) y los empatados con él."""
    mejor = ranking.iloc[0]
    resto = ranking.iloc[1:]
    empatados = resto[resto.seguridad_frente_al_mejor == "empate"].metodo.tolist()
    sin_empate = resto[resto.seguridad_frente_al_mejor != "empate"]
    if empatados:
        seguridad = "empate"
    elif len(sin_empate) and (sin_empate.seguridad_frente_al_mejor == "alta").all():
        seguridad = "alta"
    else:
        seguridad = "media"
    segundo = resto.iloc[0] if len(resto) else None
    return {"recomendado": mejor.metodo, "error": mejor.error_medio, "seguridad": seguridad,
            "empatados": ", ".join(empatados),
            "segundo": None if segundo is None else segundo.metodo,
            "error_segundo": None if segundo is None else segundo.error_medio,
            "gana_al_segundo_en_%": None if segundo is None else segundo["mejor_gana_en_%"], "series": mejor.series}


# ---------------------------------------------------------------- principal

def main():
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--prefijo", default="")
    opciones = argumentos.parse_args()
    os.makedirs(SALIDA, exist_ok=True)

    detalle = []
    for c in CONJUNTOS:
        for sufijo in ("", "_hi"):
            ruta = os.path.join(RESULTADOS, f"{opciones.prefijo}{c}{sufijo}_detalle.csv")
            if os.path.exists(ruta):
                d = pd.read_csv(ruta, usecols=lambda k: k in {"conjunto", "pais", "explicada", "escenario", "repeticion",
                                                               "metodo", "origen", "rmse_est"})
                d["conjunto"] = c
                detalle.append(d)
    if not detalle:
        raise SystemExit("No hay resultados todavía")
    detalle = pd.concat(detalle, ignore_index=True)
    # la herramienta puede estar dos veces (sola y con HyperImpute, mismos huecos): se queda una
    detalle = detalle.drop_duplicates(["conjunto", "pais", "explicada", "escenario", "repeticion", "metodo"])
    detalle["grupo"] = detalle.escenario.map(grupo_de)

    series = detalle[["conjunto", "pais", "explicada"]].drop_duplicates()
    carac = pd.DataFrame([caracteristicas(*fila) for fila in series.itertuples(index=False)])
    carac[["largo", "estacionalidad_tipo", "suavidad_tipo"]] = pd.DataFrame(
        [tipo_de(c) for c in carac.to_dict("records")], index=carac.index)
    carac.to_csv(os.path.join(SALIDA, "caracteristicas.csv"), index=False)

    por_serie = (detalle.groupby(["conjunto", "pais", "explicada", "grupo", "escenario", "metodo"], as_index=False)
                 .rmse_est.mean())
    por_serie.to_csv(os.path.join(SALIDA, "por_serie.csv"), index=False)
    # por serie y grupo de escenarios: media de sus escenarios (cada serie cuenta una vez en cada grupo)
    por_grupo = por_serie.groupby(["conjunto", "pais", "explicada", "grupo", "metodo"], as_index=False).rmse_est.mean()

    rankings, decisiones = [], []
    for (conjunto, grupo), d in por_grupo.groupby(["conjunto", "grupo"]):
        tabla = d.pivot_table(index=["pais", "explicada"], columns="metodo", values="rmse_est")
        # solo con la herramienta (todas las series) y, aparte, con el rival en la muestra donde está
        for ambito, t in (("herramienta", tabla[[m for m in tabla if not m.startswith("hi_")]]),
                          ("con HyperImpute", tabla.dropna(subset=[m for m in tabla if m.startswith("hi_")] or None))):
            if ambito == "con HyperImpute" and not any(m.startswith("hi_") for m in tabla):
                continue
            r = comparar(t)
            if r is None:
                continue
            r.insert(0, "ambito", ambito)
            r.insert(0, "grupo", grupo)
            r.insert(0, "conjunto", conjunto)
            rankings.append(r)
            decisiones.append({"conjunto": conjunto, "grupo": grupo, "ambito": ambito, **decision_de(r)})
    pd.concat(rankings).to_csv(os.path.join(SALIDA, "ranking.csv"), index=False)
    pd.DataFrame(decisiones).to_csv(os.path.join(SALIDA, "decision.csv"), index=False)

    # por tipo de serie (características), juntando conjuntos
    con_tipo = por_grupo.merge(carac, on=["conjunto", "pais", "explicada"])
    por_tipo = []
    for (largo, est, suave, grupo), d in con_tipo.groupby(["largo", "estacionalidad_tipo", "suavidad_tipo", "grupo"]):
        tabla = d.pivot_table(index=["conjunto", "pais", "explicada"], columns="metodo", values="rmse_est")
        tabla = tabla[[m for m in tabla if not m.startswith("hi_")]]
        r = comparar(tabla)
        if r is not None:
            por_tipo.append({"largo": largo, "estacionalidad": est, "suavidad": suave, "grupo": grupo, **decision_de(r)})
    pd.DataFrame(por_tipo).to_csv(os.path.join(SALIDA, "por_tipo.csv"), index=False)

    pd.set_option("display.width", 220)
    print(pd.DataFrame(decisiones).to_string(index=False))
    print()
    print(pd.DataFrame(por_tipo).to_string(index=False))
    print(f"\nGuardado en {SALIDA}")


if __name__ == "__main__":
    main()
