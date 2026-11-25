"""Rivales externos del banco de pruebas (capa 2): imputadores de HyperImpute y de PyPOTS, y huecos de PyGrinder.

Necesita el entorno aparte del banco de pruebas (C:\\vb), con hyperimpute, pypots y pygrinder instalados:
    C:\\vb\\Scripts\\python.exe benchmark/comparar.py --rivales hyperimpute ...

Cada rival es una función (y_con_huecos, X) -> serie completada, con la misma forma que el Kalman de comparar.py:
- y_con_huecos: la serie a imputar, con NaN en lo quitado (y en lo que ya faltaba);
- X: las explicativas, una columna cada una (pueden tener NaN).

Cómo se les dan los datos (igual para todos los de una misma librería):
- HyperImpute: una tabla (filas = meses, columnas = la serie y sus explicativas), estandarizada columna a columna con lo
  conocido (media 0, desviación 1) y devuelta a su escala al final. Sin orden temporal: así trabajan estos métodos.
- PyPOTS: las mismas columnas estandarizadas, cortadas en ventanas de 48 meses que avanzan de mes en mes (unas 190
  ventanas de una serie de 240 meses): las redes necesitan muchos ejemplos para aprender, y una serie entera es uno
  solo. Cada modelo se entrena con las ventanas (aprende ocultando datos conocidos) e imputa cada ventana; el valor de
  un mes es la media de lo que imputan todas las ventanas que lo contienen. Configuración pequeña, la misma para
  todos (2 capas, dimensión 64...), y un número fijo de épocas de entrenamiento.
"""
import functools
import inspect
import logging
import os
import warnings

import numpy as np

VENTANA = 48
EPOCAS = int(os.environ.get("BANCO_EPOCAS", "30"))


def _estandarizar(datos):
    media = np.nanmean(datos, axis=0)
    desviacion = np.nanstd(datos, axis=0)
    desviacion = np.where(desviacion == 0, 1.0, desviacion)
    return (datos - media) / desviacion, media, desviacion


def _rellenar(x):
    conocido = ~np.isnan(x)
    return np.interp(np.arange(len(x)), np.flatnonzero(conocido), x[conocido])


# ---------------------------------------------------------------- HyperImpute

HYPERIMPUTE = ["EM", "gain", "hyperimpute", "ice", "mean", "median", "mice", "miracle", "missforest", "miwae", "sinkhorn",
               "sklearn_ice", "sklearn_missforest", "softimpute"]


class _NumpyAntiguo:
    """numpy tal como lo ve el EM de HyperImpute, con np.where como en numpy < 2.1. Ese EM hace
    `np.where(np.isnan(...) is False)`: una comparación con un booleano de Python que numpy antiguo convertía en «ninguna
    fila» (y el EM seguía, empezando con una covarianza diagonal) y numpy 2.x rechaza. Así se reproduce lo que hacía,
    sin tocar la librería instalada."""

    def __getattr__(self, nombre):
        return getattr(np, nombre)

    @staticmethod
    def where(condicion, *resto):
        if not resto and np.ndim(condicion) == 0:
            return (np.flatnonzero(np.atleast_1d(condicion)),)
        return np.where(condicion, *resto)


@functools.lru_cache(maxsize=None)
def _catalogo_hyperimpute():
    warnings.simplefilter("ignore")
    logging.getLogger("hyperimpute").setLevel(logging.ERROR)
    from hyperimpute.plugins.imputers import Imputers
    return Imputers()


def _hyperimpute(nombre, y, X, semilla=0):
    import pandas as pd
    datos, media, desviacion = _estandarizar(np.column_stack([y, X]))
    np.random.seed(semilla)
    imputador = _catalogo_hyperimpute().get(nombre)
    if nombre == "EM":                                      # las variables del módulo del EM: su `np`, el de numpy antiguo
        type(imputador).__init__.__globals__["np"] = _NumpyAntiguo()
    completa = imputador.fit_transform(pd.DataFrame(datos)).to_numpy()
    return completa[:, 0] * desviacion[0] + media[0]


def rivales_hyperimpute(nombres=None):
    return {f"hi_{n}": (f"HyperImpute: {n}", functools.partial(_hyperimpute, n)) for n in (nombres or HYPERIMPUTE)}


# ---------------------------------------------------------------- PyPOTS

