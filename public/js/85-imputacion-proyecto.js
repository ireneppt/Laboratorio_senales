// Imputación: cómo se guarda en un proyecto y cómo se reinicia al abrir otro.
// Al abrir otro proyecto o empezar uno nuevo se olvida lo que era solo de pantalla
function reiniciarExplicada() {
  exp.pila = [];
  exp.rehacer = [];
  exp.vista = null;
  exp.idMostrado = null;
  exp.azar.vista = [];
  exp.azar.abierto = false;
}

// Lo guardado en un proyecto -> estado. "mapa" traduce los id de serie guardados a los de ahora.
function imputacionDesdeGuardada(guardada, mapa) {
  const e = estadoImputacionVacio();
  const ex = guardada && guardada.explicada;
  if (ex && mapa[ex.serieId] !== undefined) {
    e.explicada.serieId = mapa[ex.serieId];
    e.explicada.quitados = (Array.isArray(ex.quitados) ? ex.quitados : [])
      .filter((t) => Array.isArray(t) && t.length === 2 && t.every((v) => Number.isInteger(v) && v >= 0))
      .map(([a, b]) => [Math.min(a, b), Math.max(a, b)]);
  }
  // la variable dummy (pestaña 2): solo si sigue siendo una dummy del proyecto
  const idDummy = guardada && guardada.dummy ? mapa[guardada.dummy.serieId] : undefined;
  if (idDummy !== undefined && series.some((x) => x.id === idDummy && esDummy(x))) e.dummy.serieId = idDummy;
  if (guardada && guardada.dummy && ["explicativa", "separar"].includes(guardada.dummy.modo)) e.dummy.modo = guardada.dummy.modo;
  const nuevas = (guardada && Array.isArray(guardada.explicativas) ? guardada.explicativas : []).map((id) => mapa[id]);
  e.explicativas = [...new Set(nuevas.filter((id) => id !== undefined && id !== e.explicada.serieId))];
  // métodos de imputación elegidos y sus parámetros (solo los que existen)
  // combinaciones de la ventana multivariante: { id, explicativas } (explicativas null = todas las elegidas)
  // (una lista vacía es que se empezó de cero: se respeta)
  const guardadas = guardada && Array.isArray(guardada.combinaciones) ? guardada.combinaciones : [{ id: 1, explicativas: guardada ? guardada.multivariante : null }];
  const usados = new Set();
  e.combinaciones = [];
  for (const c of guardadas.slice(0, 20)) {
    const id = Number.isInteger(c && c.id) && c.id > 0 && !usados.has(c.id) ? c.id : Math.max(0, ...usados) + 1;
    usados.add(id);
    const lista = Array.isArray(c && c.explicativas) ? [...new Set(c.explicativas.map((x) => mapa[x]).filter((x) => x !== undefined && e.explicativas.includes(x)))] : [];
    e.combinaciones.push({ id, explicativas: lista.length >= 2 && lista.length < e.explicativas.length ? lista : null });
  }
  // métodos elegidos en cada ventana ("sin", "solo:<serie>" y "multi:<combinación>"): solo los que existen y valen para esa ventana
  const guardados = guardada && guardada.metodos && !Array.isArray(guardada.metodos) && typeof guardada.metodos === "object" ? guardada.metodos : {};
  for (const [clave, lista] of Object.entries(guardados)) {
    const esSolo = clave.startsWith("solo:");
    const idSolo = esSolo ? mapa[Number(clave.slice(5))] : undefined;
    const idCombinacion = clave === "multi" ? (e.combinaciones[0] || {}).id : clave.startsWith("multi:") ? Number(clave.slice(6)) : undefined;   // "multi" a secas es el formato anterior
    const esMulti = idCombinacion !== undefined && e.combinaciones.some((c) => c.id === idCombinacion);
    const existe = clave === "sin" || esMulti || (esSolo && idSolo !== undefined && e.explicativas.includes(idSolo));
    if (!existe || !Array.isArray(lista)) continue;
    const ids = METODOS_IMPUTACION.filter((m) => m.explicativas === (clave !== "sin") && lista.includes(m.id)).map((m) => m.id);
    if (ids.length) e.metodos[esSolo ? `solo:${idSolo}` : esMulti ? `multi:${idCombinacion}` : clave] = ids;
  }
  // la elección de la pestaña Selección ("método@ventana"): solo si el método y la ventana siguen existiendo
  const clave = guardada && guardada.seleccion && typeof guardada.seleccion.clave === "string" ? guardada.seleccion.clave : "";
  const [metodoElegido, ventanaElegida] = clave.split("@");
  const metodoValido = METODOS_IMPUTACION.find((m) => m.id === metodoElegido);
  if (metodoValido && ventanaElegida) {
    const solo = /^solo:(\d+)$/.exec(ventanaElegida);
    const multi = /^multi:(\d+)$/.exec(ventanaElegida);
    const idSolo = solo ? mapa[Number(solo[1])] : undefined;
    const ventanaValida = metodoValido.explicativas === (ventanaElegida !== "sin") && (ventanaElegida === "sin"
      || (multi && e.combinaciones.some((c) => c.id === Number(multi[1])))
      || (solo && idSolo !== undefined && e.explicativas.includes(idSolo)));
    if (ventanaValida) e.seleccion = { clave: `${metodoElegido}@${solo ? `solo:${idSolo}` : ventanaElegida}` };
  }
  // parámetros de métodos (los de hot deck y serie donante, que ya no existen, se descartan)
  const p = (guardada && guardada.parametros) || {};
  e.parametros = PARAMETROS_IMPUTACION_INICIALES();
  for (const clave of ["k_movil", "k_movil_atras", "k_movil_pond", "k_movil_pond_atras"]) if (Number.isInteger(p[clave]) && p[clave] >= 1) e.parametros[clave] = p[clave];
  if (typeof p.quitar_tendencia === "boolean") e.parametros.quitar_tendencia = p.quitar_tendencia;
  const entero = (v, minimo, maximo) => Number.isInteger(v) && v >= minimo && v <= maximo;
  if (entero(p.re_semilla, 0, 1000000)) e.parametros.re_semilla = p.re_semilla;
  if (entero(p.mi_n, 2, 50)) e.parametros.mi_n = p.mi_n;
  if (entero(p.mi_iteraciones, 10, 500)) e.parametros.mi_iteraciones = p.mi_iteraciones;
  if (entero(p.mi_semilla, 0, 1000000)) e.parametros.mi_semilla = p.mi_semilla;
  if (["media", "mediana"].includes(p.mi_combinar)) e.parametros.mi_combinar = p.mi_combinar;
  // proyectos de panel: qué se imputa (una serie o una variable en todas las unidades), las reglas de las explicativas
  // de cada unidad, los métodos y la elección de la Selección
  const gp = guardada && guardada.panel;
  if (gp && typeof gp === "object") {
    const r = gp.reglas || {};
    const enteros = (lista) => (Array.isArray(lista) ? lista.filter(Number.isInteger) : []);
    e.panel = {
      modo: gp.modo === "variable" ? "variable" : "serie",
      reglas: {
        generales: enteros(r.generales).map((id) => mapa[id]).filter((id) => id !== undefined),
        porUnidad: Object.fromEntries(Object.entries(r.porUnidad && typeof r.porUnidad === "object" ? r.porUnidad : {})
          .map(([u, ids]) => [u, enteros(ids).map((id) => mapa[id]).filter((id) => id !== undefined)])),
      },
      metodos: (Array.isArray(gp.metodos) ? gp.metodos : []).filter((id) => METODOS_IMPUTACION.some((m) => m.id === id)),
      seleccion: METODOS_IMPUTACION.some((m) => m.id === gp.seleccion) ? gp.seleccion : null,
      porUnidad: Object.fromEntries(Object.entries(gp.porUnidad && typeof gp.porUnidad === "object" ? gp.porUnidad : {}).filter(([, m]) => METODOS_IMPUTACION.some((x) => x.id === m))),
    };
  }
  return e;
}
