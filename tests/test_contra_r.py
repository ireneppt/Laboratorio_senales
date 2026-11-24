"""Banco de pruebas, capa 1 (con R): el EM y la imputación múltiple, frente al paquete `norm` de R (Schafer, 1997), que
implementa los dos métodos sobre el mismo modelo, la normal multivariante.

- EM: `em.norm` da las medias y covarianzas de máxima verosimilitud; con ellas se calcula aquí el valor esperado de cada
  hueco y su desviación, y tiene que coincidir con lo que imputa la herramienta.
- Imputación múltiple: `da.norm` + `imp.norm` sacan imputaciones de la misma distribución que el MCMC de la herramienta.
  Es aleatorio, así que se compara la media y la dispersión de 200 imputaciones de cada lado, con tolerancias.

Se prueban dos casos: solo le faltan datos a la explicada, y también le faltan a una explicativa (lo que el test
teórico de test_contra_referencias.py no cubre).

Necesita R con los paquetes norm y jsonlite. Si no están, los tests se saltan. R se busca en la variable de entorno
RSCRIPT, en el PATH y en C:/Program Files/R.
"""
import glob
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(__file__))

from test_contra_referencias import _explicativas, _problema  # noqa: E402

from senales.imputacion import con_explicativas, multiple  # noqa: E402

IMPUTACIONES = 200       # por cada lado, en la imputación múltiple
ITERACIONES = 100

SCRIPT_R = r"""
suppressMessages({library(norm); library(jsonlite)})
a <- fromJSON(commandArgs(TRUE)[1])
x <- a$datos
s <- prelim.norm(x)
th <- em.norm(s, showits = FALSE, criterion = 1e-12, maxits = 20000)
p <- getparam.norm(s, th)
rngseed(a$semilla)
imputaciones <- matrix(NA, a$m, nrow(x))
for (k in 1:a$m) {          # cadenas independientes, cada una desde el EM
  th_k <- da.norm(s, th, steps = a$pasos, showits = FALSE)
  imputaciones[k, ] <- imp.norm(s, th_k, x)[, 1]
}
cat(toJSON(list(mu = p$mu, sigma = p$sigma, imputaciones = imputaciones), digits = NA))
"""


def _rscript():
    candidatos = [os.environ.get("RSCRIPT"), shutil.which("Rscript")]
    candidatos += sorted(glob.glob("C:/Program Files/R/R-*/bin/Rscript.exe"), reverse=True)
    for ruta in candidatos:
        if ruta and os.path.exists(ruta):
            comprobar = subprocess.run([ruta, "-e", 'quit(status = !all(sapply(c("norm", "jsonlite"), requireNamespace, quietly = TRUE)))'],
                                       capture_output=True, stdin=subprocess.DEVNULL)
            if comprobar.returncode == 0:
                return ruta
    return None


RSCRIPT = _rscript()
pytestmark = pytest.mark.skipif(RSCRIPT is None, reason="hace falta R con los paquetes norm y jsonlite")

CASOS = {
    "solo_falta_la_explicada": lambda: _problema("bloque", 1, _explicativas(1)),
    "faltan_tambien_explicativas": lambda: _problema("varios", 1, _explicativas(1, huecos_en_x=True)),
}


@pytest.fixture(scope="module", params=list(CASOS))
def caso(request, tmp_path_factory):
    """El problema y lo que devuelve R para él (se ejecuta una vez por caso)."""
    p = CASOS[request.param]()
    datos = np.column_stack([p.y, p.X])
    carpeta = tmp_path_factory.mktemp(request.param)
    entrada, script = carpeta / "entrada.json", carpeta / "norm.R"
    entrada.write_text(json.dumps({"datos": [[None if np.isnan(v) else float(v) for v in fila] for fila in datos],
                                   "semilla": 12345, "m": IMPUTACIONES, "pasos": ITERACIONES}), encoding="utf-8")
    script.write_text(SCRIPT_R, encoding="utf-8")
    salida = subprocess.run([RSCRIPT, str(script), str(entrada)], capture_output=True, text=True,
                            stdin=subprocess.DEVNULL, timeout=600)
    assert salida.returncode == 0, salida.stderr
    r = json.loads(salida.stdout[salida.stdout.index("{"):])          # norm escribe un aviso al cargarse
    return p, np.array(r["mu"]), np.array(r["sigma"]), np.array(r["imputaciones"])


def _esperado_dada_la_fila(fila, mu, sigma):
    """Valor esperado de la explicada (columna 0) y su desviación, dado lo que se conoce de las explicativas en esa fila."""
    O = np.flatnonzero(~np.isnan(fila[1:])) + 1
    if not len(O):
        return mu[0], np.sqrt(sigma[0, 0])
    ganancia = np.linalg.solve(sigma[np.ix_(O, O)], sigma[0, O])
    return mu[0] + ganancia @ (fila[O] - mu[O]), np.sqrt(sigma[0, 0] - ganancia @ sigma[O, 0])


def test_em_como_norm_de_r(caso):
    p, mu, sigma, _ = caso
    completa, desviacion = con_explicativas.em(p, iteraciones=20000, tolerancia=1e-12)
    datos = np.column_stack([p.y, p.X])
    for i in np.flatnonzero(p.objetivo):
        esperado, sd = _esperado_dada_la_fila(datos[i], mu, sigma)
        assert completa[i] == pytest.approx(esperado, abs=1e-5), f"punto {i}"
        assert desviacion[i] == pytest.approx(sd, rel=1e-4), f"punto {i}"


def test_imputacion_multiple_como_norm_de_r(caso):
    p, _, _, de_r = caso
    nuestras = np.vstack([multiple.imputacion_multiple(p, {"n": 50, "iteraciones": ITERACIONES, "semilla": s})[2]
                          for s in range(IMPUTACIONES // 50)])
    nuestras, de_r = nuestras[:, p.objetivo], de_r[:, p.objetivo]
    media_n, media_r = nuestras.mean(axis=0), de_r.mean(axis=0)
    sd_n, sd_r = nuestras.std(axis=0, ddof=1), de_r.std(axis=0, ddof=1)
    # las medias, a menos de 4 errores típicos de la diferencia entre dos medias de 200 (punto a punto)
    error_tipico = np.sqrt(sd_n ** 2 / len(nuestras) + sd_r ** 2 / len(de_r))
    assert np.all(np.abs(media_n - media_r) < 4 * error_tipico)
    # la dispersión, parecida en cada punto (±25 %) y casi igual de media (±10 %)
    razon = sd_n / sd_r
    assert np.all((razon > 0.75) & (razon < 1.25)), razon
    assert 0.9 < razon.mean() < 1.1, razon.mean()
