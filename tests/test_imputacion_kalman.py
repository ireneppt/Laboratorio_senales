"""Imputación con el filtro de Kalman (senales/imputacion/kalman.py): lo que debe hacer y su comparación con statsmodels."""
import numpy as np
import pytest

from senales.errores import ErrorDeEntrada
from senales.imputacion import imputar
from senales.imputacion import kalman as K
from senales.imputacion.preparar import preparar


def _serie(n=144, ruido=0.5, semilla=0):
    """Tendencia que cambia de rumbo + estacionalidad de 12 + ruido."""
    rng = np.random.default_rng(semilla)
    t = np.arange(n)
    tendencia = 100 + 0.3 * t - 0.006 * np.maximum(t - 60, 0) ** 2
    return tendencia + 8 * np.sin(2 * np.pi * t / 12) + rng.normal(0, ruido, n)


def _problema(y, tramos, explicativas=()):
    return preparar(list(y), tramos, [list(x) for x in explicativas])


def test_recupera_tendencia_y_estacionalidad_en_un_bloque():
    y = _serie()
    p = _problema(y, [(70, 81)])                             # un año entero sin datos
    completa, sd = K.kalman(p, {"periodo": 12})
    error = np.sqrt(np.mean((completa[70:82] - y[70:82]) ** 2))
    lineal = np.interp(np.arange(70, 82), [69, 82], [y[69], y[82]])
    assert error < 0.3 * np.sqrt(np.mean((lineal - y[70:82]) ** 2))   # mucho mejor que unir con una recta
    assert np.all(np.isnan(sd[~p.objetivo])) and np.all(sd[p.objetivo] > 0)


def test_los_datos_conocidos_no_cambian_y_no_deja_huecos():
    y = _serie()
    p = _problema(y, [(0, 3), (50, 55), (140, 143)])         # también al principio y al final
    completa, _ = K.kalman(p, {"periodo": 12})
    np.testing.assert_array_equal(completa[~p.objetivo], y[~p.objetivo])
    assert not np.isnan(completa).any()


def test_al_final_sigue_la_tendencia_y_la_estacionalidad():
    """Fuera del último dato no repite el valor más cercano (como las interpolaciones): sigue el ciclo."""
    y = _serie(ruido=0.2)
    p = _problema(y, [(132, 143)])
    completa, _ = K.kalman(p, {"periodo": 12})
    assert np.std(completa[132:144]) > 3                     # el ciclo de amplitud 8 sigue, no es una línea plana
    assert np.sqrt(np.mean((completa[132:144] - y[132:144]) ** 2)) < 3


def test_sin_periodo_no_usa_estacionalidad():
    t = np.arange(100)
    y = 50 + 0.5 * t + np.random.default_rng(1).normal(0, 0.3, 100)
    p = _problema(y, [(40, 45)])
    completa, _ = K.kalman(p, {})
    assert np.max(np.abs(completa[40:46] - y[40:46])) < 2


def test_las_explicativas_ayudan_cuando_explican_la_serie():
    rng = np.random.default_rng(3)
    x = np.cumsum(rng.normal(0, 1, 144))                     # una explicativa que se mueve a su aire
    y = _serie(ruido=0.3) + 3 * x
    p = _problema(y, [(60, 71)], [x])
    sin, _ = K.kalman(p, {"periodo": 12})
    con, _ = K.kalman_explicativas(p, {"periodo": 12})
    error = lambda c: np.sqrt(np.mean((c[60:72] - y[60:72]) ** 2))
    assert error(con) < 0.5 * error(sin)


def test_las_explicativas_con_huecos_se_rellenan():
    rng = np.random.default_rng(4)
    x = np.cumsum(rng.normal(0, 1, 144))
    y = _serie(ruido=0.3) + 2 * x
    x_con_huecos = x.copy()
    x_con_huecos[[10, 62, 63]] = np.nan
    p = preparar(list(y), [(60, 65)], [[None if np.isnan(v) else v for v in x_con_huecos]])
    completa, _ = K.kalman_explicativas(p, {"periodo": 12})
    assert not np.isnan(completa).any()


