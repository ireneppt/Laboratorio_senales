// Imputación, pestaña 2: variable dummy.
// ----- Pestaña 2: Variable dummy -----
// Una dummy (serie de 0 y 1 de la pestaña «Dummy» de la fase Series) marca, por ejemplo, desde cuándo cambia la serie
// (como la COVID). Se usa de una de dos formas (el cálculo está en Python: senales/imputacion/ejecutar.py):
//   - "explicativa": los modelos (regresión, EM, imputación múltiple) la añaden a sus explicativas y estiman el cambio
//     de nivel cuando vale 1; los métodos sin explicativas no la usan;
//   - "separar": todos los métodos imputan cada grupo por separado, solo con sus propios datos.
// Aquí se elige la dummy y el modo, se comprueba que vale (longitud, valores que le faltan, que tenga los dos grupos), se
// cuenta qué hay en cada grupo y se mira si la explicada cambia entre grupos (diferencia de medias) y si sus datos
// faltantes caen más en un grupo que en otro (chi-cuadrado). En el proyecto se guardan la dummy y el modo.
const dum = { ui: {} };
const MIN_POR_GRUPO = 5;   // por debajo, un grupo tiene muy pocos datos conocidos para imputar con ellos

const dummyElegida = () => {
  const id = imputacion.dummy && imputacion.dummy.serieId;
  return id === null || id === undefined ? null : series.find((x) => x.id === id && esDummy(x)) || null;
};

const MODOS_DUMMY = ["explicativa", "separar"];
const modoDummy = () => (imputacion.dummy && MODOS_DUMMY.includes(imputacion.dummy.modo) ? imputacion.dummy.modo : "explicativa");

// Los grupos que se mandan al imputar: la dummy a la longitud de la explicada (sin valor = sin grupo).
// undefined si no hay dummy: así no viaja en la petición.
function gruposDeDummy(n) {
  const d = dummyElegida();
  if (!d) return undefined;
  return Array.from({ length: n }, (_, i) => (i < d.manual.y.length ? d.manual.y[i] : null));
}

// Tramos seguidos donde se cumple algo, como "3-5, 10"
function tramosDonde(lista, cumple) {
  const tramos = [];
  for (let i = 0; i < lista.length; i++) {
    if (!cumple(lista[i], i)) continue;
    let j = i;
    while (j + 1 < lista.length && cumple(lista[j + 1], j + 1)) j++;
    tramos.push([i, j]);
    i = j;
  }
  return tramos;
}
const textoTramos = (tramos, max = 6) => tramos.slice(0, max).map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(", ") + (tramos.length > max ? "…" : "");

// ----- Estadística: t de Student (para el intervalo de Welch) y chi-cuadrado con 1 grado de libertad -----
function lnGamma(x) {   // Lanczos
  const g = [76.18009172947146, -86.50532032941677, 24.01409824083091, -1.231739572450155, 0.1208650973866179e-2, -0.5395239384953e-5];
  let y = x, tmp = x + 5.5, ser = 1.000000000190015;
  tmp -= (x + 0.5) * Math.log(tmp);
  for (const c of g) ser += c / ++y;
  return -tmp + Math.log(2.5066282746310005 * ser / x);
}
function betaIncompleta(a, b, x) {   // regularizada, I_x(a, b), por fracción continua
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const frente = Math.exp(lnGamma(a + b) - lnGamma(a) - lnGamma(b) + a * Math.log(x) + b * Math.log(1 - x));
  const fraccion = (a, b, x) => {
    let c = 1, d = 1 - (a + b) * x / (a + 1);
    d = 1 / (Math.abs(d) < 1e-30 ? 1e-30 : d);
    let h = d;
    for (let m = 1; m <= 200; m++) {
      const m2 = 2 * m;
      for (const aa of [m * (b - m) * x / ((a + m2 - 1) * (a + m2)), -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))]) {
        d = 1 + aa * d; d = 1 / (Math.abs(d) < 1e-30 ? 1e-30 : d);
        c = 1 + aa / c; if (Math.abs(c) < 1e-30) c = 1e-30;
        h *= d * c;
      }
      if (Math.abs(d * c - 1) < 1e-12) break;
    }
    return h;
  };
  return x < (a + 1) / (a + b + 2) ? frente * fraccion(a, b, x) / a : 1 - frente * fraccion(b, a, 1 - x) / b;
}
const colaT = (t, gl) => betaIncompleta(gl / 2, 0.5, gl / (gl + t * t));   // P(|T| > t)
function cuantilT975(gl) {   // el t con P(|T| > t) = 0,05
  let lo = 0, hi = 1000;
  for (let k = 0; k < 100; k++) { const m = (lo + hi) / 2; if (colaT(m, gl) > 0.05) lo = m; else hi = m; }
  return (lo + hi) / 2;
}
function erfc(x) {   // Numerical Recipes (error < 1,2e-7)
  const z = Math.abs(x), t = 1 / (1 + 0.5 * z);
  const r = t * Math.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 + t * (0.27886807
    + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))));
  return x >= 0 ? r : 2 - r;
}

