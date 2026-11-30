#!/usr/bin/env bash
# Banco de pruebas ampliado: todas las ejecuciones de una noche, una detrás de otra, por orden de importancia.
# Uso (desde la raíz del proyecto, en Git Bash):   bash benchmark/lanzar_noche.sh [HH:MM]
# Con una hora, espera hasta esa hora para empezar. Cada ejecución guarda lo hecho tarea a tarea: si se corta, se vuelve
# a lanzar el mismo comando y sigue donde se quedó (las ya terminadas se saltan en segundos).
#
# Tiempos medidos con un piloto (8 procesos): herramienta ~0,2 s por caso en anual, ~0,4 s en trimestral y mensual,
# ~3 s en diaria; sklearn_missforest de HyperImpute ~1 s por caso. Total previsto: unas 12 horas.

PY=/c/vb/Scripts/python.exe
C="benchmark/comparar.py --trabajos 8"
R=benchmark/resultados

if [ -n "$1" ]; then
  espera=$(( $(date -d "$1" +%s) - $(date +%s) ))
  [ "$espera" -gt 0 ] && echo "Esperando hasta las $1 ($espera s)" && sleep "$espera"
fi

paso() {   # paso <etiqueta> <argumentos...>
  local etiqueta=$1; shift
  echo "$(date '+%H:%M') empieza $etiqueta"
  $PY $C --etiqueta "$etiqueta" "$@" > "$R/${etiqueta}_salida.txt" 2>&1
  echo "$(date '+%H:%M') termina $etiqueta (código $?)"
}

# 1. Los 19 métodos de la herramienta en todos los conjuntos
paso anual            --conjunto anual            --repeticiones 5  --sin-rivales
paso trimestral_ue    --conjunto trimestral_ue    --repeticiones 10 --sin-rivales
paso mensual_ue       --conjunto mensual_ue       --repeticiones 10 --sin-rivales
paso anual_corta      --conjunto anual_corta      --repeticiones 5  --sin-rivales
paso trimestral_ue_sa --conjunto trimestral_ue_sa --repeticiones 10 --sin-rivales
paso mensual_ue_sa    --conjunto mensual_ue_sa    --repeticiones 10 --sin-rivales
paso diaria           --conjunto diaria           --repeticiones 5  --sin-rivales

# 2. El mejor rival externo (HyperImpute sklearn_missforest), junto con la herramienta, en una muestra de cada conjunto
paso anual_hi         --conjunto anual         --repeticiones 5 --max-series 300 --rivales hyperimpute --modelos sklearn_missforest
paso trimestral_ue_hi --conjunto trimestral_ue --repeticiones 5 --rivales hyperimpute --modelos sklearn_missforest
paso mensual_ue_hi    --conjunto mensual_ue    --repeticiones 5 --rivales hyperimpute --modelos sklearn_missforest
paso diaria_hi        --conjunto diaria        --repeticiones 3 --rivales hyperimpute --modelos sklearn_missforest
echo "$(date '+%H:%M') terminado todo"
