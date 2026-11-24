"""Banco de pruebas, capa 1: cada método de imputación da lo mismo que una implementación de referencia independiente.

Los demás tests comprueban que el resultado no cambia; estos, que es correcto. Para cada método se compara con:
- scipy (interpolaciones), pandas (último/siguiente valor, media, mediana) y statsmodels (regresión);
- una versión "a lo bruto" escrita aquí, lo más literal posible, cuando no hay librería que haga lo mismo
  (medias móviles, media estacional);
- un resultado teórico conocido, para el EM y la imputación múltiple: si solo le faltan datos a la explicada, el EM
  tiene que dar la predicción de la regresión, y la media de muchas imputaciones múltiples tiene que acercarse a ella.

Las librerías de referencia solo hacen falta para estos tests (requirements-dev.txt), no para la aplicación. Si no están
instaladas, los tests se saltan en vez de fallar.
"""
import numpy as np
import pytest

from senales.imputacion import con_explicativas, metricas, multiple, simples
from senales.imputacion.preparar import preparar

scipy_interpolate = pytest.importorskip("scipy.interpolate")
scipy_stats = pytest.importorskip("scipy.stats")
pd = pytest.importorskip("pandas")
sm = pytest.importorskip("statsmodels.api")

TOLERANCIA = 1e-9          # para cálculos deterministas: solo se admite el error de redondeo


# ---------------------------------------------------------------- datos de prueba

def _serie(semilla, n=60):
    """Una serie con tendencia, ciclo y ruido, como las de la herramienta."""
    rng = np.random.default_rng(semilla)
    t = np.arange(n)
    return 10 + 0.3 * t + 4 * np.sin(2 * np.pi * t / 12) + rng.normal(0, 1, n)


# huecos de distintos tipos: sueltos, en bloque, al principio, al final, varios a la vez
HUECOS = {
    "uno_suelto": [(20, 20)],
    "bloque": [(15, 24)],
    "al_principio": [(0, 4)],
    "al_final": [(52, 59)],
    "junto_a_los_bordes": [(1, 2), (57, 58)],     # entre el primer y el segundo dato: ahí cuentan las pendientes de los extremos
    "varios": [(3, 5), (18, 18), (30, 37), (50, 51)],
}
CASOS = [(nombre, semilla) for nombre in HUECOS for semilla in (1, 2, 3)]
IDS = [f"{nombre}-s{semilla}" for nombre, semilla in CASOS]


def _problema(nombre, semilla, explicativas=()):
    return preparar(list(_serie(semilla)), HUECOS[nombre], [list(e) for e in explicativas])


def _conocidos(p):
    x = np.flatnonzero(~np.isnan(p.y))
    return x, p.y[x]


def _comparar(obtenido, esperado, p):
    """Compara solo los puntos a imputar; los conocidos no se tocan nunca."""
    np.testing.assert_array_equal(obtenido[~p.objetivo], p.y[~p.objetivo])
    np.testing.assert_allclose(obtenido[p.objetivo], esperado[p.objetivo], rtol=0, atol=TOLERANCIA, equal_nan=True)


def _extremos_planos(p, interior):
    """Fuera del primer y del último dato conocido, la herramienta mantiene el valor más cercano."""
    x, y = _conocidos(p)
    t = np.arange(p.n)
    return np.where(t < x[0], y[0], np.where(t > x[-1], y[-1], interior))


# ---------------------------------------------------------------- métodos que solo usan la propia serie

