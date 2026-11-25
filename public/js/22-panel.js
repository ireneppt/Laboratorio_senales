// Proyectos de panel: las mismas variables para varias unidades (países, regiones…).
// ---------- Panel ----------
// Un proyecto puede ser de series sueltas (panel = null) o un panel. En un panel, cada serie numérica es de una unidad
// (s.unidad: España, Alemania…) o general, común a todas (s.unidad = null). Además, una serie de una unidad se puede
// emparejar con las de otras unidades como «la misma variable» (s.variable: el PIB de España y el de Alemania); una
// serie sin variable (null) no está emparejada con ninguna. Las series emparejadas comparten nombre.
// Las dummy son de momento siempre generales y no se emparejan.
// Las series siguen siendo series normales: la gráfica, la imputación y la descarga las tratan igual que antes.
// La fase Series las enseña agrupadas en bloques: «General» y uno por unidad.

let panel = null;          // { nombreUnidad, unidades: [{ id, nombre }], variables: [{ id, nombre }], contador }
let panelDestino = null;   // la unidad del bloque cuyo «+» se ha pulsado (null = General): ahí va la serie nueva

const NOMBRE_UNIDAD_INICIAL = "País";
const MAX_UNIDADES = 60;
const unidadDe = (s) => (panel && s.unidad != null ? panel.unidades.find((u) => u.id === s.unidad) || null : null);
const variableDe = (s) => (panel && s.variable != null ? panel.variables.find((v) => v.id === s.variable) || null : null);
const nombreVariable = (s) => { const v = variableDe(s); return v ? v.nombre : s.nombre; };
// «PIB · España»; las generales, solo su nombre
function nombreEnPanel(s) {
  const nombre = s.nombre.trim() || "Serie " + s.id;
  const u = unidadDe(s);
  return u ? `${nombre} · ${u.nombre}` : nombre;
}
const esDelPanel = (s) => Boolean(panel) && !esDummy(s);
const nombreUnidadMinuscula = () => (panel ? panel.nombreUnidad.toLowerCase() : "unidad");
const esVistaVariable = (v) => typeof v === "string" && v.startsWith("var:");
const emparejadas = (s) => (s.variable != null ? series.filter((x) => x.variable === s.variable) : [s]);

// Las series emparejadas comparten nombre: el que se escriba en una pasa a todas
function sincronizarNombrePanel(s) {
  const v = variableDe(s);
  if (!v) return;
  const nuevo = s.nombre.trim();
  if (nuevo && nuevo !== v.nombre) v.nombre = nuevo.slice(0, 40);
  for (const x of series) if (x.variable === v.id) x.nombre = v.nombre;
}

// Una serie recién creada en la fase Series va al bloque cuyo «+» se pulsó, sin emparejar
function anadirAlPanel(s) {
  if (!esDelPanel(s)) return;
  s.unidad = panelDestino != null && panel.unidades.some((u) => u.id === panelDestino) ? panelDestino : null;
  s.variable = null;
}

// Lo que se quita al cerrar una serie: solo ella
const seriesAlQuitar = (s) => [s];
// Las variables que se han quedado sin ninguna serie (o con una sola: ya no empareja nada) desaparecen
function limpiarVariablesPanel() {
  if (!panel) return;
  for (const v of panel.variables) {
    const suyas = series.filter((s) => s.variable === v.id);
    if (suyas.length === 1) suyas[0].variable = null;
  }
  panel.variables = panel.variables.filter((v) => series.some((s) => s.variable === v.id));
}

// Agrupa una lista de series por bloque del panel: [{ titulo, id (null = General, o la unidad), series }], en el
// orden General y luego las unidades, sin los bloques vacíos. Sin panel, un solo grupo sin título.
function gruposDePanel(lista) {
  if (!panel) return [{ titulo: null, id: undefined, series: lista }];
  return [{ titulo: "General", id: null }, ...panel.unidades.map((u) => ({ titulo: u.nombre, id: u.id }))]
    .map((g) => ({ ...g, series: lista.filter((s) => (s.unidad ?? null) === g.id) }))
    .filter((g) => g.series.length);
}

// ---------- La fase Series: bloques por unidad ----------
const panelUI = {
  tipoTexto: document.getElementById("tipo-texto"),
  tipoBoton: document.getElementById("tipo-boton"),
  campos: document.getElementById("panel-campos"),
  unidad: document.getElementById("serie-unidad"),
  variable: document.getElementById("serie-variable"),
  variableAyuda: document.getElementById("serie-variable-ayuda"),
  copiar: document.getElementById("panel-copiar"),
};

