"""Imputar la misma variable en todas las unidades de un panel (países…)."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import app
from senales.imputacion.ejecutar import imputar, imputar_panel


def unidad(nombre, nivel, n=60, semilla=0, explicativa=True):
    rng = np.random.default_rng(semilla)
    x = np.linspace(0, 10, n) + rng.normal(scale=0.3, size=n)
    y = nivel + 2 * x + rng.normal(scale=0.2, size=n)
    return {"nombre": nombre, "y": list(y), "explicativas": [list(x)] if explicativa else []}


def test_cada_unidad_da_lo_mismo_que_imputarla_sola():
    unidades = [unidad("España", 10, semilla=1), unidad("Alemania", 50, semilla=2)]
    metodos = [{"metodo": "regresion"}, {"metodo": "interpolacion"}]
    r = imputar_panel(unidades, [(20, 25)], metodos)
    for u, d in zip(unidades, r["unidades"]):
        sola = imputar(u["y"], [(20, 25)], u["explicativas"], metodos)
        assert d["nombre"] == u["nombre"]
        assert [x["imputado"] for x in d["resultados"]] == [x["imputado"] for x in sola["resultados"]]


def test_el_mae_y_el_rmse_del_panel_juntan_todos_los_puntos():
    unidades = [unidad("A", 10, semilla=1), unidad("B", 50, semilla=2), unidad("C", 90, semilla=3)]
    r = imputar_panel(unidades, [(10, 14), (40, 44)], [{"metodo": "media"}])
    errores = []
    for u, d in zip(unidades, r["unidades"]):
        imp = d["resultados"][0]["imputado"]
        errores += [imp[i] - u["y"][i] for i in list(range(10, 15)) + list(range(40, 45))]
    m = r["panel"][0]["metricas"]
    assert m["n"] == 30
    assert m["mae"] == pytest.approx(np.mean(np.abs(errores)), abs=1e-3)
    assert m["rmse"] == pytest.approx(np.sqrt(np.mean(np.square(errores))), abs=1e-3)


def test_las_medidas_sin_unidades_son_la_media_de_las_unidades():
    unidades = [unidad("A", 10, semilla=1), unidad("B", 500, semilla=2)]
    r = imputar_panel(unidades, [(20, 29)], [{"metodo": "regresion"}])
    r2 = [d["resultados"][0]["metricas"]["r2"] for d in r["unidades"]]
    assert r["panel"][0]["metricas"]["r2"] == pytest.approx(np.mean(r2), abs=1e-5)


def test_la_mejora_es_frente_a_la_interpolacion_de_todo_el_panel():
    unidades = [unidad("A", 10, semilla=1), unidad("B", 50, semilla=2)]
    r = imputar_panel(unidades, [(20, 29)], [{"metodo": "interpolacion"}, {"metodo": "regresion"}])
    assert r["panel"][0]["metricas"]["mejora"] == pytest.approx(0, abs=1e-6)
    assert r["panel"][1]["metricas"]["mejora"] > 0


def test_si_falla_en_una_unidad_el_panel_dice_en_cual():
    unidades = [unidad("España", 10, semilla=1), unidad("Francia", 20, semilla=2, explicativa=False)]
    r = imputar_panel(unidades, [(20, 25)], [{"metodo": "regresion"}])
    assert r["panel"][0]["metricas"] is None
    assert r["panel"][0]["error"].startswith("Francia:")
    assert r["unidades"][0]["resultados"][0]["error"] is None


def test_cada_unidad_con_sus_explicativas_distintas():
    a = unidad("A", 10, semilla=1)
    b = unidad("B", 50, semilla=2)
    b["explicativas"].append(list(np.arange(60.0)))                 # B tiene una explicativa más
    r = imputar_panel([a, b], [(20, 25)], [{"metodo": "regresion"}])
    assert r["panel"][0]["error"] is None and r["panel"][0]["metricas"]["n"] == 12


def test_la_dummy_se_aplica_en_todas_las_unidades():
    n = 60
    escalon = [0] * 30 + [1] * 30
    unidades = []
    for nombre, nivel, semilla in [("A", 10, 1), ("B", 40, 2)]:
        x = np.linspace(0, 10, n)
        y = nivel + 2 * x + 25 * np.array(escalon) + np.random.default_rng(semilla).normal(scale=0.1, size=n)
        unidades.append({"nombre": nombre, "y": list(y), "explicativas": [list(x)]})
    con = imputar_panel(unidades, [(25, 34)], [{"metodo": "regresion"}], grupos=escalon, modo_dummy="explicativa")
    sin = imputar_panel(unidades, [(25, 34)], [{"metodo": "regresion"}])
    assert con["panel"][0]["metricas"]["mae"] < 0.5 < sin["panel"][0]["metricas"]["mae"]


def test_la_api_del_panel():
    cliente = TestClient(app)
    cuerpo = {"unidades": [unidad("A", 10, semilla=1), unidad("B", 50, semilla=2)], "quitados": [[20, 25]], "metodos": [{"metodo": "regresion"}]}
    r = cliente.post("/api/imputar-panel", json=cuerpo)
    assert r.status_code == 200
    datos = r.json()
    assert [u["nombre"] for u in datos["unidades"]] == ["A", "B"] and datos["panel"][0]["metricas"]["n"] == 12
    assert cliente.post("/api/imputar-panel", json={**cuerpo, "unidades": []}).status_code == 422
