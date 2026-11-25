// Imputación en un proyecto de panel: una variable en todas las unidades a la vez (el PIB de cada país).
// ----- Modo «variable» -----
// En la pestaña 1 se elige si se imputa una serie (como siempre) o su variable en todas las unidades donde está
// emparejada. En el modo variable:
//   - la pestaña 1 enseña la serie de una unidad (se cambia con «Ver»), y los tramos que se quitan valen para todas;
//   - las explicativas se eligen con reglas que valen para cada unidad (pestaña 3): sus propias series de las
//     variables marcadas, las generales marcadas y, si se quiere, la misma variable en las demás unidades;
//   - los resultados (pestaña 5) dan el error del panel entero y el de cada unidad (cálculo en Python:
//     /api/imputar-panel);
//   - la Selección (pestaña 6) elige un método para todo el panel, con la opción de cambiarlo en una unidad, y da el
//     panel completo relleno.
// En la pestaña 6, en los dos modos, va además el resumen del procedimiento, para copiarlo o descargarlo.
// Lo que se guarda en el proyecto está en imputacion.panel.

const pan = { ui: {}, token: 0, controlador: null, datos: null, error: "", cache: new Map(), metodoVista: null, unidadVista: null,
  sel: { ui: {}, token: 0, controlador: null, finales: null, error: "", unidadVista: null } };

// reglas: generales = las que usan todas las unidades; porUnidad = { unidad: [series que usa solo ella] }
const PANEL_IMP_VACIO = () => ({ modo: "serie", reglas: { generales: [], porUnidad: {} }, metodos: ["interpolacion"], seleccion: null, porUnidad: {} });
function estadoPanelImp() {
  if (!imputacion.panel) imputacion.panel = PANEL_IMP_VACIO();
  return imputacion.panel;
}
const modoVariable = () => Boolean(panel) && estadoPanelImp().modo === "variable";
// La variable que se imputa: la de la serie explicada (null si no está emparejada o no es el modo variable)
const variableImputada = () => { const s = serieExplicada(); return modoVariable() && s ? variableDe(s) : null; };
// Las series de esa variable, una por unidad, en el orden de las unidades
function seriesObjetivo() {
  const s = serieExplicada();
  if (!s || !variableImputada()) return [];
  const orden = new Map(panel.unidades.map((u, i) => [u.id, i]));
  return emparejadas(s).filter((x) => !esDummy(x) && x.unidad != null).sort((a, b) => (orden.get(a.unidad) ?? 999) - (orden.get(b.unidad) ?? 999));
}
// ¿Se imputa una variable en varias unidades? (si no, todo funciona como con una serie)
const enModoVariable = () => variableImputada() !== null && seriesObjetivo().length > 1;
const nombreUnidadDe = (s) => (unidadDe(s) ? unidadDe(s).nombre : "General");

// Las explicativas de una unidad: las generales elegidas y las elegidas solo para ella
function explicativasDeUnidad(t) {
  const r = estadoPanelImp().reglas;
  const buscar = (id) => series.find((s) => s.id === id && !esDummy(s));
  const generales = r.generales.map(buscar).filter((s) => s && s.unidad == null);
  const suyas = (r.porUnidad[String(t.unidad)] || []).map(buscar).filter((s) => s && s !== t && s.unidad != null);
  return [...generales, ...suyas];
}
// Las pestañas que trabajan con una serie (la dummy, la correlación) ven las explicativas de la unidad que se enseña
function sincronizarExplicativasPanel() {
  if (enModoVariable()) imputacion.explicativas = explicativasDeUnidad(serieExplicada()).map((s) => s.id);
}

// ---------- Pestaña 1: el interruptor y la unidad que se ve ----------
function pintarModoPanel() {
  const caja = document.getElementById("exp-modo-panel");
  if (!caja) return;
  caja.hidden = !panel;
  if (!panel) return;
  const p = estadoPanelImp();
  sincronizarExplicativasPanel();
  caja.replaceChildren();
  const botones = document.createElement("div");
  botones.className = "clases-series exp-modo-botones";
  botones.setAttribute("role", "radiogroup");
  botones.setAttribute("aria-label", "Qué se imputa");
  for (const [modo, texto] of [["serie", "Una serie"], ["variable", "Una variable en todas las unidades"]]) {
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.modo = modo;
    b.className = p.modo === modo ? "activa" : "";
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", p.modo === modo);
    b.textContent = texto;
    botones.append(b);
  }
  caja.append(botones);
  if (p.modo !== "variable") return;
  const texto = document.createElement("p");
  texto.className = "ayuda exp-modo-texto";
  const s = serieExplicada();
  if (!s) texto.textContent = "Elige la serie de una unidad: se imputa su variable en todas las unidades donde está.";
  else if (!enModoVariable()) {
    texto.classList.add("aviso");
    texto.textContent = s.unidad == null ? `«${nombreDe(s)}» es general: se imputa solo ella. Para imputar una variable en todas las unidades, elige la serie de una unidad.`
      : `«${nombreDe(s)}» no está emparejada con otras unidades: se imputa solo ella. Emparéjala en la fase Series (campo «Variable»).`;
  } else {
    const objetivo = seriesObjetivo();
    texto.textContent = `Se imputa «${variableImputada().nombre}» en ${objetivo.length} unidades. Los tramos que quites se quitan en todas.`;
    const ver = document.createElement("label");
    ver.className = "exp-modo-ver";
    const select = document.createElement("select");
    select.id = "exp-ver-unidad";
    select.append(...objetivo.map((t) => new Option(nombreUnidadDe(t), t.id)));
    select.value = String(s.id);
    ver.append("Ver ", select);
    caja.append(texto, ver);
    return;
  }
  caja.append(texto);
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("#exp-modo-panel button[data-modo]");
  if (!b) return;
  estadoPanelImp().modo = b.dataset.modo;
  sincronizarExplicativasPanel();
  cambioImputacion();
  actualizarExplicada();
});
document.addEventListener("change", (e) => {
  if (e.target.id !== "exp-ver-unidad") return;
  imputacion.explicada = { ...imputacion.explicada, serieId: Number(e.target.value) };   // los tramos quitados se conservan
  exp.vista = null;
  sincronizarExplicativasPanel();
  cambioImputacion();
  actualizarExplicada();
});

// ---------- Pestaña 3: explicativas, en subpestañas «Generales» y una por unidad ----------
// «Generales»: las que usan todas las unidades. La de cada unidad: las que usa solo ella (sus propias series y, si se
// quiere, las de otras unidades). «Copiar a las demás» pasa la elección a las otras unidades, cada una con sus propias
// series de las mismas variables.
pan.vistaExplicativas = "generales";

// Lo que hay que imputar en una unidad (como objetivoDeExplicada, pero para su serie)
function objetivoDeUnidad(t) {
  if (!t || !t.datos) return null;
  const y = t.datos.y, n = y.length;
  const quitado = tramosAMascara(tramosQuitados(), n);
  const objetivo = y.map((v, i) => v === null || quitado[i]);
  return { serie: t, y, n, quitado, objetivo, aImputar: objetivo.filter(Boolean).length };
}