function renderPanelBarra() {
  if (!panel) {
    panelUI.tipoTexto.textContent = "Series sueltas";
    panelUI.tipoBoton.textContent = "Pasar a panel";
  } else {
    const n = panel.unidades.length;
    panelUI.tipoTexto.textContent = `Panel · ${n} ${n === 1 ? nombreUnidadMinuscula() : "unidades"}`;
    panelUI.tipoBoton.textContent = "Ajustes del panel";
  }
  pintarCamposPanel();
}

// Bloques plegados (solo de pantalla, no van en el proyecto): "general" o el id de la unidad
const bloquesPlegados = new Set();
const claveBloque = (id) => (id === null ? "general" : String(id));

// Las pestañas de las series numéricas de un panel, en bloques desplegables: General y cada unidad, cada uno con su «+»
function renderBloquesPanel(cont) {
  const grupos = [{ id: null, nombre: "General" }, ...panel.unidades];
  for (const g of grupos) {
    const suyas = seriesEnVista().filter((x) => (x.unidad ?? null) === g.id);
    const plegado = bloquesPlegados.has(claveBloque(g.id));
    const bloque = document.createElement("div");
    bloque.className = "bloque-unidad" + (plegado ? " plegado" : "");
    const cab = document.createElement("div");
    cab.className = "bloque-cab";
    const titulo = document.createElement("button");
    titulo.type = "button";
    titulo.className = "bloque-titulo";
    titulo.dataset.accion = "unidad-plegar";
    titulo.dataset.unidad = g.id === null ? "" : g.id;
    titulo.setAttribute("aria-expanded", !plegado);
    titulo.title = (plegado ? "Desplegar" : "Plegar") + (g.id === null ? " (series comunes a todas las unidades)" : "");
    const nombre = document.createElement("span");
    nombre.textContent = g.nombre;
    const cuenta = document.createElement("span");
    cuenta.className = "bloque-n";
    cuenta.textContent = suyas.length;
    titulo.append(nombre, cuenta);
    cab.append(titulo);
    if (g.id !== null) {
      const lapiz = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>';
      for (const [accion, icono, etiqueta] of [["unidad-renombrar", lapiz, `Cambiar el nombre de ${g.nombre}`], ["unidad-quitar", "×", `Quitar ${g.nombre} y sus series`]]) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "bloque-accion";
        b.dataset.accion = accion;
        b.dataset.unidad = g.id;
        b.title = etiqueta;
        b.setAttribute("aria-label", etiqueta);
        b.innerHTML = icono;
        if (accion === "unidad-quitar" && panel.unidades.length < 2) b.disabled = true;
        cab.append(b);
      }
    }
    const fila = document.createElement("div");
    fila.className = "pestanas bloque-pestanas";
    fila.hidden = plegado;
    for (const s of suyas) fila.append(pestanaSerie(s));
    fila.append(botonNuevaSerie(false, g.id));
    bloque.append(cab, fila);
    cont.append(bloque);
  }
  const anadir = document.createElement("button");
  anadir.type = "button";
  anadir.className = "anadir-unidad";
  anadir.dataset.accion = "unidad-anadir";
  anadir.textContent = `+ Añadir ${nombreUnidadMinuscula()}`;
  anadir.disabled = panel.unidades.length >= MAX_UNIDADES;
  cont.append(anadir);
}

function accionUnidad(boton) {
  const accion = boton.dataset.accion;
  if (accion === "unidad-anadir") return anadirUnidad();
  if (accion === "unidad-plegar") {
    const clave = boton.dataset.unidad === "" ? "general" : boton.dataset.unidad;
    if (bloquesPlegados.has(clave)) bloquesPlegados.delete(clave); else bloquesPlegados.add(clave);
    renderPestanasPanel();
    return;
  }
  const u = panel.unidades.find((x) => x.id === Number(boton.dataset.unidad));
  if (!u) return;
  if (accion === "unidad-renombrar") renombrarUnidad(u);
  else if (accion === "unidad-quitar") quitarUnidad(u);
}

function anadirUnidad() {
  if (panel.unidades.length >= MAX_UNIDADES) return;
  const nombre = prompt(`Nombre de la nueva ${nombreUnidadMinuscula()}:`, "");
  if (nombre === null || !nombre.trim()) return;
  panel.unidades.push({ id: ++panel.contador, nombre: nombre.trim().slice(0, 30) });
  renderPestanas();
  programarEstadoProyecto();
}

function renombrarUnidad(u) {
  const nombre = prompt(`Nuevo nombre de «${u.nombre}»:`, u.nombre);
  if (nombre === null || !nombre.trim()) return;
  u.nombre = nombre.trim().slice(0, 30);
  renderPestanas();
  pintar();
  programarEstadoProyecto();
}