const mediaDe = (v) => v.reduce((a, b) => a + b, 0) / v.length;
const varianzaDe = (v) => { const m = mediaDe(v); return v.reduce((a, b) => a + (b - m) ** 2, 0) / (v.length - 1); };

// Diferencia de medias (grupo 1 − grupo 0) con su intervalo del 95 % de Welch (varianzas distintas)
function welch(unos, ceros) {
  if (unos.length < 2 || ceros.length < 2) return null;
  const v1 = varianzaDe(unos) / unos.length, v0 = varianzaDe(ceros) / ceros.length;
  const diferencia = mediaDe(unos) - mediaDe(ceros);
  const se = Math.sqrt(v1 + v0);
  if (se === 0) return { diferencia, inferior: diferencia, superior: diferencia, gl: null };
  const gl = (v1 + v0) ** 2 / (v1 ** 2 / (unos.length - 1) + v0 ** 2 / (ceros.length - 1));
  const t = cuantilT975(gl);
  return { diferencia, inferior: diferencia - t * se, superior: diferencia + t * se, gl };
}

// Chi-cuadrado de una tabla 2 x 2 (sin corrección de Yates): [[a, b], [c, d]]
function chiCuadrado2x2(a, b, c, d) {
  const n = a + b + c + d, filas = [a + b, c + d], columnas = [a + c, b + d];
  if (filas.includes(0) || columnas.includes(0)) return null;
  const chi = n * (a * d - b * c) ** 2 / (filas[0] * filas[1] * columnas[0] * columnas[1]);
  const esperadoMinimo = Math.min(...filas.flatMap((f) => columnas.map((col) => f * col / n)));
  return { chi, p: erfc(Math.sqrt(chi / 2)), esperadoMinimo };
}

// ----- Lo que se calcula con la dummy y la explicada -----
function analizarDummy(d, obj) {
  const n = obj.n, yd = d.manual.y;
  const grupo = Array.from({ length: n }, (_, i) => (i < yd.length ? yd[i] : null));
  const sinValor = tramosDonde(grupo, (v) => v === null);
  const grupos = [1, 0].map((g) => {
    const filas = grupo.map((v, i) => (v === g ? i : -1)).filter((i) => i >= 0);
    const conocidos = filas.filter((i) => !obj.objetivo[i]).map((i) => obj.y[i]);
    const quitados = filas.filter((i) => obj.quitado[i] && obj.y[i] !== null).length;
    const faltaban = filas.filter((i) => obj.y[i] === null).length;
    return { g, puntos: filas.length, conocidos, quitados, faltaban, aImputar: filas.filter((i) => obj.objetivo[i]).length };
  });
  // los que de verdad faltan (no los quitados para probar), por grupo
  const [g1, g0] = grupos;
  const faltan = { 1: g1.faltaban, 0: g0.faltaban };
  const conDato = { 1: g1.puntos - g1.faltaban, 0: g0.puntos - g0.faltaban };
  const enConocidos = new Set(grupo.filter((v, i) => v !== null && !obj.objetivo[i]));   // valores de la dummy donde se conoce la explicada
  return {
    n, nd: yd.length, sinValor, grupos, enConocidos,
    sinGrupoAImputar: grupo.filter((v, i) => v === null && obj.objetivo[i]).length,
    welch: welch(g1.conocidos, g0.conocidos),
    chi: faltan[1] + faltan[0] > 0 ? chiCuadrado2x2(faltan[1], conDato[1], faltan[0], conDato[0]) : null,
    hayFaltantes: faltan[1] + faltan[0] > 0,
  };
}