function montarReglasPanel() {
  const raiz = document.createElement("div");
  raiz.className = "exp-columna";
  raiz.innerHTML = `
    <div class="pestanas res-subpestanas" id="rp-subpestanas" role="tablist" aria-label="Explicativas"></div>
    <div class="exp exp-ancha">
      <aside class="exp-lateral caja">
        <h3 class="caja-titulo" id="rp-lista-titulo">Series disponibles</h3>
        <p class="ayuda" id="rp-lista-ayuda"></p>
        <ul class="exp-series" id="rp-lista"></ul>
      </aside>
      <section class="exp-principal exp-columna">
        <div class="caja">
          <h3 class="caja-titulo" id="rp-elegidas-titulo">Elegidas</h3>
          <div class="campo-soltar ev-campo" id="rp-elegidas" aria-live="polite"></div>
          <div class="rp-acciones" id="rp-acciones"></div>
        </div>
        <div class="caja">
          <h3 class="caja-titulo">Qué usa cada unidad</h3>
          <div class="sel-tabla-caja"><table class="sel-tabla" id="rp-uso"></table></div>
        </div>
      </section>
    </div>`;
  const q = (s) => raiz.querySelector(s);
  pan.ui = { raiz, subpestanas: q("#rp-subpestanas"), lista: q("#rp-lista"), listaTitulo: q("#rp-lista-titulo"), listaAyuda: q("#rp-lista-ayuda"), elegidasTitulo: q("#rp-elegidas-titulo"), elegidas: q("#rp-elegidas"), acciones: q("#rp-acciones"), uso: q("#rp-uso") };
  pan.ui.subpestanas.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-vista]");
    if (!b) return;
    pan.vistaExplicativas = b.dataset.vista === "generales" ? "generales" : Number(b.dataset.vista);
    actualizarReglasPanel();
  });
  const alternar = (id) => {
    const r = estadoPanelImp().reglas;
    if (pan.vistaExplicativas === "generales") r.generales = r.generales.includes(id) ? r.generales.filter((x) => x !== id) : [...r.generales, id];
    else {
      const clave = String(pan.vistaExplicativas);
      const lista = r.porUnidad[clave] || [];
      r.porUnidad = { ...r.porUnidad, [clave]: lista.includes(id) ? lista.filter((x) => x !== id) : [...lista, id] };
    }
    sincronizarExplicativasPanel();
    cambioImputacion();
    actualizarReglasPanel();
  };
  pan.ui.lista.addEventListener("click", (e) => { const li = e.target.closest(".exp-serie"); if (li) alternar(Number(li.dataset.id)); });
  pan.ui.lista.addEventListener("keydown", (e) => { const li = e.target.closest(".exp-serie"); if (li && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); alternar(Number(li.dataset.id)); } });
  pan.ui.elegidas.addEventListener("click", (e) => { const b = e.target.closest("[data-quitar]"); if (b) alternar(Number(b.dataset.quitar)); });
  pan.ui.acciones.addEventListener("click", (e) => { if (e.target.closest("#rp-copiar")) copiarEleccionAUnidades(); });
  return raiz;
}

// Las candidatas de la subpestaña: en «Generales», las series generales; en una unidad, todas menos las generales
// (que van en su subpestaña) y la serie que se imputa en esa unidad
function candidatasDeVista() {
  const numericas = seriesNumericas();
  if (pan.vistaExplicativas === "generales") return numericas.filter((s) => s.unidad == null);
  const t = seriesObjetivo().find((s) => s.unidad === pan.vistaExplicativas);
  return numericas.filter((s) => s.unidad != null && s !== t);
}
const elegidasDeVista = () => {
  const r = estadoPanelImp().reglas;
  return pan.vistaExplicativas === "generales" ? r.generales : r.porUnidad[String(pan.vistaExplicativas)] || [];
};

// Pasa la elección de la unidad que se ve a las demás: cada serie suya emparejada (el Paro de España) se cambia por la
// de su misma variable en la otra unidad (el Paro de Alemania); las que no tienen pareja allí no se pasan
function copiarEleccionAUnidades() {
  const r = estadoPanelImp().reglas;
  const origen = pan.vistaExplicativas;
  const elegidas = (r.porUnidad[String(origen)] || []).map((id) => series.find((s) => s.id === id)).filter(Boolean);
  const porUnidad = { ...r.porUnidad };
  let sinPareja = 0;
  for (const t of seriesObjetivo()) {
    if (t.unidad === origen) continue;
    const suyas = [];
    for (const s of elegidas) {
      if (s.unidad !== origen) { if (s.unidad !== t.unidad) suyas.push(s.id); continue; }   // de otra unidad: se pasa tal cual (si no es de esta)
      const pareja = s.variable != null ? series.find((x) => x.unidad === t.unidad && x.variable === s.variable) : null;
      if (pareja && pareja !== t) suyas.push(pareja.id); else sinPareja++;
    }
    porUnidad[String(t.unidad)] = suyas;
  }
  r.porUnidad = porUnidad;
  sincronizarExplicativasPanel();
  cambioImputacion();
  actualizarReglasPanel();
  aviso(sinPareja ? `Copiado. ${sinPareja === 1 ? "1 serie no tiene" : `${sinPareja} series no tienen`} su pareja en alguna unidad y no se ha pasado.` : "Copiado a las demás unidades.");
}