function quitarUnidad(u) {
  if (panel.unidades.length < 2) return;
  const suyas = series.filter((s) => s.unidad === u.id);
  if (suyas.length && !seriesNumericas().some((s) => !suyas.includes(s))) { aviso("No se puede quitar: siempre tiene que quedar alguna serie.", true); return; }
  if (!confirm(suyas.length ? `¿Quitar «${u.nombre}» y sus ${suyas.length} ${suyas.length === 1 ? "serie" : "series"}? No se puede deshacer.` : `¿Quitar «${u.nombre}»?`)) return;
  for (const s of suyas) olvidarEnImputacion(s);
  panel.unidades = panel.unidades.filter((x) => x !== u);
  if (suyas.length) quitarSeries(suyas);
  else renderPestanas();
  programarEstadoProyecto();
}

// ----- Unidad y variable de la serie que se edita (en el bloque «Serie» del panel) -----
function pintarCamposPanel() {
  const s = activa;
  const visible = Boolean(panel) && s && esDelPanel(s) && !form.hidden;
  panelUI.campos.hidden = !visible;
  panelUI.copiar.hidden = true;
  if (!visible) return;
  panelUI.unidad.replaceChildren(new Option("General (común a todas)", ""), ...panel.unidades.map((u) => new Option(u.nombre, u.id)));
  panelUI.unidad.value = s.unidad == null ? "" : String(s.unidad);
  const general = s.unidad == null;
  panelUI.variable.disabled = general;
  const ocupadas = new Set(series.filter((x) => x !== s && x.unidad === s.unidad && x.unidad != null).map((x) => x.variable).filter((v) => v != null));
  const opciones = [new Option("— Ninguna (solo esta serie)", "")];
  for (const v of panel.variables) {
    const o = new Option(ocupadas.has(v.id) ? `${v.nombre} (ya está en esta ${nombreUnidadMinuscula()})` : v.nombre, v.id);
    o.disabled = ocupadas.has(v.id);
    opciones.push(o);
  }
  // una serie sin emparejar puede empezar una variable con su nombre (si no hay ya una que se llame igual)
  if (s.variable == null && !panel.variables.some((v) => v.nombre === s.nombre.trim())) opciones.push(new Option(`+ Nueva variable: «${s.nombre.trim() || "Serie " + s.id}»`, "nueva"));
  panelUI.variable.replaceChildren(...opciones);
  panelUI.variable.value = s.variable == null ? "" : String(s.variable);
  const otras = emparejadas(s).filter((x) => x !== s);
  panelUI.variableAyuda.textContent = general ? "Las series generales no se emparejan."
    : otras.length ? `La misma variable en: ${otras.map((x) => (unidadDe(x) ? unidadDe(x).nombre : "General")).join(", ")}.` : "";
  // copiar la configuración de una serie generada a las de su misma variable
  const copiables = otras.filter((x) => !esManual(x));
  if (!esManual(s) && copiables.length) {
    panelUI.copiar.hidden = false;
    panelUI.copiar.textContent = `Copiar la configuración a ${copiables.length === 1 ? "la otra unidad" : `las otras ${copiables.length}`}`;
    panelUI.copiar.title = `A «${nombreVariable(s)}» de ${otras.map((x) => (unidadDe(x) ? unidadDe(x).nombre : "General")).join(", ")}`;
  }
}

// los cambios de estos campos no son de la configuración de la serie: no disparan una petición a la API
panelUI.campos.addEventListener("input", (e) => e.stopPropagation());
panelUI.unidad.addEventListener("change", () => {
  const s = activa;
  guardarActiva();
  s.unidad = panelUI.unidad.value === "" ? null : Number(panelUI.unidad.value);
  // a General no va emparejada, ni a una unidad que ya tiene esa variable
  if (s.unidad == null || series.some((x) => x !== s && x.unidad === s.unidad && x.variable != null && x.variable === s.variable)) s.variable = null;
  limpiarVariablesPanel();
  renderPestanas();
  pintar();
  programarEstadoProyecto();
});
panelUI.variable.addEventListener("change", () => {
  const s = activa;
  guardarActiva();
  const valor = panelUI.variable.value;
  if (valor === "") s.variable = null;
  else if (valor === "nueva") {
    const v = { id: ++panel.contador, nombre: (s.nombre.trim() || "Serie " + s.id).slice(0, 40) };
    panel.variables.push(v);
    s.variable = v.id;
  } else {
    s.variable = Number(valor);
    s.nombre = variableDe(s).nombre;                 // las emparejadas comparten nombre
    form.elements.nombre.value = s.nombre;
  }
  if (valor !== "nueva") limpiarVariablesPanel();
  renderPestanas();
  pintar();
  programarEstadoProyecto();
});