// ----- Montaje -----
function montarDummy() {
  const raiz = document.createElement("div");
  raiz.className = "exp";
  raiz.innerHTML = `
    <aside class="exp-lateral caja">
      <h3 class="caja-titulo">Dummies</h3>
      <ul class="exp-series dum-lista" id="dum-lista"></ul>
      <p class="ayuda" id="dum-ninguna" hidden>No hay ninguna dummy en el proyecto.</p>
      <button type="button" id="dum-crear">Crear una dummy</button>
    </aside>
    <section class="exp-principal">
      <div class="exp-aviso" id="dum-sin-explicada" hidden>
        <span>Primero elige la variable explicada: hace falta para comprobar la dummy.</span>
        <button type="button" id="dum-ir-explicada">Elegir la variable explicada</button>
      </div>
      <div id="dum-trabajo" class="exp-columna">
        <div class="caja">
          <h3 class="caja-titulo">Cómo se usa</h3>
          <div class="dum-modos" role="radiogroup" aria-label="Cómo se usa la dummy">
            <label class="dum-modo"><input type="radio" name="dum-modo" value="explicativa">
              <span><strong>Como explicativa (cambio de nivel)</strong>
              <small>La regresión, el EM y la imputación múltiple la añaden a sus explicativas y estiman cuánto cambia el nivel cuando vale 1, con todos los datos. Los métodos sin explicativas no la usan.</small></span>
            </label>
            <label class="dum-modo"><input type="radio" name="dum-modo" value="separar">
              <span><strong>Separar por grupos</strong>
              <small>Todos los métodos imputan cada grupo por separado, solo con sus propios datos: los modelos se ajustan antes y después del cambio, y las interpolaciones y medias móviles no lo cruzan.</small></span>
            </label>
          </div>
        </div>
        <div class="caja">
          <h3 class="caja-titulo">Comprobación</h3>
          <ul class="dum-checks" id="dum-checks"></ul>
        </div>
        <div class="caja">
          <h3 class="caja-titulo">Grupos</h3>
          <div class="sel-tabla-caja"><table class="sel-tabla dum-tabla" id="dum-grupos"></table></div>
        </div>
        <div class="caja">
          <h3 class="caja-titulo">¿Cambia la explicada entre grupos?</h3>
          <div id="dum-grafica"></div>
          <p class="dum-resultado" id="dum-welch"></p>
        </div>
        <div class="caja">
          <h3 class="caja-titulo">¿Faltan más datos en un grupo?</h3>
          <p class="dum-resultado" id="dum-chi"></p>
        </div>
      </div>
    </section>`;
  const q = (sel) => raiz.querySelector(sel);
  dum.ui = {
    raiz, lista: q("#dum-lista"), ninguna: q("#dum-ninguna"), crear: q("#dum-crear"), sinExplicada: q("#dum-sin-explicada"),
    trabajo: q("#dum-trabajo"), checks: q("#dum-checks"), grupos: q("#dum-grupos"), grafica: q("#dum-grafica"), welch: q("#dum-welch"), chi: q("#dum-chi"),
  };
  q("#dum-ir-explicada").addEventListener("click", () => irAPestanaImputacion("explicada"));
  dum.ui.crear.addEventListener("click", () => { irAFase("series"); elegirClase("dummy"); });
  dum.ui.lista.addEventListener("click", (e) => {
    const li = e.target.closest("li[data-id]");
    if (!li) return;
    const id = li.dataset.id === "" ? null : Number(li.dataset.id);
    imputacion.dummy = { serieId: id, modo: modoDummy() };
    programarEstadoProyecto();
    actualizarDummy();
  });
  raiz.querySelector(".dum-modos").addEventListener("change", (e) => {
    imputacion.dummy = { serieId: imputacion.dummy ? imputacion.dummy.serieId : null, modo: e.target.value };
    programarEstadoProyecto();
    actualizarDummy();
  });
  dum.ui.lista.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.closest("li[data-id]")) { e.preventDefault(); e.target.click(); } });
  dum.ui.checks.addEventListener("click", (e) => { if (e.target.closest("#dum-rellenar")) rellenarDummy(); });
  return raiz;
}