async function actualizarReglasPanel() {
  if (!pan.ui.lista || !pan.ui.lista.isConnected) return;
  await Promise.all(series.map(asegurarDatos));
  if (!pan.ui.lista.isConnected) return;
  const objetivo = seriesObjetivo();
  if (pan.vistaExplicativas !== "generales" && !objetivo.some((t) => t.unidad === pan.vistaExplicativas)) pan.vistaExplicativas = "generales";
  const c = colores();
  // subpestañas
  const sub = pan.ui.subpestanas;
  sub.replaceChildren();
  const r = estadoPanelImp().reglas;
  for (const [vista, texto, n] of [["generales", "Generales", r.generales.length], ...objetivo.map((t) => [t.unidad, nombreUnidadDe(t), (r.porUnidad[String(t.unidad)] || []).length])]) {
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.vista = vista;
    const activa = pan.vistaExplicativas === vista;
    b.className = activa ? "activa" : "";
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", activa);
    b.append(texto);
    const cuenta = document.createElement("span");
    cuenta.className = "bloque-n";
    cuenta.textContent = n;
    b.append(cuenta);
    sub.append(b);
  }
  const enGenerales = pan.vistaExplicativas === "generales";
  const t = enGenerales ? null : objetivo.find((s) => s.unidad === pan.vistaExplicativas);
  const obj = enGenerales ? objetivoDeUnidad(serieExplicada()) : objetivoDeUnidad(t);
  pan.ui.listaTitulo.textContent = enGenerales ? "Series generales" : `Series para ${nombreUnidadDe(t)}`;
  pan.ui.listaAyuda.textContent = enGenerales ? "Las que marques las usan todas las unidades." : `Las que marques las usa solo ${nombreUnidadDe(t)}.`;
  pan.ui.elegidasTitulo.textContent = enGenerales ? "Generales elegidas (para todas)" : `Elegidas para ${nombreUnidadDe(t)}`;
  // la lista: en una unidad, primero las suyas y luego las de las demás unidades
  const elegidas = elegidasDeVista();
  const lista = pan.ui.lista;
  lista.replaceChildren();
  const candidatas = candidatasDeVista();
  const grupos = enGenerales ? [{ titulo: null, series: candidatas }]
    : [{ titulo: nombreUnidadDe(t), series: candidatas.filter((s) => s.unidad === t.unidad) },
      ...panel.unidades.filter((u) => u.id !== t.unidad).map((u) => ({ titulo: u.nombre, series: candidatas.filter((s) => s.unidad === u.id) }))].filter((g) => g.series.length);
  for (const g of grupos) {
    if (g.titulo) { const cab = document.createElement("li"); cab.className = "exp-cabecera-grupo"; cab.textContent = g.titulo; lista.append(cab); }
    for (const s of g.series) {
      const usada = elegidas.includes(s.id);
      const li = document.createElement("li");
      li.className = "exp-serie" + (usada ? " usada" : "");
      li.tabIndex = 0;
      li.setAttribute("role", "button");
      li.setAttribute("aria-pressed", usada);
      li.dataset.id = s.id;
      const texto = document.createElement("div");
      const nombre = document.createElement("strong");
      nombre.textContent = nombreDe(s);
      const detalle = document.createElement("small");
      detalle.textContent = s.datos ? `${s.datos.y.length} puntos · ${textoTipo(s)}` : textoTipo(s);
      texto.append(nombre, detalle);
      li.append(crearPunto(s.color), texto);
      if (obj && s.datos) {
        const evalua = evaluarCandidata(s, obj);
        const insignia = document.createElement("div");
        insignia.className = "insignia " + evalua.nivel;
        insignia.textContent = evalua.texto;
        li.append(insignia);
      }
      if (s.datos) li.append(impMiniatura(s.datos.y, colorDe(s, c)));
      lista.append(li);
    }
  }
  if (!lista.children.length) {
    const vacio = document.createElement("li");
    vacio.className = "ayuda";
    vacio.textContent = enGenerales ? "No hay series generales en el proyecto." : "No hay otras series para esta unidad.";
    lista.append(vacio);
  }
  // las elegidas, como fichas que se pueden quitar
  const campo = pan.ui.elegidas;
  campo.replaceChildren();
  const fichas = elegidas.map((id) => series.find((s) => s.id === id)).filter(Boolean);
  campo.classList.toggle("llena", fichas.length > 0);
  if (!fichas.length) campo.textContent = "Pulsa las series de la lista para elegirlas";
  for (const s of fichas) {
    const chip = document.createElement("span");
    chip.className = "ev-chip";
    chip.append(crearPunto(s.color), nombreDe(s));
    const quitar = document.createElement("button");
    quitar.type = "button";
    quitar.dataset.quitar = s.id;
    quitar.setAttribute("aria-label", `Quitar ${nombreDe(s)}`);
    quitar.textContent = "×";
    chip.append(quitar);
    campo.append(chip);
  }
  pan.ui.acciones.replaceChildren();
  if (!enGenerales && objetivo.length > 1) {
    const b = document.createElement("button");
    b.type = "button";
    b.id = "rp-copiar";
    b.textContent = "Copiar esta elección a las demás unidades";
    b.title = "Cada unidad recibe sus propias series de las mismas variables (el Paro de España pasa a ser el Paro de Alemania en Alemania)";
    b.disabled = !elegidas.length;
    pan.ui.acciones.append(b);
  }
  // qué usa cada unidad
  const tabla = pan.ui.uso;
  tabla.innerHTML = "<thead><tr><th>Unidad</th><th>Explicativas</th></tr></thead><tbody></tbody>";
  const cuerpo = tabla.querySelector("tbody");
  for (const s of objetivo) {
    const fila = cuerpo.insertRow();
    fila.insertCell().textContent = nombreUnidadDe(s);
    const usa = explicativasDeUnidad(s);
    const celda = fila.insertCell();
    celda.textContent = usa.length ? usa.map(nombreDe).join(", ") : "Ninguna: aquí solo funcionan los métodos sin explicativas";
    if (!usa.length) celda.className = "sel-error";
  }
}

// ---------- Pestaña 5: resultados del panel ----------
const METRICAS_PANEL = () => [...BLOQUES_METRICAS.find((b) => b.id === "precision").metricas, { clave: "razon_var", texto: "Razón de varianzas", formato: decimalesResultado, mejor: "uno" }];

function montarResultadosPanel() {
  const raiz = document.createElement("div");
  raiz.className = "res";
  raiz.innerHTML = `
    <aside class="res-lateral caja">
      <h3 class="caja-titulo">Métodos</h3>
      <div id="rp-metodos"></div>
    </aside>
    <div class="res-cajas">
      <section class="caja">
        <h3 class="caja-titulo">Todo el panel</h3>
        <div class="res-estado" id="rp-estado" role="status" hidden></div>
        <div class="sel-tabla-caja"><table class="sel-tabla" id="rp-tabla"></table></div>
        <small class="ayuda rp-nota">MAE y RMSE, con los puntos quitados de todas las unidades juntos; la mejora, frente a la interpolación lineal de todo el panel; las demás, la media de las unidades.</small>
      </section>
      <section class="caja">
        <div class="caja-cab">
          <h3 class="caja-titulo">Cada unidad</h3>
          <label class="rp-control">Método <select id="rp-metodo"></select></label>
        </div>
        <div class="sel-tabla-caja"><table class="sel-tabla" id="rp-unidades"></table></div>
        <label class="rp-control rp-ver">Ver <select id="rp-unidad"></select></label>
        <div id="rp-grafica"></div>
      </section>
    </div>`;
  const q = (s) => raiz.querySelector(s);
  pan.ui = { raiz, metodos: q("#rp-metodos"), estado: q("#rp-estado"), tabla: q("#rp-tabla"), metodo: q("#rp-metodo"), unidades: q("#rp-unidades"), unidad: q("#rp-unidad"), grafica: q("#rp-grafica") };
  pan.ui.metodos.addEventListener("change", (e) => {
    const id = e.target.dataset.metodo;
    if (!id) return;
    const p = estadoPanelImp();
    p.metodos = e.target.checked ? [...new Set([...p.metodos, id])] : p.metodos.filter((x) => x !== id);
    cambioImputacion();
    actualizarResultadosPanel();
  });
  pan.ui.metodo.addEventListener("change", () => { pan.metodoVista = pan.ui.metodo.value; pan.metodoElegido = true; pintarUnidadesPanel(); });
  pan.ui.unidad.addEventListener("change", () => { pan.unidadVista = Number(pan.ui.unidad.value); pintarGraficaPanel(); });
  return raiz;
}

// Las unidades para la petición: la variable de cada una, con sus explicativas
function unidadesParaPeticion() {
  return seriesObjetivo().map((t) => {
    const usa = explicativasDeUnidad(t).filter((s) => s.datos).map((s) => s.datos.y);
    return { nombre: nombreUnidadDe(t), y: t.datos.y, explicativas: usa, comparar_con: usa };
  });
}

async function pedirPanel(metodos, quitados, signal) {
  const objetivo = seriesObjetivo();
  const n = Math.max(...objetivo.map((t) => t.datos.y.length));
  const cuerpo = JSON.stringify({ unidades: unidadesParaPeticion(), quitados, metodos: pedidosDe(metodos), grupos: gruposDeDummy(n), modo_dummy: modoDummy() });
  const clave = huellaTexto(cuerpo);
  if (pan.cache.has(clave)) return pan.cache.get(clave);
  const respuesta = await fetch("/api/imputar-panel", { method: "POST", headers: { "Content-Type": "application/json" }, body: cuerpo, signal });
  if (respuesta.status === 404 || respuesta.status === 405) throw new Error("El servidor que está en marcha no sabe imputar paneles (es una versión anterior). Reinícialo con «python dev.py» y recarga la página.");
  const datos = await respuesta.json();
  if (!respuesta.ok) throw new Error(typeof datos.detail === "string" ? datos.detail : "El servidor no ha podido imputar el panel.");
  if (pan.cache.size >= 20) pan.cache.delete(pan.cache.keys().next().value);
  pan.cache.set(clave, datos);
  return datos;
}