# configuración pequeña, la misma para todos: cada modelo toma los parámetros que pide
PARAMETROS = {
    "n_layers": 2, "d_model": 64, "d_ffn": 128, "n_heads": 4, "d_k": 16, "d_v": 16, "dropout": 0.1, "attn_dropout": 0.1,
    "patch_size": 8, "patch_stride": 4, "rnn_hidden_size": 64, "d_hidden": 64, "top_k": 3, "factor": 3,
    "moving_avg_window_size": 13, "n_decoder_layers": 1, "n_encoder_layers": 2, "n_stacks": 1, "n_levels": 2,
    "n_groups": 1, "seg_len": 12, "win_size": 2, "d_embedding": 64, "n_kernels": 4, "imputation_weight": 0.3,
    "consistency_weight": 0.1, "removal_percent": 10, "increase_factor": 0.1, "step_channels": 16, "n_channels": 64,
    "d_time_embedding": 64, "d_feature_embedding": 16, "d_diffusion_embedding": 64, "cut_freq": 12,
    "multiscale": [1, 2], "train_gpt_mlp": False, "latent_size": 8, "d_input_embed": 32, "d_learnable_embed": 32,
    "d_proj": 16, "n_temporal_heads": 4, "n_seg_steps": 12, "d_dynamic": 64, "n_hidden_layers": 2, "n_blocks": 2,
    "conv_kernel": [12], "downsampling_ratio": 2, "ffn_ratio": 2, "num_blocks": [1], "large_size": [9],
    "small_size": [3], "dims": [32], "d_projector_hidden": [64, 64], "n_projector_hidden_layers": 2,
    "inner_size": 3, "bucket_size": 4, "n_hashes": 2, "causal": False, "kernel_size": 3, "d_block_hidden": 64,
    "n_residual_layers": 2, "d_residual_hidden": 32, "n_embeddings": 128, "d_feature_encode": 8,
    "d_temporal_decoder_hidden": 32, "lags": [1, 12], "K": 4, "lambda_f": 1.0, "lambda_x": 1.0, "lambda_w": 1.0,
    "alpha": 1000.0, "eta": 1.0, "llm_model_type": "GPT2", "d_llm": 768,
    "domain_prompt_content": "Monthly macroeconomic indicators of a European country",
    "transformer_backbone": "google/flan-t5-small", "transformer_type": "encoder_only",
    "finetuning_mode": "linear-probing", "head_dropout": 0.1, "revin_affine": False, "add_positional_embedding": True,
    "value_embedding_bias": False, "orth_gain": 1.41,
}
# parámetros con otro significado según el modelo
POR_MODELO = {
    "Pyraformer": {"window_size": [2, 2]}, "FiLM": {"window_size": [16]},
    "FEDformer": {"n_heads": 8},                            # su bloque de Fourier usa 8 cabezas por dentro
    "MOMENT": {"patch_stride": 8, "d_model": 512},          # trozos sin solapar; la dimensión de T5-small
    "CSAI": {"removal_percent": 0.1},                       # pese al nombre, una fracción
    "MICN": {"conv_kernel": [4]},                           # no mayor que el número de variables (5)
}
# Koopa no funciona con series tan cortas: falla dentro de PyPOTS al elegir sus frecuencias principales
# (pypots/nn/modules/koopa/backbone.py, _get_mask_spectrum), con cualquier configuración probada.
ENTRENAMIENTO = {"epochs": EPOCAS, "batch_size": 32, "patience": None, "device": "cpu", "saving_path": None,
                 "num_workers": 0, "verbose": False}


@functools.lru_cache(maxsize=None)
def _modulo_pypots():
    warnings.simplefilter("ignore")
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    import torch
    torch.set_num_threads(1)
    import pypots.imputation as imputacion
    try:
        from pypots.utils.logging import logger
        logger.setLevel(logging.ERROR)
    except Exception:
        pass
    return imputacion


def modelos_pypots():
    modulo = _modulo_pypots()
    return sorted(n for n in dir(modulo) if not n.startswith("_") and n[0].isupper() and inspect.isclass(getattr(modulo, n)))


def _construir(nombre, n_features):
    clase = getattr(_modulo_pypots(), nombre)
    firma = inspect.signature(clase.__init__).parameters
    argumentos = {}
    for parametro, valor in {**PARAMETROS, **POR_MODELO.get(nombre, {}), **ENTRENAMIENTO,
                             "n_steps": VENTANA, "n_features": n_features}.items():
        if parametro in firma:
            argumentos[parametro] = valor
    faltan = [p for p, v in firma.items() if p != "self" and v.default is inspect._empty and p not in argumentos
              and v.kind not in (v.VAR_POSITIONAL, v.VAR_KEYWORD)]
    if faltan:
        raise ValueError(f"sin valor para {faltan}")
    return clase(**argumentos)