panelUI.copiar.addEventListener("click", () => {
  guardarActiva();
  const otras = emparejadas(activa).filter((s) => s !== activa && !esManual(s));
  if (!confirm(`¿Copiar la configuración de «${nombreDe(activa)}» a ${otras.length === 1 ? "la otra unidad" : `las otras ${otras.length} unidades`}? Cada una conserva sus semillas, así que su ruido sigue siendo distinto.`)) return;
  for (const s of otras) {
    const propias = { semilla_ruido: s.estado.semilla_ruido, semilla_anomalias: s.estado.semilla_anomalias };
    const ciclos = s.estado.ciclos;
    s.estado = { ...structuredClone(activa.estado), ...propias };
    s.estado.ciclos = s.estado.ciclos.map((c, i) => ({ ...c, semilla: ciclos[i] ? ciclos[i].semilla : String(nuevaSemilla()) }));
    s.datos = null;
  }
  programarEstadoProyecto();
  aviso(`Configuración copiada a ${otras.length} ${otras.length === 1 ? "unidad" : "unidades"}.`);
});

// ---------- Crear un panel: diálogos ----------
const dlgTipo = document.getElementById("dialogo-tipo");
const dlgPanel = document.getElementById("dialogo-panel");
const pd = {
  nombreUnidad: document.getElementById("pd-nombre-unidad"),
  unidades: document.getElementById("pd-unidades"),
  unidadesCampo: document.getElementById("pd-unidades-campo"),
  modos: document.getElementById("pd-modos"),
  crearCaja: document.getElementById("pd-crear-caja"),
  ajustesCaja: document.getElementById("pd-ajustes-caja"),
  error: document.getElementById("pd-error"),
  crear: document.getElementById("pd-crear"),
  formato: document.getElementById("pd-formato"),
  archivo: document.getElementById("pd-archivo"),
  columnas: document.getElementById("pd-columnas"),
  resumen: document.getElementById("pd-resumen"),
  tabla: null,          // el archivo leído: { cabecera, filas, nombre }
  modo: "generar",
};
for (const dlg of [dlgTipo, dlgPanel]) dlg.addEventListener("click", (e) => { if (e.target.closest("[data-cerrar]")) dlg.close(); });

// «Nuevo proyecto»: primero, qué tipo
dlgTipo.addEventListener("click", (e) => {
  const boton = e.target.closest("button[data-tipo]");
  if (!boton) return;
  dlgTipo.close();
  proyectoNuevo();
  if (boton.dataset.tipo === "panel") abrirDialogoPanel();
});

function abrirDialogoPanel() {
  pd.error.textContent = "";
  pd.nombreUnidad.value = panel ? panel.nombreUnidad : NOMBRE_UNIDAD_INICIAL;
  pd.crearCaja.hidden = Boolean(panel);
  pd.ajustesCaja.hidden = !panel;
  document.getElementById("pd-titulo").textContent = panel ? "Ajustes del panel" : "Crear un panel";
  elegirModoPanel(pd.modo);
  dlgPanel.showModal();
}
panelUI.tipoBoton.addEventListener("click", abrirDialogoPanel);

function elegirModoPanel(modo) {
  pd.modo = modo;
  for (const b of pd.modos.querySelectorAll("button[data-pd]")) b.classList.toggle("activa", b.dataset.pd === modo);
  for (const s of dlgPanel.querySelectorAll("[data-pd-panel]")) s.hidden = s.dataset.pdPanel !== modo;
  pd.unidadesCampo.hidden = modo === "importar";          // al importar, las unidades salen del archivo
  pd.crear.textContent = modo === "convertir" ? "Pasar a panel" : "Crear el panel";
  pd.error.textContent = "";
  if (modo === "importar") pintarColumnasPanel();
}
pd.modos.addEventListener("click", (e) => { const b = e.target.closest("button[data-pd]"); if (b) elegirModoPanel(b.dataset.pd); });

// Los nombres de las unidades, uno por línea (sin repetir)
function nombresDeUnidades(minimo) {
  const nombres = [...new Set(pd.unidades.value.split("\n").map((x) => x.trim().slice(0, 30)).filter(Boolean))];
  if (nombres.length < minimo) throw new Error(minimo === 1 ? "Escribe el nombre de al menos una unidad." : `Escribe el nombre de al menos ${minimo} unidades, una por línea.`);
  if (nombres.length > MAX_UNIDADES) throw new Error(`Como mucho ${MAX_UNIDADES} unidades.`);
  return nombres;
}

// Ajustes de un panel que ya existe: el nombre de las unidades, o volver a series sueltas
document.getElementById("pd-guardar-nombre").addEventListener("click", () => {
  panel.nombreUnidad = pd.nombreUnidad.value.trim().slice(0, 20) || NOMBRE_UNIDAD_INICIAL;
  dlgPanel.close();
  renderPestanas();
  programarEstadoProyecto();
});
document.getElementById("pd-salir").addEventListener("click", () => {
  if (!confirm("¿Volver a series sueltas? Las series se conservan, cada una con el nombre «serie · unidad».")) return;
  guardarActiva();
  for (const s of series) {
    if (esDelPanel(s)) s.nombre = nombreEnPanel(s).slice(0, 60);
    delete s.variable;
    delete s.unidad;
  }
  panel = null;
  dlgPanel.close();
  aplicarSerie(activa);
  renderPestanas();
  repintar();
  programarEstadoProyecto();
});