@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_interpolacion_lineal_como_scipy(nombre, semilla):
    p = _problema(nombre, semilla)
    x, y = _conocidos(p)
    referencia = scipy_interpolate.interp1d(x, y, bounds_error=False, fill_value=(y[0], y[-1]))(np.arange(p.n))
    _comparar(simples.interpolacion(p), referencia, p)


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_spline_natural_como_scipy(nombre, semilla):
    p = _problema(nombre, semilla)
    x, y = _conocidos(p)
    spline = scipy_interpolate.CubicSpline(x, y, bc_type="natural")
    _comparar(simples.polinomica(p), _extremos_planos(p, spline(np.arange(p.n))), p)


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_pchip_como_scipy(nombre, semilla):
    p = _problema(nombre, semilla)
    x, y = _conocidos(p)
    curva = scipy_interpolate.PchipInterpolator(x, y)
    _comparar(simples.pchip(p), _extremos_planos(p, curva(np.arange(p.n))), p)


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_makima_como_scipy(nombre, semilla):
    p = _problema(nombre, semilla)
    x, y = _conocidos(p)
    curva = scipy_interpolate.Akima1DInterpolator(x, y, method="makima")
    _comparar(simples.makima(p), _extremos_planos(p, curva(np.arange(p.n))), p)


def test_pchip_y_makima_con_tramos_planos_y_picos():
    """Los casos delicados de las pendientes: tramos planos, cambios de sentido y distancias desiguales."""
    y = [1, 1, 1, None, 3, 3, None, None, 0, 5, None, 5, 5, 2, None, 2, 8]
    p = preparar(y, [], [])
    x, v = _conocidos(p)
    _comparar(simples.pchip(p), _extremos_planos(p, scipy_interpolate.PchipInterpolator(x, v)(np.arange(p.n))), p)
    _comparar(simples.makima(p),
              _extremos_planos(p, scipy_interpolate.Akima1DInterpolator(x, v, method="makima")(np.arange(p.n))), p)


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_ultimo_y_siguiente_valor_como_pandas(nombre, semilla):
    p = _problema(nombre, semilla)
    serie = pd.Series(p.y)
    _comparar(simples.ultimo_valor(p), serie.ffill().to_numpy(), p)
    _comparar(simples.siguiente_valor(p), serie.bfill().to_numpy(), p)


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_media_y_mediana_como_pandas(nombre, semilla):
    p = _problema(nombre, semilla)
    serie = pd.Series(p.y)
    _comparar(simples.media(p), serie.fillna(serie.mean()).to_numpy(), p)
    _comparar(simples.mediana(p), serie.fillna(serie.median()).to_numpy(), p)


def _media_movil_a_lo_bruto(p, k, solo_anteriores, ponderada):
    """Literal: para cada hueco, busca uno a uno los k datos conocidos más cercanos antes (y después) y los promedia."""
    resultado = p.y.copy()
    for i in np.flatnonzero(p.objetivo):
        vecinos = [j for j in range(i - 1, -1, -1) if not np.isnan(p.y[j])][:k]
        if not solo_anteriores:
            vecinos += [j for j in range(i + 1, p.n) if not np.isnan(p.y[j])][:k]
        if vecinos:
            pesos = [1 / abs(j - i) if ponderada else 1.0 for j in vecinos]
            resultado[i] = sum(w * p.y[j] for w, j in zip(pesos, vecinos)) / sum(pesos)
    return resultado


@pytest.mark.parametrize("k", [1, 3, 5])
@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_medias_moviles_como_a_lo_bruto(nombre, semilla, k):
    p = _problema(nombre, semilla)
    metodos = {
        (False, False): simples.media_movil,
        (True, False): simples.media_movil_anteriores,
        (False, True): simples.media_movil_ponderada,
        (True, True): simples.media_movil_ponderada_anteriores,
    }
    for (solo_anteriores, ponderada), metodo in metodos.items():
        _comparar(metodo(p, {"k": k}), _media_movil_a_lo_bruto(p, k, solo_anteriores, ponderada), p)