// Los métodos marcados, en el orden de la lista (sin los que necesitan explicativas si ninguna unidad tiene)
function metodosPanelMarcados() {
  const conExplicativas = seriesObjetivo().some((t) => explicativasDeUnidad(t).length);
  return METODOS_IMPUTACION.filter((m) => estadoPanelImp().metodos.includes(m.id) && (conExplicativas || !m.explicativas)).map((m) => m.id);
}

function pintarMetodosPanel() {
  const cont = pan.ui.metodos;
  cont.replaceChildren();
  const conExplicativas = seriesObjetivo().some((t) => explicativasDeUnidad(t).length);
  for (const familia of FAMILIAS_IMPUTACION) {
    const caja = document.createElement("details");
    caja.className = "res-familia";
    const marcados = familia.metodos.filter((id) => estadoPanelImp().metodos.includes(id)).length;
    caja.open = marcados > 0 || familia.id === "interpolacion";
    const resumen = document.createElement("summary");
    resumen.append(familia.titulo);
    if (marcados) { const s = document.createElement("small"); s.className = "con-marcados"; s.textContent = `${marcados} marcado${marcados === 1 ? "" : "s"}`; resumen.append(s); }
    caja.append(resumen);
    for (const id of familia.metodos) {
      const m = metodoDeImputacion(id);
      if (!m) continue;
      const fila = document.createElement("div");
      fila.className = "res-metodo" + (m.explicativas && !conExplicativas ? " no-disponible" : "");
      const l = document.createElement("label");
      l.className = "toggle";
      const c = document.createElement("input");
      c.type = "checkbox";
      c.dataset.metodo = m.id;
      c.checked = estadoPanelImp().metodos.includes(m.id);
      c.disabled = m.explicativas && !conExplicativas;
      l.append(c, " " + m.nombre);
      l.title = m.ayuda;
      fila.append(l);
      if (m.explicativas && !conExplicativas) { const n = document.createElement("small"); n.textContent = "Elige explicativas en la pestaña 3."; fila.append(n); }
      caja.append(fila);
    }
    cont.append(caja);
  }
}

async function actualizarResultadosPanel() {
  if (!pan.ui.tabla || !pan.ui.tabla.isConnected) return;
  pintarMetodosPanel();
  await Promise.all(series.map(asegurarDatos));
  const ids = metodosPanelMarcados();
  const u = pan.ui;
  if (!ids.length) { pan.datos = null; u.estado.hidden = false; u.estado.textContent = "Marca algún método en la lista de la izquierda."; pintarTablaPanel(); pintarUnidadesPanel(); return; }
  if (!tramosQuitados().length) { pan.datos = null; u.estado.hidden = false; u.estado.textContent = "Quita algún tramo en la pestaña 1 para poder medir el error."; pintarTablaPanel(); pintarUnidadesPanel(); return; }
  const token = ++pan.token;
  if (pan.controlador) pan.controlador.abort();
  pan.controlador = new AbortController();
  u.estado.hidden = false;
  u.estado.classList.remove("error");
  u.estado.textContent = "Calculando…";
  try {
    pan.datos = await pedirPanel(ids, tramosQuitados(), pan.controlador.signal);
    pan.error = "";
  } catch (err) {
    if (err.name === "AbortError" || token !== pan.token) return;
    pan.datos = null;
    pan.error = err.message || "No se pudo conectar con el servidor.";
  }
  if (token !== pan.token || !u.tabla.isConnected) return;
  u.estado.hidden = !pan.error;
  u.estado.classList.toggle("error", Boolean(pan.error));
  u.estado.textContent = pan.error;
  pintarTablaPanel();
  pintarUnidadesPanel();
}

// ¿Cuál es la mejor cifra de cada columna?
function mejoresDe(filas, metricas) {
  const mejores = {};
  for (const m of metricas) {
    const valores = filas.filter((f) => f.metricas && f.metricas[m.clave] !== null && f.metricas[m.clave] !== undefined).map((f) => f.metricas[m.clave]);
    if (!valores.length || !m.mejor) continue;
    mejores[m.clave] = m.mejor === "menor" ? Math.min(...valores) : m.mejor === "mayor" ? Math.max(...valores) : valores.reduce((a, b) => (Math.abs(b - 1) < Math.abs(a - 1) ? b : a));
  }
  return mejores;
}

function pintarTablaPanel() {
  const t = pan.ui.tabla;
  const metricas = METRICAS_PANEL();
  t.innerHTML = "";
  if (!pan.datos) return;
  const cab = t.createTHead().insertRow();
  for (const texto of ["Método", ...metricas.map((m) => m.texto), "Puntos medidos"]) {
    const th = document.createElement("th");
    th.textContent = texto;
    const m = metricas.find((x) => x.texto === texto);
    if (m && m.ayuda) th.title = m.ayuda;
    cab.append(th);
  }
  const cuerpo = t.createTBody();
  const mejores = mejoresDe(pan.datos.panel, metricas);
  for (const f of pan.datos.panel) {
    const fila = cuerpo.insertRow();
    fila.insertCell().textContent = f.nombre;
    if (f.error) {
      const c = fila.insertCell();
      c.colSpan = metricas.length + 1;
      c.className = "sel-error";
      c.textContent = f.error;
      continue;
    }
    for (const m of metricas) {
      const v = f.metricas[m.clave];
      const c = fila.insertCell();
      c.textContent = v === null || v === undefined ? "—" : m.formato(v);
      if (v !== null && v !== undefined && mejores[m.clave] === v) c.className = "rp-mejor";
    }
    fila.insertCell().textContent = f.metricas.n;
  }
}

function pintarUnidadesPanel() {
  const u = pan.ui;
  const validos = pan.datos ? pan.datos.panel : [];
  u.metodo.replaceChildren(...validos.map((f) => new Option(f.nombre, f.metodo)));
  if (!pan.metodoElegido || !validos.some((f) => f.metodo === pan.metodoVista)) {
    const mejor = validos.filter((f) => !f.error && f.metricas.rmse !== null).sort((a, b) => a.metricas.rmse - b.metricas.rmse)[0] || validos[0];
    pan.metodoVista = mejor ? mejor.metodo : null;
  }
  u.metodo.value = pan.metodoVista ?? "";
  const t = u.unidades;
  t.innerHTML = "";
  const objetivo = seriesObjetivo();
  u.unidad.replaceChildren(...objetivo.map((s) => new Option(nombreUnidadDe(s), s.id)));
  if (!objetivo.some((s) => s.id === pan.unidadVista)) pan.unidadVista = objetivo.length ? objetivo[0].id : null;
  u.unidad.value = pan.unidadVista ?? "";
  if (!pan.datos || !pan.metodoVista) { pintarGraficaPanel(); return; }
  const k = pan.datos.panel.findIndex((f) => f.metodo === pan.metodoVista);
  t.innerHTML = "<thead><tr><th>Unidad</th><th>MAE</th><th>RMSE</th><th>R²</th><th>Puntos medidos</th></tr></thead><tbody></tbody>";
  const cuerpo = t.querySelector("tbody");
  pan.datos.unidades.forEach((d) => {
    const r = d.resultados[k];
    const fila = cuerpo.insertRow();
    fila.insertCell().textContent = d.nombre;
    if (r.error) { const c = fila.insertCell(); c.colSpan = 4; c.className = "sel-error"; c.textContent = r.error; return; }
    for (const [clave, formato] of [["mae", numeroResultado], ["rmse", numeroResultado], ["r2", decimalesResultado]]) {
      const v = r.metricas[clave];
      fila.insertCell().textContent = v === null || v === undefined ? "—" : formato(v);
    }
    fila.insertCell().textContent = r.metricas.n;
  });
  pintarGraficaPanel();
}

