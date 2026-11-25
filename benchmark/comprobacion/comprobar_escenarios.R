# Comprobación por escenarios en R: los mismos huecos que el banco de pruebas (18 series de Eurostat x 14 escenarios),
# imputados con el paquete imputeTS y comparados con la herramienta.
#
# Uso: en RStudio, Session > Set Working Directory > To Source File Location, y Source. Antes, genera los datos con:
#   C:\vb\Scripts\python.exe benchmark/exportar_escenarios.py
# Lee escenarios/entrada.csv, casos.csv y programa.csv y escribe escenarios/r.csv, con una fila por caso y método:
#   caso, metodo, n, rmse_r, rmse_programa, max_dif, sin_r, sin_programa
#
# Métodos (imputeTS):
#   interpolacion   na_interpolation(option = "linear")
#   polinomica      stats::spline(method = "natural") de R base; fuera del primer y del último dato, el valor más
#                   cercano, como hace la herramienta (la spline de R extrapolaría)
#   ultimo_valor    na_locf(option = "locf", na_remaining = "keep")
#   siguiente_valor na_locf(option = "nocb", na_remaining = "keep")
#   media, mediana  na_mean(option = "mean" / "median")
#   kalman          na_kalman(model = "StructTS"): el mismo modelo estructural que la herramienta (que usa statsmodels de
#                   Python); cada librería estima los parámetros a su manera, así que aquí no se espera la misma cifra
#                   al decimal, sino un error parecido.
# Los dos métodos aleatorios (regresión estocástica e imputación múltiple) se comprueban por su distribución en
# comprobar_aleatorios.R.

suppressMessages(library(imputeTS))

if (!exists("carpeta")) carpeta <- file.path(getwd(), "escenarios")
entrada <- read.csv(file.path(carpeta, "entrada.csv"))
casos <- read.csv(file.path(carpeta, "casos.csv"))
programa <- read.csv(file.path(carpeta, "programa.csv"))

rmse <- function(imputado, real) if (any(is.na(imputado))) NA else sqrt(mean((imputado - real)^2))
max_dif <- function(a, b) {
  if (any(is.na(a) != is.na(b))) return(Inf)
  ambos <- !is.na(a) & !is.na(b)
  if (!any(ambos)) return(NA)
  max(abs(a[ambos] - b[ambos]))
}

imputar_r <- function(y, periodo) {
  conocidos <- which(!is.na(y))
  dentro <- seq_along(y) > min(conocidos) & seq_along(y) < max(conocidos)
  lineal <- as.numeric(na_interpolation(y, option = "linear"))
  # spline natural de R base (stats::spline). No se usa na_interpolation(option = "spline"): con una serie que empieza
  # con huecos (el paro de Alemania), imputeTS rellena esos primeros puntos antes de ajustar la spline y la curva cambia
  spline <- stats::spline(conocidos, y[conocidos], xout = seq_along(y), method = "natural")$y
  polinomica <- ifelse(is.na(y), ifelse(dentro, spline, lineal), y)
  serie <- ts(y, frequency = periodo)
  list(
    interpolacion = lineal,
    polinomica = polinomica,
    ultimo_valor = as.numeric(na_locf(y, option = "locf", na_remaining = "keep")),
    siguiente_valor = as.numeric(na_locf(y, option = "nocb", na_remaining = "keep")),
    media = as.numeric(na_mean(y, option = "mean")),
    mediana = as.numeric(na_mean(y, option = "median")),
    kalman = as.numeric(na_kalman(serie, model = "StructTS", smooth = TRUE))
  )
}

por_caso_entrada <- split(entrada, entrada$caso)
por_caso_programa <- split(programa, programa$caso)
filas <- list()
inicio <- Sys.time()
for (c in seq_len(nrow(casos))) {
  caso <- casos$caso[c]
  e <- por_caso_entrada[[as.character(caso)]]
  p <- por_caso_programa[[as.character(caso)]]
  r <- tryCatch(imputar_r(e$con_huecos, casos$periodo[c]), error = function(err) NULL)
  for (m in c("interpolacion", "polinomica", "ultimo_valor", "siguiente_valor", "media", "mediana", "kalman")) {
    suya <- p[[m]]
    tuya <- if (is.null(r)) rep(NA, nrow(p)) else r[[m]][p$t]
    filas[[length(filas) + 1]] <- data.frame(caso = caso, metodo = m, n = nrow(p), rmse_r = rmse(tuya, p$original),
                                             rmse_programa = rmse(suya, p$original), max_dif = max_dif(tuya, suya),
                                             sin_r = sum(is.na(tuya)), sin_programa = sum(is.na(suya)))
  }
  if (c %% 100 == 0) cat(sprintf("%d / %d casos (%.0f s)\n", c, nrow(casos), as.numeric(Sys.time() - inicio, units = "secs")))
}
resultado <- do.call(rbind, filas)
write.csv(resultado, file.path(carpeta, "r.csv"), row.names = FALSE)

cat("\nmétodo             máx |dif|    casos   RMSE medio R   RMSE medio programa\n")
for (m in unique(resultado$metodo)) {
  d <- resultado[resultado$metodo == m, ]
  cat(sprintf("%-16s %11.6f %8d %14.3f %21.3f\n", m, max(d$max_dif, na.rm = TRUE), sum(!is.na(d$max_dif)),
              mean(d$rmse_r, na.rm = TRUE), mean(d$rmse_programa, na.rm = TRUE)))
}
cat("\nGuardado en", file.path(carpeta, "r.csv"), "\n")