def test_el_intervalo_del_95_cubre_lo_que_debe():
    """Con datos que siguen de verdad el modelo, el intervalo del 95 % cubre el valor real en torno al 95 % de las veces."""
    dentro, total = 0, 0
    for semilla in range(12):
        rng = np.random.default_rng(100 + semilla)
        n = 144
        nivel = np.cumsum(rng.normal(0, 0.5, n)) + 100
        estacion = np.tile(rng.normal(0, 3, 12) - 0, n // 12)
        y = nivel + estacion + rng.normal(0, 1, n)
        huecos = np.sort(rng.choice(np.arange(20, n - 20), 15, replace=False))
        p = _problema(y, [(int(i), int(i)) for i in huecos])
        completa, sd = K.kalman(p, {"periodo": 12})
        dentro += int(np.sum(np.abs(completa[huecos] - y[huecos]) <= 1.96 * sd[huecos]))
        total += len(huecos)
    assert 0.85 <= dentro / total <= 0.99


def test_errores_de_entrada():
    y = _serie()
    with pytest.raises(ErrorDeEntrada, match="explicativa"):
        K.kalman_explicativas(_problema(y, [(10, 12)]), {"periodo": 12})
    with pytest.raises(ErrorDeEntrada, match="datos conocidos"):
        K.kalman(_problema(y[:8], [(3, 4)]), {"periodo": 4})   # 5 piezas: hacen falta 8 datos y quedan 6
    with pytest.raises(ErrorDeEntrada, match="periodo"):
        K.kalman(_problema(y, [(10, 12)]), {"periodo": 1})


def test_desde_imputar_con_la_dummy_ve_la_serie_entera():
    """Con la dummy en «separar», Kalman con explicativas recibe la serie entera en su orden (no solo las filas de su
    grupo), así que sigue imputando bien en los dos grupos."""
    rng = np.random.default_rng(5)
    x = np.cumsum(rng.normal(0, 1, 144))
    y = _serie(ruido=0.3) + 2 * x
    grupos = [0] * 72 + [1] * 72
    salida = imputar(list(y), [(30, 33), (100, 103)], [list(x)],
                     [{"metodo": "kalman_explicativas", "parametros": {"periodo": 12}},
                      {"metodo": "kalman", "parametros": {"periodo": 12}}], grupos=grupos, modo_dummy="separar")
    for r in salida["resultados"]:
        assert r["error"] is None, r["error"]
        assert r["metricas"]["rmse"] < 3
        assert r["intervalo"] is not None


# ---------------------------------------------------------------- contra statsmodels

sm = pytest.importorskip("statsmodels.api")


def _statsmodels(y, periodo=12, exog=None):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modelo = sm.tsa.UnobservedComponents(y, level="local linear trend", seasonal=periodo, exog=exog)
        return modelo.fit(disp=False, maxiter=300).smoother_results.smoothed_forecasts[0]


@pytest.mark.parametrize("semilla", [0, 1, 2])
@pytest.mark.parametrize("tramos", [[(70, 81)], [(5, 5), (40, 42), (90, 90), (120, 125)]], ids=["bloque", "varios"])
def test_como_statsmodels(semilla, tramos):
    """Se calcula con UnobservedComponents de statsmodels: lo imputado es exactamente lo que da statsmodels."""
    y = _serie(ruido=1.0, semilla=semilla)
    p = _problema(y, tramos)
    completa, _ = K.kalman(p, {"periodo": 12})
    referencia = _statsmodels(np.where(p.objetivo, np.nan, y))
    assert np.max(np.abs(completa[p.objetivo] - referencia[p.objetivo])) < 1e-8 * np.nanstd(p.y)


def test_con_explicativas_como_statsmodels():
    rng = np.random.default_rng(9)
    x = np.cumsum(rng.normal(0, 1, 144))
    y = _serie(ruido=1.0) + 2 * x
    p = _problema(y, [(60, 71)], [x])
    completa, _ = K.kalman_explicativas(p, {"periodo": 12})
    referencia = _statsmodels(np.where(p.objetivo, np.nan, y), exog=x[:, None])
    assert np.max(np.abs(completa[p.objetivo] - referencia[p.objetivo])) < 1e-8 * np.nanstd(p.y)


def test_por_la_api():
    """Como lo pide la pantalla: los dos Kalman, con el periodo de la serie, por /api/imputar."""
    from fastapi.testclient import TestClient

    from app import app
    y = _serie(ruido=0.5)
    x = np.cumsum(np.random.default_rng(2).normal(0, 1, len(y)))
    r = TestClient(app).post("/api/imputar", json={
        "y": [float(v) for v in y], "quitados": [[60, 65]], "explicativas": [[float(v) for v in x]],
        "metodos": [{"metodo": "kalman", "parametros": {"periodo": 12}},
                    {"metodo": "kalman_explicativas", "parametros": {"periodo": 12}}]})
    assert r.status_code == 200, r.text
    for fila in r.json()["resultados"]:
        assert fila["error"] is None, fila["error"]
        assert fila["intervalo"] is not None
        assert fila["metricas"]["rmse"] < 3