const ejeGraficaPanel = (texto, c) => ({ title: { text: texto, font: { color: c.muted, size: 12 }, standoff: 8 }, gridcolor: c.grid, zeroline: false, linecolor: c.axis, tickfont: { color: c.muted, size: 11 }, ticks: "", automargin: true });

function pintarGraficaPanel() {
  const g = pan.ui.grafica;
  if (!g || !g.isConnected) return;
  const objetivo = seriesObjetivo();
  const i = objetivo.findIndex((s) => s.id === pan.unidadVista);
  if (i < 0 || !pan.datos || !pan.metodoVista) { try { Plotly.purge(g); } catch { /* nada */ } return; }
  const s = objetivo[i];
  const k = pan.datos.panel.findIndex((f) => f.metodo === pan.metodoVista);
  const r = pan.datos.unidades[i].resultados[k];
  const c = colores();
  const y = s.datos.y, x = y.map((_, j) => j);
  const quitado = tramosAMascara(tramosQuitados(), y.length);
  const conocido = y.map((v, j) => (quitado[j] ? null : v));
  const real = y.map((v, j) => (quitado[j] || (quitado[j - 1] || quitado[j + 1]) ? v : null));
  const objetivoMascara = y.map((v, j) => v === null || quitado[j]);
  const imputado = r.imputado ? r.imputado.map((v, j) => (objetivoMascara[j] ? v : null)) : [];
  const trazas = [
    { x, y: conocido, type: "scatter", mode: "lines", name: `${nombreDe(s)} (conocido)`, line: { color: colorDe(s, c), width: 2 } },
    { x, y: real, type: "scatter", mode: "lines", name: "Valor real de lo quitado", line: { color: c.muted, width: 2, dash: "dot" } },
    { x, y: imputado, type: "scatter", mode: "lines+markers", name: r.nombre, line: { color: c.series[3], width: 2 }, marker: { size: 4 } },
  ];
  const eje = (texto) => ejeGraficaPanel(texto, c);
  Plotly.react(g, trazas, {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { family: c.fuente, color: c.ink2 }, height: 320,
    margin: { t: 8, r: 12, b: 8, l: 56 }, xaxis: { ...eje("Punto"), showline: true, showgrid: false }, yaxis: { ...eje("Valor"), showline: false },
    hovermode: "x", showlegend: true, legend: { orientation: "h", x: 0, y: 1.12, font: { color: c.ink2, size: 12 } },
    hoverlabel: { bgcolor: c.surface, bordercolor: c.axis, font: { color: c.ink, family: c.fuente, size: 13 } },
  }, { responsive: true, displaylogo: false, displayModeBar: false });
}

// ---------- Pestaña 6: selección del panel ----------
function montarSeleccionPanel() {
  const raiz = document.createElement("div");
  raiz.className = "sel";
  raiz.innerHTML = `
    <div class="exp-aviso" id="sp-falta" hidden><span id="sp-falta-texto"></span><button type="button" id="sp-falta-ir"></button></div>
    <div id="sp-trabajo" hidden>
      <section class="sel-bloque">
        <h3>1 · Elige el método para todo el panel</h3>
        <div class="sel-tabla-caja"><table class="sel-tabla" id="sp-tabla"></table></div>
      </section>
      <section class="sel-bloque">
        <h3>2 · Cada unidad</h3>
        <div class="sel-tabla-caja"><table class="sel-tabla" id="sp-unidades"></table></div>
      </section>
      <section class="sel-bloque">
        <h3>3 · Panel final</h3>
        <div class="res-estado" id="sp-estado" role="status" hidden></div>
        <label class="rp-control">Ver <select id="sp-unidad"></select></label>
        <div id="sp-grafica"></div>
        <div class="sel-acciones">
          <button type="button" id="sp-descargar">Descargar CSV</button>
          <button type="button" id="sp-guardar" title="Añade una serie nueva en cada unidad, emparejadas como una variable más">Guardar como series nuevas</button>
        </div>
        <p class="ayuda" id="sp-aviso" role="status" hidden></p>
      </section>
    </div>`;
  const q = (s) => raiz.querySelector(s);
  const u = pan.sel.ui = { raiz, falta: q("#sp-falta"), faltaTexto: q("#sp-falta-texto"), faltaIr: q("#sp-falta-ir"), trabajo: q("#sp-trabajo"), tabla: q("#sp-tabla"), unidades: q("#sp-unidades"), estado: q("#sp-estado"), unidad: q("#sp-unidad"), grafica: q("#sp-grafica"), descargar: q("#sp-descargar"), guardar: q("#sp-guardar"), aviso: q("#sp-aviso") };
  u.tabla.addEventListener("change", (e) => {
    if (e.target.name !== "sp-metodo") return;
    estadoPanelImp().seleccion = e.target.value;
    cambioImputacion();
    actualizarSeleccionPanel();
  });
  u.unidades.addEventListener("change", (e) => {
    const id = e.target.dataset.unidad;
    if (!id) return;
    const p = estadoPanelImp();
    p.porUnidad = { ...p.porUnidad };
    if (e.target.value === "") delete p.porUnidad[id]; else p.porUnidad[id] = e.target.value;
    cambioImputacion();
    actualizarSeleccionPanel();
  });
  u.unidad.addEventListener("change", () => { pan.sel.unidadVista = Number(u.unidad.value); pintarGraficaFinalPanel(); });
  u.descargar.addEventListener("click", descargarPanelFinal);
  u.guardar.addEventListener("click", guardarPanelFinal);
  return raiz;
}

// El método de todo el panel: el elegido, si sigue siendo válido, o el de menor RMSE
function metodoDelPanel() {
  const validos = pan.datos ? pan.datos.panel.filter((f) => !f.error && f.metricas && f.metricas.rmse !== null) : [];
  const elegido = validos.find((f) => f.metodo === estadoPanelImp().seleccion);
  if (elegido) return { fila: elegido, porDefecto: false };
  const mejor = [...validos].sort((a, b) => a.metricas.rmse - b.metricas.rmse)[0] || null;
  return { fila: mejor, porDefecto: true };
}
// El de cada unidad: el suyo, si se ha cambiado y sigue funcionando en ella, o el del panel
function metodoDeUnidad(i, t) {
  const propio = estadoPanelImp().porUnidad[t.unidad];
  if (propio && pan.datos) {
    const k = pan.datos.panel.findIndex((f) => f.metodo === propio);
    if (k >= 0 && !pan.datos.unidades[i].resultados[k].error) return propio;
  }
  const { fila } = metodoDelPanel();
  return fila ? fila.metodo : null;
}