@pytest.mark.parametrize("quitar_tendencia", [True, False])
@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_media_estacional_como_statsmodels(nombre, semilla, quitar_tendencia):
    """La recta se ajusta con statsmodels y la media de cada momento del ciclo con pandas."""
    p = _problema(nombre, semilla)
    periodo = 12
    t = np.arange(p.n)
    conocido = ~np.isnan(p.y)
    tendencia = np.zeros(p.n)
    if quitar_tendencia:
        ajuste = sm.OLS(p.y[conocido], sm.add_constant(t[conocido])).fit()
        tendencia = ajuste.params[0] + ajuste.params[1] * t
    resto = pd.Series(p.y - tendencia)
    media_de_cada_fase = resto.groupby(t % periodo).transform("mean").to_numpy()   # pandas ignora los NaN
    referencia = tendencia + media_de_cada_fase
    _comparar(simples.media_estacional(p, {"periodo": periodo, "quitar_tendencia": quitar_tendencia}), referencia, p)


# ---------------------------------------------------------------- métodos con explicativas

def _explicativas(semilla, n=60, huecos_en_x=False):
    """Dos explicativas relacionadas con la serie (y una tercera sin relación)."""
    rng = np.random.default_rng(100 + semilla)
    y = _serie(semilla, n)
    x1 = 0.8 * y + rng.normal(0, 1.5, n)
    x2 = np.sin(np.arange(n) / 5) * 3 + 0.2 * y + rng.normal(0, 1, n)
    x3 = rng.normal(0, 1, n)
    X = [x1, x2, x3]
    if huecos_en_x:
        X[0] = X[0].copy()
        X[0][[17, 33, 34]] = np.nan          # a x1 le faltan datos, también en puntos a imputar
    return [[None if np.isnan(v) else v for v in x] for x in X]


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_regresion_como_statsmodels(nombre, semilla):
    """La predicción y su desviación (la del intervalo de predicción clásico) salen como en statsmodels."""
    p = _problema(nombre, semilla, _explicativas(semilla))
    completa, desviacion = con_explicativas.regresion(p)
    conocido = ~np.isnan(p.y)
    ajuste = sm.OLS(p.y[conocido], sm.add_constant(p.X[conocido])).fit()
    prediccion = ajuste.get_prediction(sm.add_constant(p.X[p.objetivo], has_constant="add"))
    np.testing.assert_allclose(completa[p.objetivo], prediccion.predicted_mean, rtol=0, atol=1e-8)
    np.testing.assert_allclose(desviacion[p.objetivo], prediccion.se_obs, rtol=1e-8)


def test_regresion_con_huecos_en_las_explicativas_como_statsmodels():
    """Donde a una explicativa le falta el dato, el punto se predice con un modelo sin ella."""
    p = _problema("varios", 1, _explicativas(1, huecos_en_x=True))
    completa, desviacion = con_explicativas.regresion(p)
    for i in np.flatnonzero(p.objetivo):
        columnas = np.flatnonzero(~np.isnan(p.X[i]))
        filas = ~np.isnan(p.y) & ~np.isnan(p.X[:, columnas]).any(axis=1)
        ajuste = sm.OLS(p.y[filas], sm.add_constant(p.X[filas][:, columnas])).fit()
        prediccion = ajuste.get_prediction(np.concatenate([[1.0], p.X[i, columnas]])[None, :])
        assert completa[i] == pytest.approx(prediccion.predicted_mean[0], abs=1e-8)
        assert desviacion[i] == pytest.approx(prediccion.se_obs[0], rel=1e-8)


def test_regresion_estocastica_reparte_el_ruido_como_dice_el_manual():
    """Con muchos huecos, lo imputado menos la predicción de statsmodels tiene que ser una normal N(0, σ̂²)."""
    n = 2000
    rng = np.random.default_rng(7)
    x = rng.normal(0, 1, n)
    y = 3 + 2 * x + rng.normal(0, 1.5, n)
    p = preparar(list(y), [(500, 1499)], [list(x)])
    completa, _ = con_explicativas.regresion_estocastica(p, {"semilla": 1})
    conocido = ~np.isnan(p.y)
    ajuste = sm.OLS(p.y[conocido], sm.add_constant(x[conocido])).fit()
    ruido = (completa[p.objetivo] - ajuste.predict(sm.add_constant(x[p.objetivo]))) / np.sqrt(ajuste.scale)
    assert abs(ruido.mean()) < 0.1
    assert abs(ruido.std() - 1) < 0.05
    assert scipy_stats.kstest(ruido, "norm").pvalue > 0.01


