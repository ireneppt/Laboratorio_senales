# Comprobación a mano, en R, de los dos métodos aleatorios de la herramienta: la regresión estocástica y la imputación
# múltiple (MCMC). Complementa a comprobar.m (MATLAB), que comprueba los otros 15.
#
# Como son aleatorios, no se pueden comparar punto a punto (R y Python no sacan los mismos números al azar). Se
# comparan sus DISTRIBUCIONES: 200 imputaciones de cada hueco hechas aquí frente a 200 del programa. Si el programa
# está bien, en cada mes la media y la dispersión tienen que parecerse.
#
# Uso: en RStudio, Session > Set Working Directory > To Source File Location (o setwd() a benchmark/comprobacion),
# elige el caso y ejecuta el script entero (Source). Genera:
#   <caso>_aleatorios_comparacion.csv   la tabla mes a mes
#   <caso>_aleatorios.pdf               los gráficos: a la izquierda R, a la derecha el programa
# Antes, genera los CSV con:  python benchmark/exportar_comprobacion.py
# Necesita el paquete norm:  install.packages("norm")

library(norm)

if (!exists("caso")) caso <- "bloque_6"          # "meses_sueltos", "bloque_6" o "crisis_2008"
if (!exists("carpeta")) carpeta <- getwd()
archivo <- function(sufijo) file.path(carpeta, paste0(caso, sufijo))
if (!file.exists(archivo("_entrada.csv"))) {
  stop("No encuentro ", archivo("_entrada.csv"), ". Pon el directorio de trabajo en benchmark/comprobacion.")
}

M <- 200                                          # imputaciones por método (las mismas que exporta el programa)
ITERACIONES <- 100                                # pasos del MCMC en cada imputación (como el programa)

entrada <- read.csv(archivo("_entrada.csv"))
fechas <- entrada$fecha
original <- entrada$original
y <- entrada$con_huecos                           # NA donde se ha quitado el dato
hueco <- is.na(y)
X <- as.matrix(entrada[, c("produccion_industrial", "paro", "precios_ipca", "confianza_consumidor")])

# ---- 1. Tus imputaciones: una matriz por método, una fila por hueco y una columna por imputación

set.seed(1)

# Regresión estocástica (Handbook OCDE-JRC, 3.3): predicción de la regresión + un ruido N(0, sigma^2), con sigma la
# desviación de los residuos de la regresión con los meses conocidos
datos <- data.frame(y = y, X)
modelo <- lm(y ~ ., data = datos[!hueco, ])
prediccion <- predict(modelo, newdata = datos[hueco, ])
mia <- list()
mia$regresion_estocastica <- sapply(1:M, function(m) prediccion + rnorm(sum(hueco), 0, sigma(modelo)))

# Imputación múltiple con el paquete norm (Schafer, 1997): normal multivariante, MCMC (da.norm) desde la estimación EM;
# cada imputación es una cadena independiente
completa <- cbind(y, X)
s <- prelim.norm(completa)
theta_em <- em.norm(s, showits = FALSE)
rngseed(1)
mia$imputacion_multiple <- sapply(1:M, function(m) {
  theta <- da.norm(s, theta_em, steps = ITERACIONES, showits = FALSE)
  imp.norm(s, theta, completa)[hueco, 1]
})

# ---- 2. Las del programa, con la misma forma

programa_largo <- read.csv(archivo("_programa_aleatorios.csv"))
programa <- lapply(setNames(names(mia), names(mia)), function(metodo) {
  d <- programa_largo[programa_largo$metodo == metodo, ]
  t(sapply(fechas[hueco], function(f) d$valor[d$fecha == f]))
})

# ---- 3. Comparación mes a mes

comparacion <- do.call(rbind, lapply(names(mia), function(metodo) {
  a <- mia[[metodo]]; b <- programa[[metodo]]
  sd_a <- apply(a, 1, sd); sd_b <- apply(b, 1, sd)
  data.frame(
    metodo = metodo, fecha = fechas[hueco], original = original[hueco],
    media_mia = rowMeans(a), media_programa = rowMeans(b),
    sd_mia = sd_a, sd_programa = sd_b,
    # cuántos errores típicos separan las dos medias: por encima de 3-4, sospechoso
    z = (rowMeans(a) - rowMeans(b)) / sqrt(sd_a^2 / ncol(a) + sd_b^2 / ncol(b)),
    razon_sd = sd_b / sd_a                        # programa / R: cerca de 1
  )
}))
write.csv(comparacion, archivo("_aleatorios_comparacion.csv"), row.names = FALSE)

cat("\nResumen (", caso, "):\n", sep = "")
for (metodo in names(mia)) {
  d <- comparacion[comparacion$metodo == metodo, ]
  cat(sprintf("  %-22s  |z| máximo = %.2f   razón de dispersiones (programa/R): media %.2f, de %.2f a %.2f\n",
              metodo, max(abs(d$z)), mean(d$razon_sd), min(d$razon_sd), max(d$razon_sd)))
}
cat("Si |z| no pasa de 3-4 y las razones están cerca de 1, el programa da la misma distribución que R.\n\n")
print(format(comparacion, digits = 4), row.names = FALSE)

# ---- 4. Gráficos: la serie y, en cada hueco, la media de las imputaciones y su intervalo del 95 %

zona <- max(1, min(which(hueco)) - 24):min(length(y), max(which(hueco)) + 24)
dibujar <- function() for (metodo in names(mia)) {
  par(mfrow = c(1, 2), mar = c(3, 3, 3, 1))
  lados <- list("Mía (R)" = mia[[metodo]], "Programa" = programa[[metodo]])
  limites <- range(c(original[zona], unlist(lapply(lados, function(m) apply(m, 1, quantile, c(0.025, 0.975))))))
  for (titulo in names(lados)) {
    m <- lados[[titulo]]
    x <- which(hueco)
    plot(zona, original[zona], type = "l", col = "grey60", ylim = limites, xaxt = "n", xlab = "", ylab = "",
         main = paste(titulo, "-", metodo))
    marcas <- zona[seq(1, length(zona), by = 12)]
    axis(1, at = marcas, labels = fechas[marcas])
    points(zona[!hueco[zona]], y[zona][!hueco[zona]], pch = 16, cex = 0.5)
    arrows(x, apply(m, 1, quantile, 0.025), x, apply(m, 1, quantile, 0.975),
           angle = 90, code = 3, length = 0.02, col = "darkorange")
    points(x, rowMeans(m), col = "darkorange3", lwd = 2)
    legend("topleft", c("original", "conocido", "media de las imputaciones (y su 95 %)"),
           col = c("grey60", "black", "darkorange3"), lty = c(1, NA, NA), pch = c(NA, 16, 1), bty = "n", cex = 0.7)
  }
}
if (interactive()) dibujar()                      # en RStudio, en la pestaña Plots (una página por método: flechas)
pdf(archivo("_aleatorios.pdf"), width = 11, height = 4)
dibujar()
invisible(dev.off())
cat("\nGuardado:", archivo("_aleatorios_comparacion.csv"), "y", archivo("_aleatorios.pdf"), "\n")