// Rellena los valores que le faltan a la dummy con el anterior (y los del principio, con el primero que haya).
// Cambia la serie en la fase Series; una dummy con reglas pasa a ser escrita (deja de seguir su regla).
function rellenarDummy() {
  const d = dummyElegida();
  if (!d) return;
  const y = d.manual.y;
  const primero = y.find((v) => v !== null);
  if (primero === undefined) return;
  let anterior = primero;
  d.manual.y = y.map((v) => (v === null ? anterior : (anterior = v)));
  if (d.origen === "reglas") { d.origen = "escribir"; delete d.reglas; }
  recalcularManual(d);
  if (activa === d) aplicarSerie(d);
  renderPestanas();
  programarEstadoProyecto();
  actualizarDummy();
}

async function actualizarDummy() {
  if (!dum.ui.lista || !dum.ui.lista.isConnected) return;
  guardarActiva();
  const c = colores();
  const dummies = seriesDeClase("dummy");
  const elegida = dummyElegida();
  if (imputacion.dummy && imputacion.dummy.serieId !== null && !elegida) imputacion.dummy = { serieId: null, modo: modoDummy() };   // ya no existe
  for (const radio of dum.ui.raiz.querySelectorAll('input[name="dum-modo"]')) radio.checked = radio.value === modoDummy();
  // la lista: "Sin dummy" y cada una
  dum.ui.lista.replaceChildren();
  const item = (id, nombre, detalle, color) => {
    const li = document.createElement("li");
    li.className = "exp-serie dum-opcion" + ((elegida ? elegida.id : null) === id ? " usada" : "");
    li.dataset.id = id === null ? "" : id;
    li.tabIndex = 0;
    li.setAttribute("role", "radio");
    li.setAttribute("aria-checked", (elegida ? elegida.id : null) === id);
    const punto = color ? crearPunto(color) : document.createElement("span");
    const texto = document.createElement("div");
    const fuerte = document.createElement("strong");
    fuerte.textContent = nombre;
    const pequeno = document.createElement("small");
    pequeno.textContent = detalle;
    texto.append(fuerte, pequeno);
    li.append(punto, texto);
    dum.ui.lista.append(li);
  };
  item(null, "Sin dummy", "Todos los puntos juntos");
  for (const d of dummies) {
    const unos = d.manual.y.filter((v) => v === 1).length;
    item(d.id, nombreDe(d), `${d.manual.y.length} puntos · ${unos} con 1`, d.color);
  }
  dum.ui.ninguna.hidden = dummies.length > 0;
  dum.ui.crear.hidden = dummies.length > 0;

  const explicada = serieExplicada();
  if (explicada) await asegurarDatos(explicada);
  if (!dum.ui.lista.isConnected) return;
  const obj = objetivoDeExplicada();
  dum.ui.sinExplicada.hidden = Boolean(obj) || !elegida;
  dum.ui.trabajo.hidden = !obj || !elegida;
  if (!obj || !elegida) { try { Plotly.purge(dum.ui.grafica); } catch { /* nada que borrar */ } return; }

  const a = analizarDummy(elegida, obj);
  pintarChecksDummy(elegida, a);
  pintarGruposDummy(a);
  pintarGraficaDummy(elegida, obj, c);
  pintarPruebasDummy(a);
}

const lineaCheck = (nivel, texto) => {
  const li = document.createElement("li");
  li.className = `dum-check ${nivel}`;
  li.textContent = (nivel === "ok" ? "✓ " : "⚠ ") + texto;
  return li;
};