def _pypots(nombre, y, X, semilla=0):
    import torch
    _modulo_pypots()
    torch.manual_seed(semilla)
    np.random.seed(semilla)
    datos, media, desviacion = _estandarizar(np.column_stack([y, X]))
    n, d = datos.shape
    inicios = range(0, n - VENTANA + 1)
    ventanas = np.stack([datos[i:i + VENTANA] for i in inicios]).astype(np.float32)
    modelo = _construir(nombre, d)
    # CSAI pide también X_ori al entrenar y al imputar: se le da lo mismo que X (con los huecos), nunca los valores quitados
    conjunto = {"X": ventanas, "X_ori": ventanas} if nombre == "CSAI" else {"X": ventanas}
    if hasattr(modelo, "fit"):
        try:
            modelo.fit(conjunto)
        except NotImplementedError:
            pass
    imputado = np.asarray(modelo.predict(conjunto)["imputation"])
    if imputado.ndim == 4:                                  # los probabilísticos (CSDI, GPVAE...): varias imputaciones
        imputado = imputado.mean(axis=1)                    # por ventana; se usa su media
    suma, cuenta = np.zeros(n), np.zeros(n)
    for k, i in enumerate(inicios):
        suma[i:i + VENTANA] += imputado[k, :, 0]
        cuenta[i:i + VENTANA] += 1
    return suma / cuenta * desviacion[0] + media[0]


def rivales_pypots(nombres=None):
    return {f"pp_{n}": (f"PyPOTS: {n}", functools.partial(_pypots, n)) for n in (nombres or modelos_pypots())}


# ---------------------------------------------------------------- PyGrinder: huecos

def _nuevos(y, con_huecos):
    """Los tramos (de un punto) que PyGrinder ha quitado y que existían."""
    quitados = np.flatnonzero(np.isnan(con_huecos) & ~np.isnan(y))
    return [(int(i), int(i)) for i in quitados]


def _como_3d(y):
    return y.reshape(1, -1, 1).astype(np.float64)


def pg_mcar(rng, series, fechas, explicada):
    import pygrinder
    np.random.seed(int(rng.integers(2 ** 31)))
    y = series[explicada]
    return _nuevos(y, pygrinder.mcar(_como_3d(y), p=0.1).ravel())


def pg_mar_logistico(rng, series, fechas, explicada):
    """mar_logistic elige al azar qué columnas pierden datos: se repite (con semillas fijas) hasta que solo la explicada
    pierde datos, guiada por las otras cuatro, que se quedan completas."""
    import pygrinder
    y = series[explicada]
    otras = [_rellenar(series[c]) for c in series if c != explicada]      # mar_logistic no admite huecos de partida
    tabla = np.column_stack([_rellenar(y), *otras])
    for _ in range(200):
        np.random.seed(int(rng.integers(2 ** 31)))
        salida = pygrinder.mar_logistic(tabla.copy(), obs_rate=0.8, missing_rate=0.1)
        if np.isnan(salida[:, 0]).any() and not np.isnan(salida[:, 1:]).any():
            return _nuevos(y, np.where(np.isnan(salida[:, 0]), np.nan, y))
    raise RuntimeError("mar_logistic no ha dejado los huecos en la explicada")


def pg_mnar_valor(rng, series, fechas, explicada):
    """mnar_x: faltan todos los valores por encima de media + 1,28 desviaciones (el 10 % más alto, si fuera normal).
    Se le pasa la serie con sus huecos de partida rellenados: con NaN, mnar_x calcula una media NaN y lo quita todo."""
    import pygrinder
    y = series[explicada]
    return _nuevos(y, pygrinder.mnar_x(_como_3d(_rellenar(y)), offset=1.28).ravel())


def pg_mnar_tiempo(rng, series, fechas, explicada):
    """mnar_t: la probabilidad de que falte sube y baja con el calendario (un ciclo por año); en torno a un 10 %.
    En mnar_t un dato se CONSERVA con probabilidad min(1, intensidad / scale), con la intensidad entre 0,05 y 20: con
    scale = 0,1 se pierden en torno al 9 %, todos en la misma época del año."""
    import pygrinder
    np.random.seed(int(rng.integers(2 ** 31)))
    y = series[explicada]
    anios = len(y) / 12
    return _nuevos(y, pygrinder.mnar_t(_como_3d(y), cycle=2 * np.pi * anios, pos=0, scale=0.1).ravel())


def pg_secuencias(rng, series, fechas, explicada):
    """seq_missing: tramos seguidos de 6 meses, hasta quitar en torno a un 10 % de la serie."""
    import pygrinder
    np.random.seed(int(rng.integers(2 ** 31)))
    y = series[explicada]
    return _nuevos(y, pygrinder.seq_missing(_como_3d(y), p=0.1, seq_len=6).ravel())


ESCENARIOS_PYGRINDER = {
    "pg_mcar": (pg_mcar, True, "PyGrinder MCAR: un 10 % de meses al azar"),
    "pg_mar_logistico": (pg_mar_logistico, True, "PyGrinder MAR logístico: un 10 %, según las explicativas"),
    "pg_mnar_valor": (pg_mnar_valor, False, "PyGrinder MNAR por valor: falta el 10 % de valores más altos"),
    "pg_mnar_tiempo": (pg_mnar_tiempo, True, "PyGrinder MNAR por tiempo: faltan más en una época del año"),
    "pg_secuencias": (pg_secuencias, True, "PyGrinder secuencias: tramos de 6 meses, un 10 % en total"),
}