pd.crear.addEventListener("click", () => {
  pd.error.textContent = "";
  const nombreUnidad = pd.nombreUnidad.value.trim().slice(0, 20) || NOMBRE_UNIDAD_INICIAL;
  try {
    if (pd.modo === "generar") crearPanelDePrueba(nombreUnidad);
    else if (pd.modo === "importar") crearPanelImportado(nombreUnidad);
    else convertirEnPanel(nombreUnidad);
    dlgPanel.close();
  } catch (err) {
    pd.error.textContent = err.message;
  }
});

// Deja en pantalla un panel nuevo con estas series (las dummy que hubiera se conservan)
function montarPanel(nuevoPanel, nuevas) {
  guardarActiva();
  const dummies = series.filter(esDummy);
  imputacion = estadoImputacionVacio();                  // las series de antes desaparecen: la imputación empieza de cero
  reiniciarExplicada();
  panel = nuevoPanel;
  series = [...nuevas, ...dummies];
  claseSeries = "numerica";
  ultimaDeClase.numerica = ultimaDeClase.dummy = null;
  activa = seriesNumericas()[0];
  vista = activa.id;
  aplicarSerie(activa);
  renderPestanas();
  repintar();
  programarEstadoProyecto();
}

// ----- Generar un panel de prueba -----
// Con las unidades que se escriban, cada una con un «Indicador» (la misma variable en todas) con los valores por
// defecto de una serie nueva (500 puntos, nivel 100), con tendencia, estacionalidad y ruido; el nivel de cada unidad
// varía hasta un 30 % para que no salgan iguales, y cada una tiene su propio ruido. Lo demás se cambia en Series.
const DIFERENCIA_ENTRE_UNIDADES = 0.3;
function crearPanelDePrueba(nombreUnidad) {
  const nombres = nombresDeUnidades(2);
  const nuevo = { nombreUnidad, unidades: [], variables: [], contador: 0 };
  const indicador = { id: ++nuevo.contador, nombre: "Indicador" };
  nuevo.variables.push(indicador);
  const viejas = series;
  series = [];                                  // para que los colores (slots) empiecen de cero
  const nuevas = [];
  let color = null;
  for (const nombre of nombres) {
    const u = { id: ++nuevo.contador, nombre };
    nuevo.unidades.push(u);
    const s = nuevaSerie();
    series.push(s);
    const nivel = Math.round(Number(s.estado.nivel_base) * (1 + DIFERENCIA_ENTRE_UNIDADES * (2 * Math.random() - 1)));
    Object.assign(s.estado, { nivel_base: String(nivel), tendencia_activa: true, estacionalidad_activa: true, ruido_activo: true });
    Object.assign(s, { nombre: indicador.nombre, variable: indicador.id, unidad: u.id, color: color ?? s.color });
    color = color ?? s.color;
    nuevas.push(s);
  }
  series = viejas;
  montarPanel(nuevo, nuevas);
}

// ----- Importar un archivo -----
// Lee la tabla con sus textos (la unidad y el tiempo suelen ser texto): { cabecera, filas }
function tablaCruda(texto) {
  const lineas = texto.replace(/\r/g, "").split("\n").filter((l) => l.trim() !== "");
  if (lineas.length < 2) throw new Error("El archivo necesita una fila de títulos y al menos una de datos.");
  const hayTab = lineas.some((l) => l.includes("\t")), hayPuntoComa = lineas.some((l) => l.includes(";"));
  const sep = hayTab ? "\t" : hayPuntoComa ? ";" : ",";
  const partir = (l) => l.split(sep).map((t) => t.trim().replace(/^"(.*)"$/, "$1"));
  const cabecera = partir(lineas[0]).map((t, k) => t || `Columna ${k + 1}`);
  const filas = lineas.slice(1).map(partir);
  return { cabecera, filas, comaDecimal: sep !== "," };
}
const numeroCelda = (t, comaDecimal) => {
  if (t === undefined || t === "") return null;
  const v = Number(comaDecimal ? t.replace(",", ".") : t);
  return Number.isFinite(v) ? v : NaN;
};
// ¿Es numérica la columna? (la mayoría de sus celdas con algo son números)
function columnaNumerica(tabla, k) {
  const celdas = tabla.filas.map((f) => numeroCelda(f[k], tabla.comaDecimal)).filter((v) => v !== null);
  return celdas.length > 0 && celdas.filter((v) => !Number.isNaN(v)).length >= 0.8 * celdas.length;
}

