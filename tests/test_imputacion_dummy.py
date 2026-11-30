"""Imputar por grupos de una variable dummy: cada grupo solo ve sus datos."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import app
from senales.imputacion.ejecutar import imputar


def resultado(y, grupos, metodo, quitados=(), explicativas=(), parametros=None):
    r = imputar(list(y), list(quitados), [list(e) for e in explicativas], [{"metodo": metodo, "parametros": parametros or {}}], grupos=grupos)
    fila = r["resultados"][0]
    assert fila["error"] is None, fila["error"]
    return fila


def test_sin_dummy_sale_igual_que_antes():
    y = [1, 2, None, 4, 5, None, 7, 8]
    con = imputar(y, [], [], [{"metodo": "interpolacion"}], grupos=None)["resultados"][0]["imputado"]
    sin = imputar(y, [], [], [{"metodo": "interpolacion"}])["resultados"][0]["imputado"]
    assert con == sin


def test_la_media_de_cada_grupo_sale_de_sus_datos():
    # los 1 valen 10 y los 0 valen 0: con la dummy, cada hueco se rellena con la media de su grupo
    grupos = [0, 1] * 6
    y = [0 if g == 0 else 10 for g in grupos]
    y[4], y[7] = None, None                                  # uno de cada grupo
    imputado = resultado(y, grupos, "media")["imputado"]
    assert imputado[4] == 0 and imputado[7] == 10
    assert resultado(y, None, "media")["imputado"][4] == 5   # sin dummy, la media de todo


def test_la_interpolacion_usa_solo_su_grupo_y_el_tiempo_real():
    # grupo 0 en los pares (una recta 0, 2, 4...), grupo 1 en los impares (siempre 100)
    grupos = [i % 2 for i in range(12)]
    y = [100 if g else i for i, g in enumerate(grupos)]
    y[6] = None                                             # del grupo 0: sus vecinos de grupo son el 4 y el 8
    imputado = resultado(y, grupos, "interpolacion")["imputado"]
    assert imputado[6] == pytest.approx(6)                   # sin la dummy saldría 100 (entre el 5 y el 7)
    assert resultado(y, None, "interpolacion")["imputado"][6] == pytest.approx(100)


def test_la_media_estacional_cuenta_el_periodo_en_el_tiempo_real():
    # periodo 4; el grupo 1 son los puntos 0 y 1 de cada ciclo
    n = 24
    grupos = [1 if i % 4 < 2 else 0 for i in range(n)]
    y = [float(i % 4) for i in range(n)]
    y[13] = None                                            # momento 1 del ciclo, grupo 1
    imputado = resultado(y, grupos, "media_estacional", parametros={"periodo": 4, "quitar_tendencia": False})["imputado"]
    assert imputado[13] == pytest.approx(1)


def test_la_regresion_ajusta_una_recta_por_grupo():
    x = np.arange(20.0)
    grupos = [i % 2 for i in range(20)]
    y = [2 * v if g else -v for v, g in zip(x, grupos)]     # pendiente 2 en un grupo y -1 en el otro
    y[10], y[11] = None, None
    imputado = resultado(y, grupos, "regresion", explicativas=[x])["imputado"]
    assert imputado[10] == pytest.approx(-10) and imputado[11] == pytest.approx(22)


@pytest.mark.parametrize("metodo", ["em", "imputacion_multiple", "regresion_estocastica"])
def test_los_modelos_funcionan_por_grupos(metodo):
    rng = np.random.default_rng(0)
    x = rng.normal(size=60)
    grupos = [i % 2 for i in range(60)]
    y = [3 * v + (5 if g else 0) + rng.normal(scale=0.1) for v, g in zip(x, grupos)]
    fila = resultado(y, grupos, metodo, quitados=[(20, 25)], explicativas=[x])
    assert fila["sin_imputar"] == 0 and fila["metricas"]["n"] == 6
    assert fila["metricas"]["mae"] < 1                      # la dummy separa los dos niveles


def test_un_punto_sin_valor_en_la_dummy_se_queda_sin_imputar():
    y = [1, 2, None, 4, None, 6]
    grupos = [0, 0, None, 0, 0, 0]
    fila = resultado(y, grupos, "interpolacion")
    assert fila["imputado"][2] is None and fila["imputado"][4] == pytest.approx(5)
    assert fila["sin_imputar"] == 1


def test_un_grupo_sin_datos_da_un_error_que_lo_dice():
    y = [1, None, 3, None, 5, None]
    grupos = [0, 1, 0, 1, 0, 1]
    r = imputar(y, [], [], [{"metodo": "media"}], grupos=grupos)["resultados"][0]
    assert "grupo «1»" in r["error"]


def test_las_metricas_se_miden_en_la_serie_entera():
    grupos = [0, 1] * 10
    y = [float(i) if g == 0 else 50.0 for i, g in enumerate(grupos)]
    fila = resultado(y, grupos, "interpolacion", quitados=[(8, 11)])
    assert fila["metricas"]["n"] == 4 and fila["metricas"]["mae"] == pytest.approx(0)
    assert len(fila["por_tramo"]) == 1


def test_la_api_acepta_la_dummy():
    cliente = TestClient(app)
    cuerpo = {"y": [0, 10, 0, 10, None, 10, 0, 10], "metodos": [{"metodo": "media"}], "grupos": [0, 1, 0, 1, 0, 1, 0, 1]}
    r = cliente.post("/api/imputar", json=cuerpo)
    assert r.status_code == 200 and r.json()["resultados"][0]["imputado"][4] == 0
    malo = cliente.post("/api/imputar", json={**cuerpo, "grupos": [0, 2, 0, 1, 0, 1, 0, 1]})
    assert malo.status_code == 422                          # solo 0, 1 o vacío


# ----- La dummy como explicativa (cambio de nivel, como una dummy de la COVID) -----
def test_como_explicativa_la_regresion_estima_el_cambio_de_nivel():
    # y = 2·x antes del punto 30 y 2·x + 50 desde el 30 (un escalón); se quitan puntos de los dos lados
    x = np.arange(60.0)
    escalon = [0] * 30 + [1] * 30
    y = [2 * v + 50 * d for v, d in zip(x, escalon)]
    r = imputar(list(y), [(20, 24), (40, 44)], [list(x)], [{"metodo": "regresion"}], grupos=escalon, modo_dummy="explicativa")["resultados"][0]
    assert r["metricas"]["mae"] == pytest.approx(0, abs=1e-6)
    sin = imputar(list(y), [(20, 24), (40, 44)], [list(x)], [{"metodo": "regresion"}])["resultados"][0]
    assert sin["metricas"]["mae"] > 5                         # sin la dummy, la recta no sabe del salto


@pytest.mark.parametrize("metodo", ["em", "imputacion_multiple", "regresion_estocastica"])
def test_como_explicativa_funciona_en_los_demas_modelos(metodo):
    rng = np.random.default_rng(1)
    x = rng.normal(size=80)
    escalon = [0] * 40 + [1] * 40
    y = [3 * v + 20 * d + rng.normal(scale=0.2) for v, d in zip(x, escalon)]
    r = imputar(list(y), [(30, 34), (50, 54)], [list(x)], [{"metodo": metodo}], grupos=escalon, modo_dummy="explicativa")["resultados"][0]
    assert r["error"] is None and r["sin_imputar"] == 0
    assert r["metricas"]["mae"] < 1.5


def test_como_explicativa_los_metodos_sin_explicativas_no_cambian():
    y = [1, 2, None, 4, 5, None, 7, 8, 9, 10]
    escalon = [0] * 5 + [1] * 5
    con = imputar(y, [], [], [{"metodo": "interpolacion"}, {"metodo": "media"}], grupos=escalon, modo_dummy="explicativa")["resultados"]
    sin = imputar(y, [], [], [{"metodo": "interpolacion"}, {"metodo": "media"}])["resultados"]
    assert [r["imputado"] for r in con] == [r["imputado"] for r in sin]


def test_un_modo_desconocido_da_error():
    with pytest.raises(Exception):
        imputar([1, 2, None, 4], [], [], [{"metodo": "media"}], grupos=[0, 0, 1, 1], modo_dummy="otro")


def test_la_api_acepta_el_modo():
    cliente = TestClient(app)
    x = list(range(40))
    escalon = [0] * 20 + [1] * 20
    y = [2 * v + 30 * d for v, d in zip(x, escalon)]
    cuerpo = {"y": y, "quitados": [[25, 28]], "explicativas": [x], "metodos": [{"metodo": "regresion"}], "grupos": escalon, "modo_dummy": "explicativa"}
    r = cliente.post("/api/imputar", json=cuerpo)
    assert r.status_code == 200 and r.json()["resultados"][0]["metricas"]["mae"] == pytest.approx(0, abs=1e-6)
    assert cliente.post("/api/imputar", json={**cuerpo, "modo_dummy": "otro"}).status_code == 422



# ----- Varias dummy, con categorías (países apilados, trimestres…) -----
def paises_apilados(n=40, ruido=0.0, semilla=0):
    """Tres países seguidos en una sola serie: PIB = nivel del país − 2·Paro; la dummy dice de qué país es cada punto."""
    rng = np.random.default_rng(semilla)
    niveles = [100, 150, 120]
    pais = [k for k in range(3) for _ in range(n)]
    paro = list(10 + 3 * np.sin(np.arange(3 * n) / 4) + rng.normal(scale=0.5, size=3 * n))
    y = [niveles[k] - 2 * p + rng.normal(scale=ruido) if ruido else niveles[k] - 2 * p for k, p in zip(pais, paro)]
    return y, paro, pais


def test_con_nivel_propio_cada_pais_tiene_su_nivel_y_la_relacion_comun():
    y, paro, pais = paises_apilados()
    cat = [{"valores": pais, "modo": "nivel", "niveles": ["España", "Francia", "Italia"]}]
    con = imputar(y, [(10, 14), (50, 54), (90, 94)], [paro], [{"metodo": "regresion"}], categoricas=cat)["resultados"][0]
    sin = imputar(y, [(10, 14), (50, 54), (90, 94)], [paro], [{"metodo": "regresion"}])["resultados"][0]
    assert con["metricas"]["mae"] == pytest.approx(0, abs=1e-3)
    assert sin["metricas"]["mae"] > 5                        # sin las dummy, un solo nivel para los tres países


def test_un_pais_con_pocos_datos_se_apoya_en_los_demas():
    y, paro, pais = paises_apilados(ruido=0.3, semilla=1)
    y = [None if (k == 0 and i not in (0, 20, 39)) else v for i, (v, k) in enumerate(zip(y, pais))]   # a España le faltan casi todos
    cat = [{"valores": pais, "modo": "nivel"}]
    r = imputar(y, [], [paro], [{"metodo": "regresion"}], categoricas=cat)["resultados"][0]
    verdad = [100 - 2 * p for p in paro[:40]]
    error = np.mean([abs(r["imputado"][i] - verdad[i]) for i in range(40) if y[i] is None])
    assert error < 1


def test_separar_imputa_cada_categoria_por_separado():
    y, _, pais = paises_apilados()
    y[45] = None                                                    # un hueco en Francia
    r = imputar(y, [], [], [{"metodo": "media"}], categoricas=[{"valores": pais, "modo": "separar"}])["resultados"][0]
    francia = [v for v, k in zip(y, pais) if k == 1 and v is not None]
    assert r["imputado"][45] == pytest.approx(np.mean(francia), abs=1e-3)


def test_dos_dummy_a_la_vez_pais_separado_y_un_salto_con_nivel():
    y, paro, pais = paises_apilados()
    salto = [1 if (i % 40) >= 20 else 0 for i in range(120)]       # un salto a mitad de cada país
    y = [v + 30 * s for v, s in zip(y, salto)]
    cats = [{"valores": pais, "modo": "separar"}, {"valores": salto, "modo": "nivel"}]
    r = imputar(y, [(25, 29), (65, 69)], [paro], [{"metodo": "regresion"}], categoricas=cats)["resultados"][0]
    assert r["metricas"]["mae"] == pytest.approx(0, abs=1e-3)


def test_el_error_por_categoria():
    y, paro, pais = paises_apilados()
    cat = [{"valores": pais, "modo": "nivel", "niveles": ["España", "Francia", "Italia"]}]
    r = imputar(y, [(10, 14), (50, 59)], [paro], [{"metodo": "media"}], categoricas=cat)["resultados"][0]
    filas = r["por_categoria"][0]
    assert [f["nombre"] for f in filas] == ["España", "Francia", "Italia"]
    assert [f["n"] for f in filas] == [5, 10, 0] and filas[2]["mae"] is None


def test_la_api_acepta_varias_dummy():
    cliente = TestClient(app)
    y, paro, pais = paises_apilados()
    cuerpo = {"y": y, "quitados": [[10, 14]], "explicativas": [paro], "metodos": [{"metodo": "regresion"}],
              "categoricas": [{"valores": pais, "modo": "nivel", "niveles": ["A", "B", "C"]}]}
    r = cliente.post("/api/imputar", json=cuerpo)
    assert r.status_code == 200 and r.json()["resultados"][0]["metricas"]["mae"] == pytest.approx(0, abs=1e-3)
    malo = {**cuerpo, "categoricas": [{"valores": pais, "modo": "otro"}]}
    assert cliente.post("/api/imputar", json=malo).status_code == 422