async function actualizarSeleccionPanel() {
  const u = pan.sel.ui;
  if (!u.tabla || !u.tabla.isConnected) return;
  await Promise.all(series.map(asegurarDatos));
  const falta = (texto, boton, destino) => { u.falta.hidden = false; u.trabajo.hidden = true; u.faltaTexto.textContent = texto; u.faltaIr.textContent = boton; u.faltaIr.onclick = () => irAPestanaImputacion(destino); pintarResumenProcedimiento(); };
  const objetivo = seriesObjetivo();
  if (!objetivo.some((t) => t.datos.y.some((v) => v === null))) return falta("A ninguna unidad le faltan datos de esta variable: no hay nada que imputar.", "Ir a la variable explicada", "explicada");
  const ids = metodosPanelMarcados();
  if (!ids.length) return falta("Aún no has marcado ningún método para comparar.", "Ir a «Imputación y resultados»", "resultados");
  if (!tramosQuitados().length) return falta("Quita algún tramo en la pestaña 1 para poder comparar los métodos.", "Ir a la variable explicada", "explicada");
  u.falta.hidden = true;
  u.trabajo.hidden = false;
  const token = ++pan.sel.token;
  if (pan.sel.controlador) pan.sel.controlador.abort();
  pan.sel.controlador = new AbortController();
  u.estado.hidden = false;
  u.estado.classList.remove("error");
  u.estado.textContent = "Calculando…";
  try {
    pan.datos = await pedirPanel(ids, tramosQuitados(), pan.sel.controlador.signal);
    if (token !== pan.sel.token) return;
    pintarCandidatosPanel();
    // el panel final: cada unidad con su método, sin quitar nada (solo se rellena lo que de verdad falta)
    pan.sel.finales = await Promise.all(objetivo.map(async (t, i) => {
      const metodo = metodoDeUnidad(i, t);
      if (!metodo) return { error: "Ningún método ha podido imputar esta unidad." };
      const usa = explicativasDeUnidad(t).filter((s) => s.datos).map((s) => s.datos.y);
      const cuerpo = JSON.stringify({ y: t.datos.y, quitados: [], explicativas: usa, metodos: pedidosDe([metodo]), comparar_con: [], grupos: gruposDeDummy(t.datos.y.length), modo_dummy: modoDummy() });
      const r = await fetch("/api/imputar", { method: "POST", headers: { "Content-Type": "application/json" }, body: cuerpo, signal: pan.sel.controlador.signal });
      const datos = await r.json();
      if (!r.ok) return { metodo, error: typeof datos.detail === "string" ? datos.detail : "No se pudo imputar." };
      const res = datos.resultados[0];
      return res.error ? { metodo, error: res.error } : { metodo, final: serieFinalDe(t.datos.y, res.imputado) };
    }));
    pan.sel.error = "";
  } catch (err) {
    if (err.name === "AbortError" || token !== pan.sel.token) return;
    pan.sel.finales = null;
    pan.sel.error = err.message || "No se pudo conectar con el servidor.";
  }
  if (token !== pan.sel.token || !u.tabla.isConnected) return;
  u.estado.hidden = !pan.sel.error;
  u.estado.classList.toggle("error", Boolean(pan.sel.error));
  u.estado.textContent = pan.sel.error;
  pintarCandidatosPanel();
  pintarUnidadesSeleccionPanel();
  pintarGraficaFinalPanel();
  pintarResumenProcedimiento();
}

function pintarCandidatosPanel() {
  const t = pan.sel.ui.tabla;
  t.innerHTML = "<thead><tr><th></th><th>Método</th><th>MAE</th><th>RMSE</th><th>R²</th><th>Mejora sobre la interpolación</th></tr></thead><tbody></tbody>";
  if (!pan.datos) return;
  const { fila: elegida } = metodoDelPanel();
  const cuerpo = t.querySelector("tbody");
  for (const f of pan.datos.panel) {
    const fila = cuerpo.insertRow();
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "sp-metodo";
    radio.value = f.metodo;
    radio.disabled = Boolean(f.error) || f.metricas.rmse === null;
    radio.checked = Boolean(elegida) && elegida.metodo === f.metodo;
    fila.insertCell().append(radio);
    fila.insertCell().textContent = f.nombre;
    if (radio.checked) fila.className = "elegida";
    if (f.error) { const c = fila.insertCell(); c.colSpan = 4; c.className = "sel-error"; c.textContent = f.error; continue; }
    for (const [clave, formato] of [["mae", numeroResultado], ["rmse", numeroResultado], ["r2", decimalesResultado], ["mejora", porcentajeResultado]]) {
      const v = f.metricas[clave];
      fila.insertCell().textContent = v === null || v === undefined ? "—" : formato(v);
    }
  }
}

function pintarUnidadesSeleccionPanel() {
  const t = pan.sel.ui.unidades;
  t.innerHTML = "<thead><tr><th>Unidad</th><th>Método</th><th>RMSE al validar</th><th>Huecos rellenados</th></tr></thead><tbody></tbody>";
  if (!pan.datos) return;
  const cuerpo = t.querySelector("tbody");
  const { fila: delPanel } = metodoDelPanel();
  seriesObjetivo().forEach((s, i) => {
    const fila = cuerpo.insertRow();
    fila.insertCell().textContent = nombreUnidadDe(s);
    const select = document.createElement("select");
    select.dataset.unidad = s.unidad;
    select.append(new Option(delPanel ? `El del panel (${delPanel.nombre})` : "El del panel", ""));
    pan.datos.panel.forEach((f, k) => {
      const r = pan.datos.unidades[i].resultados[k];
      if (!r.error) select.append(new Option(f.nombre, f.metodo));
    });
    select.value = estadoPanelImp().porUnidad[s.unidad] && [...select.options].some((o) => o.value === estadoPanelImp().porUnidad[s.unidad]) ? estadoPanelImp().porUnidad[s.unidad] : "";
    fila.insertCell().append(select);
    const metodo = metodoDeUnidad(i, s);
    const k = pan.datos.panel.findIndex((f) => f.metodo === metodo);
    const r = k >= 0 ? pan.datos.unidades[i].resultados[k] : null;
    fila.insertCell().textContent = r && !r.error && r.metricas.rmse !== null ? numeroResultado(r.metricas.rmse) : "—";
    const fin = pan.sel.finales && pan.sel.finales[i];
    const faltaban = s.datos.y.filter((v) => v === null).length;
    const celda = fila.insertCell();
    if (fin && fin.error) { celda.className = "sel-error"; celda.textContent = fin.error; }
    else celda.textContent = fin ? `${faltaban - fin.final.filter((v) => v === null).length} de ${faltaban}` : "…";
  });
}

function pintarGraficaFinalPanel() {
  const u = pan.sel.ui;
  const objetivo = seriesObjetivo();
  u.unidad.replaceChildren(...objetivo.map((s) => new Option(nombreUnidadDe(s), s.id)));
  if (!objetivo.some((s) => s.id === pan.sel.unidadVista)) pan.sel.unidadVista = objetivo.length ? objetivo[0].id : null;
  u.unidad.value = pan.sel.unidadVista ?? "";
  const i = objetivo.findIndex((s) => s.id === pan.sel.unidadVista);
  const fin = pan.sel.finales && pan.sel.finales[i];
  if (i < 0 || !fin || !fin.final) { try { Plotly.purge(u.grafica); } catch { /* nada */ } return; }
  const s = objetivo[i], y = s.datos.y, x = y.map((_, j) => j), c = colores();
  const rellenado = fin.final.map((v, j) => (y[j] === null || (y[j - 1] === null && j > 0) || y[j + 1] === null ? v : null));
  Plotly.react(u.grafica, [
    { x, y, type: "scatter", mode: "lines", name: `${nombreDe(s)} (datos)`, line: { color: colorDe(s, c), width: 2 } },
    { x, y: rellenado, type: "scatter", mode: "lines+markers", name: `Rellenado (${metodoDeImputacion(fin.metodo).nombre})`, line: { color: c.series[3], width: 2 }, marker: { size: 4 } },
  ], {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { family: c.fuente, color: c.ink2 }, height: 320,
    margin: { t: 8, r: 12, b: 8, l: 56 }, xaxis: { ...ejeGraficaPanel("Punto", c), showline: true, showgrid: false }, yaxis: { ...ejeGraficaPanel("Valor", c), showline: false },
    hovermode: "x", showlegend: true, legend: { orientation: "h", x: 0, y: 1.12, font: { color: c.ink2, size: 12 } },
    hoverlabel: { bgcolor: c.surface, bordercolor: c.axis, font: { color: c.ink, family: c.fuente, size: 13 } },
  }, { responsive: true, displaylogo: false, displayModeBar: false });
}