// ¿Parece la columna del tiempo? Por su nombre (año, fecha, periodo…) o, si no, por ser enteros que parecen años
const NOMBRES_TIEMPO = /^(a[ñn]o|anio|anyo|year|yr|fecha|date|tiempo|time|periodo|period|mes|month|trimestre|quarter|semana|week|dia|día|day|t)$/i;
function columnaDeTiempo(t, excluida = -1) {
  const porNombre = t.cabecera.findIndex((c, k) => k !== excluida && NOMBRES_TIEMPO.test(c.trim()));
  if (porNombre >= 0) return porNombre;
  return t.cabecera.findIndex((_, k) => {
    if (k === excluida) return false;
    const v = t.filas.map((f) => numeroCelda(f[k], t.comaDecimal)).filter((x) => x !== null);
    return v.length > 0 && v.every((x) => Number.isInteger(x) && x >= 1800 && x <= 2200);
  });
}

pd.archivo.addEventListener("change", async (e) => {
  const archivo = e.target.files[0];
  e.target.value = "";
  if (!archivo) return;
  try {
    let texto;
    if (/\.xlsx?$/i.test(archivo.name)) {
      await cargarXLSX();
      const libro = XLSX.read(await archivo.arrayBuffer(), { type: "array" });
      texto = XLSX.utils.sheet_to_json(libro.Sheets[libro.SheetNames[0]], { header: 1, raw: true, defval: "" }).map((f) => f.map(String).join("\t")).join("\n");
    } else {
      texto = await archivo.text();
    }
    pd.tabla = { ...tablaCruda(texto), nombre: archivo.name.replace(/\.[^.]+$/, "") };
    pd.error.textContent = "";
  } catch (err) {
    pd.tabla = null;
    pd.error.textContent = err.message || "No se pudo leer el archivo.";
  }
  pintarColumnasPanel();
});
pd.formato.addEventListener("change", pintarColumnasPanel);
pd.columnas.addEventListener("change", (e) => {
  if (pd.formato.value === "largo" && (e.target.id === "pd-col-tiempo" || e.target.id === "pd-col-unidad")) {
    const excluidas = [document.getElementById("pd-col-unidad").value, document.getElementById("pd-col-tiempo").value];
    for (const c of pd.columnas.querySelectorAll(".pd-variables input")) {
      const fuera = excluidas.includes(c.dataset.col);
      c.disabled = fuera;
      if (fuera) c.checked = false;
    }
  }
  pd.resumen.textContent = resumenImportacion();
});

// Los selectores de columnas, según el formato
function pintarColumnasPanel() {
  const t = pd.tabla;
  pd.columnas.replaceChildren();
  if (!t) { pd.resumen.textContent = ""; return; }
  const opciones = (conOrden) => [...(conOrden ? [new Option("— el orden de las filas", "")] : []), ...t.cabecera.map((c, k) => new Option(c, k))];
  const campo = (texto, select) => { const l = document.createElement("label"); l.append(texto, select); pd.columnas.append(l); return select; };
  const numericas = t.cabecera.map((_, k) => columnaNumerica(t, k));
  if (pd.formato.value === "largo") {
    const unidad = campo("Columna con la unidad", document.createElement("select"));
    unidad.id = "pd-col-unidad";
    unidad.append(...opciones(false));
    unidad.value = String(Math.max(0, numericas.indexOf(false)));
    const tiempo = campo("Columna con el tiempo (año, mes…)", document.createElement("select"));
    tiempo.id = "pd-col-tiempo";
    tiempo.append(...opciones(true));
    const candidata = columnaDeTiempo(t, Number(unidad.value));
    tiempo.value = candidata >= 0 ? String(candidata) : "";
    const caja = document.createElement("fieldset");
    caja.className = "pd-variables";
    caja.innerHTML = "<legend>Variables</legend>";
    t.cabecera.forEach((c, k) => {
      if (!numericas[k]) return;
      const l = document.createElement("label");
      l.className = "toggle opcion";
      const casilla = document.createElement("input");
      casilla.type = "checkbox";
      casilla.className = "alea";
      casilla.dataset.col = k;
      casilla.checked = String(k) !== tiempo.value && String(k) !== unidad.value;
      casilla.disabled = !casilla.checked;
      l.append(casilla, " " + c);
      caja.append(l);
    });
    pd.columnas.append(caja);
  } else {
    const tiempo = campo("Columna con el tiempo (año, mes…)", document.createElement("select"));
    tiempo.id = "pd-col-tiempo";
    tiempo.append(...opciones(true));
    const candidata = columnaDeTiempo(t);
    const primera = numericas.indexOf(false);
    tiempo.value = candidata >= 0 ? String(candidata) : primera >= 0 ? String(primera) : "";
    const nombre = campo("Nombre de la variable", document.createElement("input"));
    nombre.id = "pd-nombre-variable";
    nombre.maxLength = 40;
    nombre.value = t.nombre.slice(0, 40);
  }
  pd.resumen.textContent = resumenImportacion();
}

