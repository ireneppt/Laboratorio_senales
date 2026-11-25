# Contraste del Kalman del banco de pruebas (statsmodels, Python) con el de R (imputeTS::na_kalman).
#
# Los dos usan el mismo modelo, el estructural básico: nivel + pendiente que cambian poco a poco + estacionalidad de 12
# meses + ruido, estimado por máxima verosimilitud, con el filtro de Kalman y el suavizado. Cada librería estima los
# parámetros a su manera (punto de partida, optimizador), así que no tienen por qué coincidir al decimal: lo que se
# comprueba es que imputan prácticamente lo mismo y que se equivocan lo mismo.
#
# Uso: en RStudio, Session > Set Working Directory > To Source File Location (o setwd() a benchmark/comprobacion),
# elige el caso y ejecuta el script entero (Source). Genera:
#   <caso>_kalman_comparacion.csv   la tabla mes a mes
#   <caso>_kalman.pdf               los gráficos: a la izquierda R, a la derecha statsmodels
# Antes, genera los CSV con:  python benchmark/exportar_comprobacion.py
# Necesita el paquete imputeTS:  install.packages("imputeTS")

if (!exists("na_kalman")) library(imputeTS)

if (!exists("caso")) caso <- "bloque_6"          # "meses_sueltos", "bloque_6" o "crisis_2008"
if (!exists("carpeta")) carpeta <- getwd()
archivo <- function(sufijo) file.path(carpeta, paste0(caso, sufijo))
if (!file.exists(archivo("_kalman.csv"))) {
  stop("No encuentro ", archivo("_kalman.csv"), ". Pon el directorio de trabajo en benchmark/comprobacion ",
       "y genera los CSV con: python benchmark/exportar_comprobacion.py")
}

datos <- read.csv(archivo("_kalman.csv"))
fechas <- datos$fecha
original <- datos$original
hueco <- is.na(datos$con_huecos)

# ---- 1. El Kalman de R: modelo estructural básico (StructTS "BSM": nivel, pendiente y estacionalidad), suavizado
serie <- ts(datos$con_huecos, start = c(2005, 1), frequency = 12)
r <- as.numeric(na_kalman(serie, model = "StructTS", smooth = TRUE))

# ---- 2. Comparación con statsmodels, en los meses que faltan
comparacion <- data.frame(
  fecha = fechas[hueco], original = original[hueco],
  r = r[hueco], statsmodels = datos$statsmodels[hueco],
  diferencia = r[hueco] - datos$statsmodels[hueco]
)
write.csv(comparacion, archivo("_kalman_comparacion.csv"), row.names = FALSE)

rmse <- function(a) sqrt(mean((a - comparacion$original)^2))
desviacion <- sd(datos$con_huecos, na.rm = TRUE)
cat("\nKalman: R (imputeTS) frente a statsmodels,", caso, "-", sum(hueco), "meses\n")
cat(sprintf("  error (RMSE) de R:            %6.2f   (estandarizado %.3f)\n", rmse(comparacion$r), rmse(comparacion$r) / desviacion))
cat(sprintf("  error (RMSE) de statsmodels:  %6.2f   (estandarizado %.3f)\n", rmse(comparacion$statsmodels),
            rmse(comparacion$statsmodels) / desviacion))
cat(sprintf("  diferencia entre los dos: media %.2f, máxima %.2f puntos (%.1f %% de la desviación de la serie)\n",
            mean(abs(comparacion$diferencia)), max(abs(comparacion$diferencia)),
            100 * max(abs(comparacion$diferencia)) / desviacion))
cat(sprintf("  correlación entre lo que imputan los dos: %.3f\n\n", cor(comparacion$r, comparacion$statsmodels)))
print(format(comparacion, digits = 4), row.names = FALSE)

# ---- 3. Gráficos: a la izquierda R, a la derecha statsmodels
zona <- max(1, min(which(hueco)) - 24):min(length(original), max(which(hueco)) + 24)
dibujar <- function() {
  par(mfrow = c(1, 2), mar = c(3, 3, 3, 1))
  lados <- list("R (imputeTS::na_kalman)" = r, "Python (statsmodels)" = datos$statsmodels)
  limites <- range(c(original[zona], r[hueco & seq_along(r) %in% zona], datos$statsmodels[hueco & seq_along(r) %in% zona]))
  for (titulo in names(lados)) {
    imputado <- lados[[titulo]]
    plot(zona, original[zona], type = "l", col = "grey60", ylim = limites, xaxt = "n", xlab = "", ylab = "",
         main = paste("Kalman -", titulo))
    marcas <- zona[seq(1, length(zona), by = 12)]
    axis(1, at = marcas, labels = fechas[marcas])
    conocido <- zona[!hueco[zona]]
    points(conocido, original[conocido], pch = 16, cex = 0.5)
    x <- which(hueco)
    x <- x[x %in% zona]
    points(x, imputado[x], col = "darkorange3", lwd = 2)
    legend("topleft", c("original", "conocido", "imputado"), col = c("grey60", "black", "darkorange3"),
           lty = c(1, NA, NA), pch = c(NA, 16, 1), bty = "n", cex = 0.7)
  }
}
if (interactive()) dibujar()                      # en RStudio, en la pestaña Plots
pdf(archivo("_kalman.pdf"), width = 11, height = 4)
dibujar()
invisible(dev.off())
cat("\nGuardado:", archivo("_kalman_comparacion.csv"), "y", archivo("_kalman.pdf"), "\n")