function descargarPanelFinal() {
  const objetivo = seriesObjetivo();
  if (!pan.sel.finales) return;
  const n = Math.max(...objetivo.map((s) => s.datos.y.length));
  const filas = [["punto", ...objetivo.map((s) => celdaCSV(nombreUnidadDe(s)))].join(";")];
  for (let j = 0; j < n; j++) filas.push([j, ...objetivo.map((s, i) => numeroCSV(pan.sel.finales[i] && pan.sel.finales[i].final ? pan.sel.finales[i].final[j] : s.datos.y[j]))].join(";"));
  const nombre = `${nombreParaArchivo(variableImputada().nombre, "variable")}_imputada`;
  descargarArchivo("﻿" + filas.join("\r\n") + "\r\n", "text/csv;charset=utf-8", `${nombre}.csv`);
}

// Una serie nueva en cada unidad con lo imputado, emparejadas como una variable nueva «X (imputada)»
function guardarPanelFinal() {
  const objetivo = seriesObjetivo();
  if (!pan.sel.finales) return;
  guardarActiva();
  const v = { id: ++panel.contador, nombre: `${variableImputada().nombre} (imputada)`.slice(0, 40) };
  panel.variables.push(v);
  let color = null;
  objetivo.forEach((t, i) => {
    const fin = pan.sel.finales[i];
    if (!fin || !fin.final) return;
    const s = nuevaSerie();
    const conocidos = fin.final.filter((x) => x !== null);
    Object.assign(s, { tipo: "manual", origen: "escribir", nombre: v.nombre, unidad: t.unidad, variable: v.id, color: color ?? s.color });
    color = color ?? s.color;
    s.manual = { y: fin.final.map((x) => (x === null ? null : Number(x))), yMin: conocidos.length ? Math.min(...conocidos) : 0, yMax: conocidos.length ? Math.max(...conocidos) : 100, col: 0, tabla: null, archivo: "", avisoCorte: false };
    s.periodo = periodoVacio();
    recalcularManual(s);
    series.push(s);
    programarPeriodo(s);
  });
  limpiarVariablesPanel();
  renderPestanas();
  programarEstadoProyecto();
  pan.sel.ui.aviso.textContent = `Añadida «${v.nombre}» en cada unidad (fase Series).`;
  pan.sel.ui.aviso.hidden = false;
}

// ---------- Resumen del procedimiento (pestaña 6, en los dos modos) ----------
function montarResumenProcedimiento() {
  const caja = document.createElement("section");
  caja.className = "sel-bloque resumen-proc";
  caja.innerHTML = `
    <h3>Resumen del procedimiento</h3>
    <dl class="sel-resumen" id="rproc-lista"></dl>
    <div class="sel-acciones">
      <button type="button" id="rproc-copiar">Copiar</button>
      <button type="button" id="rproc-descargar">Descargar .txt</button>
    </div>
    <p class="ayuda" id="rproc-aviso" role="status" hidden></p>`;
  caja.querySelector("#rproc-copiar").addEventListener("click", async () => {
    const aviso = caja.querySelector("#rproc-aviso");
    try { await navigator.clipboard.writeText(textoResumenProcedimiento()); aviso.textContent = "Copiado."; }
    catch { aviso.textContent = "No se ha podido copiar: usa «Descargar .txt»."; }
    aviso.hidden = false;
  });
  caja.querySelector("#rproc-descargar").addEventListener("click", () => descargarArchivo(textoResumenProcedimiento() + "\n", "text/plain;charset=utf-8", `${nombreParaArchivo(nombreProyecto(), "proyecto")}_procedimiento.txt`));
  return caja;
}

const listaNombres = (lista) => (lista.length ? lista.join(", ") : "ninguna");

// Las líneas del resumen: [título, texto]
function lineasResumenProcedimiento() {
  const lineas = [["Proyecto", nombreProyecto()]];
  const obj = objetivoDeExplicada();
  const tramos = tramosQuitados();
  const puntosQuitados = tramos.reduce((s, [a, b]) => s + b - a + 1, 0);
  const textoTramosQuitados = tramos.length ? `${tramos.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(", ")} (${puntosQuitados} ${puntosQuitados === 1 ? "punto" : "puntos"})` : "ninguno";
  const d = dummyElegida();
  const dummy = d ? `${nombreDe(d)}, ${modoDummy() === "separar" ? "separando por grupos" : "como explicativa (cambio de nivel)"}` : "ninguna";
  if (enModoVariable()) {
    const objetivo = seriesObjetivo();
    const r = estadoPanelImp().reglas;
    const faltaban = objetivo.reduce((s, t) => s + (t.datos ? t.datos.y.filter((v) => v === null).length : 0), 0);
    lineas.push(["Qué se imputa", `«${variableImputada().nombre}» en ${objetivo.length} unidades (${objetivo.map(nombreUnidadDe).join(", ")}), ${faltaban} datos faltantes en total`]);
    lineas.push(["Tramos quitados para medir el error (en todas las unidades)", textoTramosQuitados]);
    lineas.push(["Variable dummy", dummy]);
    lineas.push(["Explicativas generales (todas las unidades)", listaNombres(r.generales.map((id) => series.find((s) => s.id === id)).filter(Boolean).map(nombreDe))]);
    lineas.push(["Explicativas de cada unidad", objetivo.map((t) => `${nombreUnidadDe(t)}: ${listaNombres((r.porUnidad[String(t.unidad)] || []).map((id) => series.find((s) => s.id === id)).filter(Boolean).map(nombreDe))}`).join("; ")]);
    lineas.push(["Métodos comparados", listaNombres(metodosPanelMarcados().map((id) => metodoDeImputacion(id).nombre))]);
    const { fila } = metodoDelPanel();
    if (fila) {
      lineas.push(["Método elegido para el panel", `${fila.nombre}: MAE ${numeroResultado(fila.metricas.mae)}, RMSE ${numeroResultado(fila.metricas.rmse)} (validación con los tramos quitados)`]);
      const cambios = seriesObjetivo().map((t) => [t, estadoPanelImp().porUnidad[t.unidad]]).filter(([, m]) => m && m !== fila.metodo).map(([t, m]) => `${nombreUnidadDe(t)}: ${metodoDeImputacion(m).nombre}`);
      if (cambios.length) lineas.push(["Unidades con otro método", cambios.join("; ")]);
    }
    return lineas;
  }
  if (!obj) { lineas.push(["Variable explicada", "sin elegir"]); return lineas; }
  lineas.push(["Variable explicada", `${nombreDe(obj.serie)} (${obj.n} puntos, ${obj.y.filter((v) => v === null).length} datos faltantes)`]);
  lineas.push(["Tramos quitados para medir el error", textoTramosQuitados]);
  lineas.push(["Variable dummy", dummy]);
  lineas.push(["Explicativas", listaNombres(explicativasElegidas().map(nombreDe))]);
  if (sel.candidatos) {
    lineas.push(["Métodos comparados", listaNombres(sel.candidatos.map((f) => `${f.nombre} (${f.conjunto === "—" ? "sin explicativas" : f.conjunto})`))]);
    const { fila } = eleccionEfectiva(sel.candidatos);
    if (fila) lineas.push(["Método elegido", `${fila.nombre}${fila.conjunto === "—" ? "" : ` con ${fila.conjunto}`}: MAE ${metrica(fila, "mae", numeroResultado)}, RMSE ${metrica(fila, "rmse", numeroResultado)} (validación con los tramos quitados)`]);
  }
  return lineas;
}
const textoResumenProcedimiento = () => lineasResumenProcedimiento().map(([t, x]) => `${t}: ${x}`).join("\n");