// Del archivo a { unidades: [nombre], variables: [{ nombre, valores: {unidad: [..]}, general }], puntos, tiempos }
function leerPanelDelArchivo() {
  const t = pd.tabla;
  if (!t) throw new Error("Elige un archivo.");
  const colTiempo = document.getElementById("pd-col-tiempo").value;
  const ordenar = (tiempos) => {
    const lista = [...tiempos];
    const numeros = lista.every((x) => Number.isFinite(Number(x)));
    return lista.sort((a, b) => (numeros ? Number(a) - Number(b) : String(a).localeCompare(String(b), "es", { numeric: true })));
  };
  if (pd.formato.value === "largo") {
    const colUnidad = Number(document.getElementById("pd-col-unidad").value);
    const colsVar = [...pd.columnas.querySelectorAll(".pd-variables input:checked")].map((x) => Number(x.dataset.col)).filter((k) => k !== colUnidad && String(k) !== colTiempo);
    if (!colsVar.length) throw new Error("Marca al menos una variable.");
    const unidades = [...new Set(t.filas.map((f) => f[colUnidad]).filter(Boolean))];
    if (unidades.length < 2) throw new Error("La columna de la unidad tiene que tener al menos dos unidades distintas.");
    if (unidades.length > MAX_UNIDADES) throw new Error(`Como mucho ${MAX_UNIDADES} unidades.`);
    // el tiempo de cada fila: su valor en la columna del tiempo, o su posición dentro de su unidad
    const contador = {};
    const tiempoDe = (f) => (colTiempo === "" ? (contador[f[colUnidad]] = (contador[f[colUnidad]] ?? -1) + 1) : f[Number(colTiempo)]);
    const filas = t.filas.filter((f) => f[colUnidad]).map((f) => ({ unidad: f[colUnidad], tiempo: String(tiempoDe(f)), f }));
    const tiempos = ordenar(new Set(filas.map((x) => x.tiempo)));
    const posicion = new Map(tiempos.map((x, i) => [x, i]));
    const variables = colsVar.map((k) => {
      const valores = Object.fromEntries(unidades.map((u) => [u, Array(tiempos.length).fill(null)]));
      for (const { unidad, tiempo, f } of filas) {
        const v = numeroCelda(f[k], t.comaDecimal);
        if (v !== null && !Number.isNaN(v)) valores[unidad][posicion.get(tiempo)] = v;
      }
      // general: en cada punto, todas las unidades con dato tienen el mismo valor
      const general = tiempos.every((_, i) => new Set(unidades.map((u) => valores[u][i]).filter((v) => v !== null)).size <= 1)
        && unidades.filter((u) => valores[u].some((v) => v !== null)).length >= 2;
      return { nombre: t.cabecera[k], valores, general };
    });
    return { unidades, variables, tiempos };
  }
  // ancho: cada columna numérica (menos la del tiempo) es una unidad
  const colsUnidad = t.cabecera.map((_, k) => k).filter((k) => String(k) !== colTiempo && columnaNumerica(t, k));
  if (colsUnidad.length < 2) throw new Error("Hacen falta al menos dos columnas con números (una por unidad).");
  if (colsUnidad.length > MAX_UNIDADES) throw new Error(`Como mucho ${MAX_UNIDADES} unidades.`);
  const filas = colTiempo === "" ? t.filas : [...t.filas].sort((a, b) => {
    const [x, y] = [a[Number(colTiempo)], b[Number(colTiempo)]];
    return Number.isFinite(Number(x)) && Number.isFinite(Number(y)) ? Number(x) - Number(y) : String(x).localeCompare(String(y), "es", { numeric: true });
  });
  const unidades = colsUnidad.map((k) => t.cabecera[k]);
  const valores = Object.fromEntries(colsUnidad.map((k) => [t.cabecera[k], filas.map((f) => { const v = numeroCelda(f[k], t.comaDecimal); return v === null || Number.isNaN(v) ? null : v; })]));
  const nombre = (document.getElementById("pd-nombre-variable").value || t.nombre).trim().slice(0, 40) || "Variable";
  return { unidades, variables: [{ nombre, valores, general: false }], tiempos: filas.map((f, i) => (colTiempo === "" ? String(i) : f[Number(colTiempo)])) };
}