function pintarChecksDummy(d, a) {
  const lista = dum.ui.checks;
  lista.replaceChildren();
  if (a.nd === a.n) lista.append(lineaCheck("ok", `Tiene los mismos puntos que la explicada (${a.n}).`));
  else if (a.nd > a.n) lista.append(lineaCheck("aviso", `Tiene ${a.nd} puntos y la explicada ${a.n}: solo se usan los ${a.n} primeros.`));
  else lista.append(lineaCheck("aviso", `Tiene ${a.nd} puntos y la explicada ${a.n}: desde el punto ${a.nd}, los puntos no tienen grupo.`));
  const huecos = a.sinValor.filter(([x]) => x < a.nd);
  if (!huecos.length) lista.append(lineaCheck("ok", "No le falta ningún valor."));
  else {
    const k = huecos.reduce((s, [x, y]) => s + y - x + 1, 0);
    const li = lineaCheck("aviso", `Le ${k === 1 ? "falta 1 valor" : `faltan ${k} valores`} (${textoTramos(huecos)}): esos puntos no tienen grupo`
      + (a.sinGrupoAImputar ? `, y ${a.sinGrupoAImputar === 1 ? "1 que hay que imputar se quedará" : `${a.sinGrupoAImputar} que hay que imputar se quedarán`} sin imputar.` : "."));
    const boton = document.createElement("button");
    boton.type = "button";
    boton.id = "dum-rellenar";
    boton.textContent = "Rellenar con el valor anterior";
    boton.title = "Cambia la dummy en la fase Series" + (d.origen === "reglas" ? ". Como es una dummy con reglas, pasa a ser escrita y deja de seguir su regla." : ".");
    li.append(" ", boton);
    lista.append(li);
  }
  const [g1, g0] = a.grupos;
  if (!g1.puntos || !g0.puntos) lista.append(lineaCheck("aviso", `Solo tiene ${g1.puntos ? "unos" : "ceros"}: no separa nada.`));
  else lista.append(lineaCheck("ok", "Tiene los dos grupos."));
  if (modoDummy() === "explicativa") {
    if (g1.puntos && g0.puntos && a.enConocidos.size === 1) {
      const v = [...a.enConocidos][0];
      lista.append(lineaCheck("aviso", `En los datos conocidos de la explicada la dummy siempre vale ${v}: los modelos no pueden estimar el cambio y la van a ignorar.`));
    }
    if (!imputacion.explicativas.length) lista.append(lineaCheck("aviso", "Como explicativa solo la usan los métodos con explicativas: elige alguna en la pestaña 3 (o usa «Separar por grupos»)."));
    return;
  }
  for (const g of a.grupos) {
    if (g.aImputar && g.conocidos.length < MIN_POR_GRUPO) {
      lista.append(lineaCheck("aviso", `El grupo ${g.g} tiene que imputar ${g.aImputar} ${g.aImputar === 1 ? "punto" : "puntos"} con solo ${g.conocidos.length} ${g.conocidos.length === 1 ? "dato conocido" : "datos conocidos"}: es poco para que un método sea fiable.`));
    }
  }
}

function pintarGruposDummy(a) {
  const t = dum.ui.grupos;
  t.innerHTML = `<thead><tr><th>Grupo</th><th>Puntos</th><th title="Datos de la explicada que ven los métodos">Conocidos</th><th title="Los que quitaste en la pestaña 1 para medir el error">Quitados para probar</th><th title="Los que ya le faltaban a la explicada">Le faltaban</th></tr></thead><tbody></tbody>`;
  const cuerpo = t.querySelector("tbody");
  for (const g of a.grupos) {
    const fila = cuerpo.insertRow();
    for (const v of [`Dummy = ${g.g}`, g.puntos, g.conocidos.length, g.quitados, g.faltaban]) fila.insertCell().textContent = v;
  }
  const sinGrupo = a.n - a.grupos[0].puntos - a.grupos[1].puntos;
  if (sinGrupo) {
    const fila = cuerpo.insertRow();
    for (const v of ["Sin grupo", sinGrupo, "", "", ""]) fila.insertCell().textContent = v;
  }
}

