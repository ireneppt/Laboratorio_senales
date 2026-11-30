"""Imputación con el filtro de Kalman: el modelo estructural de series temporales (Harvey, 1989), sin y con explicativas.

La serie se ve como la suma de piezas que no se observan y que cambian poco a poco con el tiempo:

    dato = nivel + estacionalidad [+ efecto de las explicativas] + ruido
    nivel del punto siguiente     = nivel + pendiente + perturbación
    pendiente del punto siguiente = pendiente + perturbación
    estacionalidad                = − (suma de las de los periodo − 1 puntos anteriores) + perturbación

Es el «modelo estructural básico». Se calcula con statsmodels, `UnobservedComponents(level="local linear trend",
seasonal=periodo, exog=explicativas)`, el mismo modelo que `StructTS(type="BSM")` de R (lo que usa
`imputeTS::na_kalman`):

1. Las varianzas de las perturbaciones y del ruido se estiman por máxima verosimilitud con los datos conocidos.
2. Filtro de Kalman, hacia delante: en cada punto predice las piezas a partir del anterior y, si hay dato, las corrige
   con él. Si falta, no corrige: los huecos son parte del cálculo normal.
3. Suavizado, hacia atrás: corrige cada punto con lo que pasó después.

Lo imputado es la estimación suavizada del dato en el hueco; su desviación, la de esa estimación más el ruido
(smoothed_forecasts_error_cov), con la que se da el intervalo del 95 %. Fuera del primer y del último dato conocido
sigue la tendencia y la estacionalidad (no repite el valor más cercano, como las interpolaciones).

Lo decidido aquí y no fijado por el modelo: las explicativas se rellenan por interpolación lineal donde les falta el
dato (el modelo las necesita en todos los puntos).
"""
import warnings

import numpy as np

from ..errores import ErrorDeEntrada
from .simples import _entero


def _rellenar(x):
    conocido = ~np.isnan(x)
    return np.interp(np.arange(len(x)), np.flatnonzero(conocido), x[conocido])


def _kalman(p, parametros, con_explicativas):
    conocidos = ~np.isnan(p.y)
    if not conocidos.any():
        raise ErrorDeEntrada("No queda ningún dato conocido de la variable explicada")
    periodo = (parametros or {}).get("periodo")
    if periodo is not None:
        periodo = _entero(parametros, "periodo", None, 2, max(2, p.n // 2), "El periodo")
    exog = None
    if con_explicativas:
        if p.X.shape[1] == 0:
            raise ErrorDeEntrada("Este método necesita al menos una variable explicativa")
        columnas = [p.X[:, j] for j in range(p.X.shape[1]) if (~np.isnan(p.X[:, j])).sum() >= 2]
        if not columnas:
            raise ErrorDeEntrada("Las explicativas elegidas no tienen datos suficientes")
        exog = np.column_stack([_rellenar(x) for x in columnas])
    piezas = 2 + (periodo - 1 if periodo else 0) + (exog.shape[1] if exog is not None else 0)
    if conocidos.sum() < piezas + 3:
        raise ErrorDeEntrada(f"Este modelo necesita al menos {piezas + 3} datos conocidos de la explicada")

    from statsmodels.tsa.statespace.structural import UnobservedComponents   # solo se carga al usar Kalman
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                     # avisos de convergencia del optimizador
        modelo = UnobservedComponents(p.y, level="local linear trend", seasonal=periodo, exog=exog)
        ajuste = modelo.fit(disp=False, maxiter=300)
    suavizado = ajuste.smoother_results
    estimado = np.asarray(suavizado.smoothed_forecasts[0])
    varianza = np.asarray(suavizado.smoothed_forecasts_error_cov[0, 0])

    completa = p.y.copy()
    completa[p.objetivo] = estimado[p.objetivo]
    desviacion = np.full(p.n, np.nan)
    desviacion[p.objetivo] = np.sqrt(np.maximum(varianza[p.objetivo], 0.0))
    return completa, desviacion


def kalman(p, parametros=None):
    """Kalman con el modelo estructural básico (nivel + pendiente + estacionalidad), solo con la propia serie. El periodo
    es el de la serie; sin periodo, sin estacionalidad (nivel y pendiente)."""
    return _kalman(p, parametros, con_explicativas=False)


def kalman_explicativas(p, parametros=None):
    """Como `kalman`, con las explicativas como regresoras (un coeficiente fijo para cada una)."""
    return _kalman(p, parametros, con_explicativas=True)