@pytest.mark.parametrize("nombre,semilla", CASOS, ids=IDS)
def test_em_da_la_regresion_si_solo_falta_la_explicada(nombre, semilla):
    """Resultado teórico: si las explicativas están completas, el EM converge a la regresión con los puntos conocidos, y
    su desviación es la de los residuos de máxima verosimilitud (suma de cuadrados / n, sin el término de la recta)."""
    p = _problema(nombre, semilla, _explicativas(semilla))
    completa, desviacion = con_explicativas.em(p, iteraciones=5000, tolerancia=1e-12)
    conocido = ~np.isnan(p.y)
    ajuste = sm.OLS(p.y[conocido], sm.add_constant(p.X[conocido])).fit()
    esperado = ajuste.predict(sm.add_constant(p.X[p.objetivo], has_constant="add"))
    np.testing.assert_allclose(completa[p.objetivo], esperado, rtol=0, atol=1e-5)
    np.testing.assert_allclose(desviacion[p.objetivo], np.sqrt(ajuste.ssr / ajuste.nobs), rtol=1e-4)


def test_imputacion_multiple_se_centra_en_la_regresion():
    """Con la a priori no informativa, la distribución de cada imputación es aproximadamente la predictiva de la
    regresión: centrada en su predicción y con su desviación. Es aleatorio, así que se mira con tolerancias."""
    p = _problema("bloque", 1, _explicativas(1))
    completa, _, muestras = multiple.imputacion_multiple(p, {"n": 50, "iteraciones": 100, "semilla": 3})
    conocido = ~np.isnan(p.y)
    ajuste = sm.OLS(p.y[conocido], sm.add_constant(p.X[conocido])).fit()
    prediccion = ajuste.get_prediction(sm.add_constant(p.X[p.objetivo], has_constant="add"))
    se = prediccion.se_obs
    # la media de 50 imputaciones se aleja de la predicción menos de ~3 errores típicos de una media de 50
    assert np.all(np.abs(completa[p.objetivo] - prediccion.predicted_mean) < 3.5 * se / np.sqrt(50))
    # y la dispersión entre imputaciones se parece a la del intervalo de predicción (±30 %, de media en el bloque)
    dispersion = np.asarray(muestras)[:, p.objetivo].std(axis=0, ddof=1)
    assert 0.7 < (dispersion / se).mean() < 1.3


# ---------------------------------------------------------------- métricas

def test_metricas_como_scipy_y_numpy():
    rng = np.random.default_rng(5)
    real = rng.normal(10, 3, 40)
    imputado = real + rng.normal(0.5, 1, 40)
    otra = real * 0.5 + rng.normal(0, 2, 40)
    assert metricas.mae(real, imputado) == pytest.approx(np.mean(np.abs(imputado - real)), rel=1e-12)
    assert metricas.rmse(real, imputado) == pytest.approx(np.sqrt(np.mean((imputado - real) ** 2)), rel=1e-12)
    assert metricas.pearson(real, otra) == pytest.approx(scipy_stats.pearsonr(real, otra).statistic, rel=1e-12)
    assert metricas.razon_varianzas(real, imputado) == pytest.approx(np.var(imputado) / np.var(real), rel=1e-12)


def test_cobertura_del_intervalo_es_la_teorica():
    """Si el error es de verdad normal con la desviación que da el método, el intervalo del 95 % cubre un 95 %."""
    rng = np.random.default_rng(9)
    n = 20000
    desviacion = rng.uniform(0.5, 3, n)
    real = rng.normal(0, 5, n)
    imputado = real + rng.normal(0, desviacion)
    resultado = metricas.incertidumbre(real, imputado, desviacion, real)
    assert resultado["cobertura"] == pytest.approx(0.95, abs=0.005)
    assert resultado["anchura"] == pytest.approx(2 * scipy_stats.norm.ppf(0.975) * desviacion.mean(), rel=1e-6)