function pintarGraficaDummy(d, obj, c) {
  const x = obj.y.map((_, i) => i);
  const grupoDe = (i) => (i < d.manual.y.length ? d.manual.y[i] : null);
  const puntos = (g) => obj.y.map((v, i) => (grupoDe(i) === g && !obj.objetivo[i] ? v : null));
  const trazas = [
    { x, y: obj.y.map((v, i) => (obj.objetivo[i] ? null : v)), type: "scatter", mode: "lines", name: nombreDe(obj.serie), line: { color: c.axis, width: 1 }, hoverinfo: "skip" },
    { x, y: puntos(1), type: "scatter", mode: "markers", name: "Dummy = 1", marker: { color: colorDe(d, c), size: 5 }, hovertemplate: "<b>%{y:.2f}</b> · punto %{x}<extra>dummy = 1</extra>" },
    { x, y: puntos(0), type: "scatter", mode: "markers", name: "Dummy = 0", marker: { color: c.muted, size: 5 }, hovertemplate: "<b>%{y:.2f}</b> · punto %{x}<extra>dummy = 0</extra>" },
  ];
  const eje = (texto) => ({ title: { text: texto, font: { color: c.muted, size: 12 }, standoff: 8 }, gridcolor: c.grid, zeroline: false, linecolor: c.axis, tickfont: { color: c.muted, size: 11 }, ticks: "", automargin: true });
  Plotly.react(dum.ui.grafica, trazas, {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { family: c.fuente, color: c.ink2 },
    margin: { t: 8, r: 12, b: 8, l: 56 }, height: 300,
    xaxis: { ...eje("Punto"), showline: true, showgrid: false }, yaxis: { ...eje("Valor"), showline: false },
    hovermode: "closest", showlegend: true, legend: { orientation: "h", x: 0, y: 1.12, font: { color: c.ink2, size: 12 } },
    hoverlabel: { bgcolor: c.surface, bordercolor: c.axis, font: { color: c.ink, family: c.fuente, size: 13 } },
  }, { responsive: true, displaylogo: false, displayModeBar: false });
}

const cifraDum = (v, dec = 2) => v.toLocaleString("es-ES", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const textoPDummy = (p) => (p < 0.001 ? "p < 0,001" : `p = ${cifraDum(p, 3)}`);

function pintarPruebasDummy(a) {
  const [g1, g0] = a.grupos;
  const w = a.welch;
  const tabla = (g) => g.conocidos.length ? `media ${cifraDum(mediaDe(g.conocidos))}${g.conocidos.length > 1 ? `, desviación ${cifraDum(Math.sqrt(varianzaDe(g.conocidos)))}` : ""} (${g.conocidos.length} datos)` : "sin datos conocidos";
  dum.ui.welch.replaceChildren();
  const lineas = [`Dummy = 1: ${tabla(g1)}.`, `Dummy = 0: ${tabla(g0)}.`];
  if (w) {
    const claro = w.inferior > 0 || w.superior < 0;
    lineas.push(`Diferencia de medias (1 − 0): ${cifraDum(w.diferencia)}, con un intervalo del 95 % de ${cifraDum(w.inferior)} a ${cifraDum(w.superior)} (Welch). `
      + (claro ? "El intervalo no incluye el 0: la explicada es distinta en cada grupo." : "El intervalo incluye el 0: no se ve una diferencia clara entre los grupos."));
  } else {
    lineas.push("Hacen falta al menos 2 datos conocidos en cada grupo para comparar las medias.");
  }
  for (const l of lineas) { const p = document.createElement("span"); p.textContent = l; dum.ui.welch.append(p); }
  const nota = document.createElement("small");
  nota.className = "ayuda";
  nota.textContent = "Orientativo: en una serie temporal los puntos seguidos no son independientes, y el intervalo sale más estrecho de lo que debería.";
  dum.ui.welch.append(nota);

  const ch = a.chi;
  dum.ui.chi.replaceChildren();
  const lineasChi = [];
  if (!a.hayFaltantes) lineasChi.push("A la explicada no le falta ningún dato (aparte de los que quitaste para probar): no hay nada que comparar.");
  else if (!ch) lineasChi.push("Todos los datos que faltan, o todos los que hay, están en un mismo grupo: no se puede calcular.");
  else {
    lineasChi.push(`Le faltaban ${g1.faltaban} de ${g1.puntos} puntos con dummy = 1 y ${g0.faltaban} de ${g0.puntos} con dummy = 0.`);
    lineasChi.push(`Chi-cuadrado = ${cifraDum(ch.chi)}, ${textoPDummy(ch.p)}. ` + (ch.p < 0.05
      ? "Faltan más datos en un grupo que en otro: que falte un dato depende de la dummy."
      : "No hay indicios de que falten más datos en un grupo que en otro."));
    if (ch.esperadoMinimo < 5) lineasChi.push("Ojo: hay pocos datos faltantes (algún valor esperado de la tabla es menor que 5) y la prueba es poco fiable.");
  }
  for (const l of lineasChi) { const p = document.createElement("span"); p.textContent = l; dum.ui.chi.append(p); }
}