function pintarResumenProcedimiento() {
  const lista = document.getElementById("rproc-lista");
  if (!lista) return;
  lista.replaceChildren();
  for (const [titulo, texto] of lineasResumenProcedimiento()) {
    const fila = document.createElement("div");
    const dt = document.createElement("dt");
    dt.textContent = titulo;
    const dd = document.createElement("dd");
    dd.textContent = texto;
    fila.append(dt, dd);
    lista.append(fila);
  }
}

// ---------- Pestañas 4 y 5 en el modo variable: «Resumen» y una subpestaña por unidad ----------
// En una unidad se ve la pestaña de siempre (correlación, o imputación con sus ventanas) con su serie y sus
// explicativas: se hace que la explicada sea la serie de esa unidad (los tramos quitados se conservan). El «Resumen»
// junta todas: en imputación, el error de todo el panel (sus métodos son los que usa la Selección); en correlación,
// la correlación de cada explicativa con la explicada de cada unidad.
pan.vistaUnidad = "resumen";

function elegirVistaUnidad(vista) {
  pan.vistaUnidad = vista === "resumen" ? "resumen" : Number(vista);
  cambioImputacion();
  renderImputacion();
}

// La serie de la unidad que se ve pasa a ser la explicada (si no lo era)
function explicadaDeVistaUnidad() {
  if (pan.vistaUnidad === "resumen") return;
  const t = seriesObjetivo().find((s) => s.unidad === pan.vistaUnidad);
  if (!t) { pan.vistaUnidad = "resumen"; return; }
  if (imputacion.explicada.serieId !== t.id) {
    imputacion.explicada = { ...imputacion.explicada, serieId: t.id };
    exp.vista = null;
  }
  sincronizarExplicativasPanel();
}

function barraUnidadesImp() {
  const barra = document.createElement("div");
  barra.className = "pestanas res-subpestanas imp-unidades";
  barra.setAttribute("role", "tablist");
  barra.setAttribute("aria-label", "Resumen o unidad");
  for (const [vista, texto] of [["resumen", "Resumen"], ...seriesObjetivo().map((t) => [t.unidad, nombreUnidadDe(t)])]) {
    const b = document.createElement("button");
    b.type = "button";
    b.dataset.vistaUnidad = vista;
    const activa = pan.vistaUnidad === vista;
    b.className = activa ? "activa" : "";
    b.setAttribute("role", "tab");
    b.setAttribute("aria-selected", activa);
    b.textContent = texto;
    barra.append(b);
  }
  barra.addEventListener("click", (e) => { const b = e.target.closest("button[data-vista-unidad]"); if (b) elegirVistaUnidad(b.dataset.vistaUnidad); });
  return barra;
}

// Lo que se monta en la pestaña 4 o 5 en el modo variable: { nodo, actualizar }
function montarPestanaPorUnidades(tipo) {
  explicadaDeVistaUnidad();
  const nodo = document.createElement("div");
  nodo.className = "imp-por-unidades";
  nodo.append(barraUnidadesImp());
  if (pan.vistaUnidad === "resumen") {
    if (tipo === "resultados") { nodo.append(montarResultadosPanel()); return { nodo, actualizar: actualizarResultadosPanel }; }
    nodo.append(montarCorrelacionResumen());
    return { nodo, actualizar: actualizarCorrelacionResumen };
  }
  if (tipo === "resultados") { nodo.append(montarResultados()); return { nodo, actualizar: actualizarResultados }; }
  nodo.append(montarCorrelacion());
  return { nodo, actualizar: actualizarCorrelacion };
}

// ----- Resumen de la correlación: una fila por unidad y una columna por explicativa -----
function montarCorrelacionResumen() {
  const caja = document.createElement("div");
  caja.className = "caja";
  caja.innerHTML = `
    <h3 class="caja-titulo">Correlación de cada explicativa con la explicada de cada unidad</h3>
    <div class="sel-tabla-caja"><table class="sel-tabla cr-tabla" id="cr-tabla"></table></div>
    <small class="ayuda rp-nota">Pearson, con los puntos en los que las dos tienen dato (sin los que hay que imputar). Las de cada unidad van en la misma columna si son la misma variable. Pulsa una unidad arriba para ver el detalle.</small>`;
  pan.ui = { cr: caja.querySelector("#cr-tabla") };
  return caja;
}

async function actualizarCorrelacionResumen() {
  const t = pan.ui.cr;
  if (!t || !t.isConnected) return;
  await Promise.all(series.map(asegurarDatos));
  if (!t.isConnected) return;
  const objetivo = seriesObjetivo();
  // columnas: una por variable (o por serie, si no está emparejada), en el orden en que aparecen
  const columnas = [];
  const claveDe = (s) => (s.variable != null && s.unidad != null ? `v${s.variable}` : `s${s.id}`);
  for (const u of objetivo) for (const s of explicativasDeUnidad(u)) {
    const clave = claveDe(s);
    if (!columnas.some((c) => c.clave === clave)) columnas.push({ clave, titulo: s.variable != null && s.unidad != null ? nombreVariable(s) : nombreDe(s) });
  }
  t.innerHTML = "";
  const cab = t.createTHead().insertRow();
  for (const texto of ["Unidad", ...columnas.map((c) => c.titulo)]) { const th = document.createElement("th"); th.textContent = texto; cab.append(th); }
  const cuerpo = t.createTBody();
  for (const u of objetivo) {
    const fila = cuerpo.insertRow();
    fila.insertCell().textContent = nombreUnidadDe(u);
    const obj = objetivoDeUnidad(u);
    const suyas = explicativasDeUnidad(u);
    for (const c of columnas) {
      const s = suyas.find((x) => claveDe(x) === c.clave);
      const celda = fila.insertCell();
      if (!s || !s.datos || !obj) { celda.textContent = "—"; continue; }
      const { xs, ys } = parejasComunes(obj, s);
      const r = correlacionPearson(xs, ys);
      celda.textContent = r === null ? "—" : r.toLocaleString("es-ES", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      if (r !== null) celda.style.background = `color-mix(in srgb, var(${r >= 0 ? "--series-1" : "--series-4"}) ${Math.round(Math.abs(r) * 35)}%, transparent)`;
      celda.title = `${nombreDe(s)} con ${nombreDe(u)}: r = ${r === null ? "—" : r.toFixed(3)} (${xs.length} puntos)`;
    }
  }
  if (!columnas.length) {
    const fila = cuerpo.insertRow();
    const c = fila.insertCell();
    c.colSpan = 1;
    c.textContent = "Elige explicativas en la pestaña 3.";
  }
}