function resumenImportacion() {
  try {
    const p = leerPanelDelArchivo();
    const generales = p.variables.filter((v) => v.general).length;
    const faltan = p.variables.filter((v) => !v.general).reduce((s, v) => s + p.unidades.reduce((a, u) => a + v.valores[u].filter((x) => x === null).length, 0), 0);
    return `${p.unidades.length} unidades (${p.unidades.slice(0, 4).join(", ")}${p.unidades.length > 4 ? "…" : ""}), ${p.variables.length} ${p.variables.length === 1 ? "variable" : "variables"}`
      + (generales ? ` (${generales} ${generales === 1 ? "general" : "generales"}: igual en todas las unidades)` : "")
      + `, ${p.tiempos.length} puntos (de ${p.tiempos[0]} a ${p.tiempos[p.tiempos.length - 1]})` + (faltan ? `, ${faltan} ${faltan === 1 ? "dato faltante" : "datos faltantes"}.` : ".");
  } catch (err) {
    return err.message;
  }
}

function crearPanelImportado(nombreUnidad) {
  const p = leerPanelDelArchivo();
  if (p.tiempos.length < 3) throw new Error("Hacen falta al menos 3 puntos.");
  if (p.tiempos.length > MAX_PUNTOS_MANUAL) throw new Error(`Como mucho ${MAX_PUNTOS_MANUAL} puntos.`);
  const nuevo = { nombreUnidad, unidades: [], variables: [], contador: 0 };
  const ids = {};
  for (const nombre of p.unidades) { const u = { id: ++nuevo.contador, nombre: String(nombre).slice(0, 30) }; nuevo.unidades.push(u); ids[nombre] = u.id; }
  const viejas = series;
  series = [];
  const nuevas = [];
  const crear = (nombre, variable, unidad, y, color) => {
    const s = nuevaSerie();
    series.push(s);
    Object.assign(s, { tipo: "manual", origen: "importar", nombre, variable, unidad, color: color ?? s.color });
    s.manual = { y, yMin: 0, yMax: 100, col: 0, tabla: null, archivo: pd.tabla.nombre, avisoCorte: false };
    s.periodo = periodoVacio();
    ajustarEjeY(s);
    recalcularManual(s);
    nuevas.push(s);
    return s;
  };
  for (const v of p.variables) {
    const nombre = String(v.nombre).slice(0, 40);
    if (v.general) {
      const y = p.tiempos.map((_, i) => { for (const u of p.unidades) if (v.valores[u][i] !== null) return v.valores[u][i]; return null; });
      crear(nombre, null, null, y);
    } else {
      const variable = { id: ++nuevo.contador, nombre };   // la misma variable en todas las unidades
      nuevo.variables.push(variable);
      let color = null;
      for (const u of p.unidades) { const s = crear(nombre, variable.id, ids[u], v.valores[u], color); color = color ?? s.color; }
    }
  }
  series = viejas;
  montarPanel(nuevo, nuevas);
  for (const s of nuevas) programarPeriodo(s);
}

// ----- Pasar a panel las series que ya hay -----
// Se crean las unidades escritas y las series numéricas que hay pasan al bloque General: desde ahí, a cada una se le
// elige su unidad (y, si es el caso, su variable) en el bloque «Serie». Las dummy se quedan como están.
function convertirEnPanel(nombreUnidad) {
  const nombres = nombresDeUnidades(1);
  guardarActiva();
  const nuevo = { nombreUnidad, unidades: [], variables: [], contador: 0 };
  for (const nombre of nombres) nuevo.unidades.push({ id: ++nuevo.contador, nombre });
  panel = nuevo;
  for (const s of seriesNumericas()) Object.assign(s, { unidad: null, variable: null });
  claseSeries = "numerica";
  aplicarSerie(activa);
  renderPestanas();
  repintar();
  programarEstadoProyecto();
}

// ---------- Guardar y abrir ----------
const panelParaGuardar = () => (panel ? { nombreUnidad: panel.nombreUnidad, unidades: panel.unidades, variables: panel.variables, contador: panel.contador } : null);

// El panel de un proyecto guardado (comprobado). null si no es un panel o no vale.
function panelDesdeGuardado(g) {
  if (!g || typeof g !== "object" || !Array.isArray(g.unidades) || !Array.isArray(g.variables) || !g.unidades.length) return null;
  const unidades = g.unidades.filter((u) => u && Number.isInteger(u.id)).map((u) => ({ id: u.id, nombre: String(u.nombre ?? "").slice(0, 30) || `Unidad ${u.id}` }));
  const variables = g.variables.filter((v) => v && Number.isInteger(v.id)).map((v) => ({ id: v.id, nombre: String(v.nombre ?? "").slice(0, 40) || `Variable ${v.id}` }));
  if (!unidades.length) return null;
  const contador = Math.max(Number.isInteger(g.contador) ? g.contador : 0, ...unidades.map((u) => u.id), ...variables.map((v) => v.id));
  return { nombreUnidad: String(g.nombreUnidad ?? NOMBRE_UNIDAD_INICIAL).slice(0, 20) || NOMBRE_UNIDAD_INICIAL, unidades, variables, contador };
}
