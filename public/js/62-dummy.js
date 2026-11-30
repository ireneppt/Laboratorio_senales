// Imputación, pestaña 2: variables dummy.
// ----- Pestaña 2: Variables dummy -----
// Una dummy (pestaña «Dummy» de la fase Series) dice a qué categoría pertenece cada punto: antes/después de la COVID
// (0 y 1), el país en una serie con varios países seguidos, el trimestre… Se pueden elegir varias, y cada una se usa de
// una de dos formas (el cálculo está en Python: senales/imputacion/ejecutar.py):
//   - "nivel" (nivel propio): los modelos (regresión, EM, imputación múltiple) la añaden a sus explicativas, una
//     columna por categoría: cada categoría tiene su nivel y la relación con las demás explicativas se estima con todos
//     los datos juntos; los métodos sin explicativas no la usan;
//   - "separar": todos los métodos imputan cada categoría por separado, solo con sus propios datos (con varias en
//     «separar», cada combinación de categorías es un grupo).
// Para cada dummy elegida se comprueba que vale (longitud, puntos sin categoría, categorías sin datos), se cuenta qué
// hay en cada categoría y se mira si la explicada cambia entre categorías (Welch con dos, ANOVA con más) y si sus datos
// faltantes caen más en unas que en otras (chi-cuadrado). En el proyecto se guardan las dummy elegidas y sus modos.
const dum = { ui: {} };
const MIN_POR_GRUPO = 5;   // por debajo, una categoría tiene muy pocos datos conocidos para imputar con ellos
const MODOS_DUMMY = ["nivel", "separar"];

// Las dummy elegidas: [{ serieId, modo }]. Un proyecto anterior guardaba una sola (imputacion.dummy, con los modos
// "explicativa" o "separar"): se pasa a la lista.
function eleccionDummies() {
  if (!Array.isArray(imputacion.dummies)) {
    const vieja = imputacion.dummy;
    imputacion.dummies = vieja && vieja.serieId != null ? [{ serieId: vieja.serieId, modo: vieja.modo === "separar" ? "separar" : "nivel" }] : [];
  }
  delete imputacion.dummy;
  return imputacion.dummies;
}
// Las elegidas que siguen existiendo, con su serie: [{ serie, modo }]
const dummiesElegidas = () => eleccionDummies().map((d) => ({ serie: series.find((x) => x.id === d.serieId && esDummy(x)), modo: MODOS_DUMMY.includes(d.modo) ? d.modo : "nivel" })).filter((d) => d.serie);
const nivelesDe = (s) => s.niveles || NIVELES_BINARIOS;

// Lo que se manda al imputar: cada dummy a la longitud de la explicada (sin valor = sin categoría), con su modo y los
// nombres de sus categorías. undefined si no hay ninguna: así no viaja en la petición.
function categoricasParaPeticion(n) {
  const elegidas = dummiesElegidas();
  if (!elegidas.length) return undefined;
  return elegidas.map(({ serie, modo }) => ({ valores: Array.from({ length: n }, (_, i) => (i < serie.manual.y.length ? serie.manual.y[i] : null)), modo, niveles: nivelesDe(serie) }));
}
// En palabras, para los avisos y el resumen del procedimiento
const textoModoDummy = (modo) => (modo === "separar" ? "separando por categorías" : "con nivel propio en los modelos");
const describirDummies = () => dummiesElegidas().map(({ serie, modo }) => `${nombreDe(serie)} (${nivelesDe(serie).length} categorías, ${textoModoDummy(modo)})`).join("; ");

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

// ----- Estadística: t de Student (intervalo de Welch), F (ANOVA) y chi-cuadrado -----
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

// Cola superior de la chi-cuadrado (gamma incompleta regularizada Q(a, x), Numerical Recipes)
function gammaQ(a, x) {
  if (x <= 0) return 1;
  if (x < a + 1) {   // serie de P
    let suma = 1 / a, termino = 1 / a;
    for (let n = 1; n < 500; n++) { termino *= x / (a + n); suma += termino; if (Math.abs(termino) < Math.abs(suma) * 1e-14) break; }
    return 1 - suma * Math.exp(-x + a * Math.log(x) - lnGamma(a));
  }
  let b = x + 1 - a, c = 1e30, d = 1 / b, h = d;   // fracción continua de Q
  for (let i = 1; i < 500; i++) {
    const an = -i * (i - a);
    b += 2;
    d = an * d + b; if (Math.abs(d) < 1e-30) d = 1e-30;
    c = b + an / c; if (Math.abs(c) < 1e-30) c = 1e-30;
    d = 1 / d;
    const del = d * c;
    h *= del;
    if (Math.abs(del - 1) < 1e-14) break;
  }
  return Math.exp(-x + a * Math.log(x) - lnGamma(a)) * h;
}

// ANOVA de un factor: ¿cambia la media entre categorías? (con 3 o más; con 2, Welch)
function anova(grupos) {
  const validos = grupos.filter((g) => g.length >= 2);
  const k = validos.length, N = validos.reduce((s, g) => s + g.length, 0);
  if (k < 2 || N - k < 1) return null;
  const total = mediaDe(validos.flat());
  const entre = validos.reduce((s, g) => s + g.length * (mediaDe(g) - total) ** 2, 0);
  const dentro = validos.reduce((s, g) => { const m = mediaDe(g); return s + g.reduce((a, v) => a + (v - m) ** 2, 0); }, 0);
  if (dentro === 0) return { F: Infinity, p: 0, gl1: k - 1, gl2: N - k };
  const F = (entre / (k - 1)) / (dentro / (N - k));
  return { F, p: betaIncompleta((N - k) / 2, (k - 1) / 2, (N - k) / ((N - k) + (k - 1) * F)), gl1: k - 1, gl2: N - k };
}

// Chi-cuadrado de «falta o no» × categoría (k × 2, sin corrección)
function chiCuadradoCategorias(faltan, conDato) {
  const k = faltan.length, totalFaltan = faltan.reduce((a, b) => a + b, 0), totalCon = conDato.reduce((a, b) => a + b, 0), n = totalFaltan + totalCon;
  const filas = faltan.map((f, i) => f + conDato[i]);
  if (!totalFaltan || !totalCon || filas.some((f) => f === 0) || k < 2) return null;
  let chi = 0, esperadoMinimo = Infinity;
  for (let i = 0; i < k; i++) for (const [obs, col] of [[faltan[i], totalFaltan], [conDato[i], totalCon]]) {
    const esperado = filas[i] * col / n;
    esperadoMinimo = Math.min(esperadoMinimo, esperado);
    chi += (obs - esperado) ** 2 / esperado;
  }
  return { chi, gl: k - 1, p: gammaQ((k - 1) / 2, chi / 2), esperadoMinimo };
}

// ----- Lo que se calcula con una dummy y la explicada -----
function analizarDummy(d, obj) {
  const n = obj.n, yd = d.manual.y, niveles = nivelesDe(d);
  const codigo = Array.from({ length: n }, (_, i) => (i < yd.length ? yd[i] : null));
  const categorias = niveles.map((nombre, g) => {
    const filas = codigo.map((v, i) => (v === g ? i : -1)).filter((i) => i >= 0);
    const conocidos = filas.filter((i) => !obj.objetivo[i]).map((i) => obj.y[i]);
    return { g, nombre, puntos: filas.length, conocidos, quitados: filas.filter((i) => obj.quitado[i] && obj.y[i] !== null).length,
      faltaban: filas.filter((i) => obj.y[i] === null).length, aImputar: filas.filter((i) => obj.objetivo[i]).length };
  });
  const presentes = categorias.filter((c) => c.puntos > 0);
  return {
    n, nd: yd.length, categorias, presentes,
    sinValor: tramosDonde(codigo, (v) => v === null).filter(([x]) => x < yd.length),
    sinGrupoAImputar: codigo.filter((v, i) => v === null && obj.objetivo[i]).length,
    welch: presentes.length === 2 ? welch(presentes[1].conocidos, presentes[0].conocidos) : null,
    anova: presentes.length > 2 ? anova(presentes.map((c) => c.conocidos)) : null,
    chi: chiCuadradoCategorias(presentes.map((c) => c.faltaban), presentes.map((c) => c.puntos - c.faltaban)),
    hayFaltantes: presentes.some((c) => c.faltaban > 0),
  };
}

// ----- Montaje -----
function montarDummy() {
  const raiz = document.createElement("div");
  raiz.className = "exp";
  raiz.innerHTML = `
    <aside class="exp-lateral caja">
      <h3 class="caja-titulo">Dummies</h3>
      <p class="ayuda" id="dum-ayuda-lista">Marca las que quieras usar; puedes usar varias a la vez.</p>
      <ul class="exp-series dum-lista" id="dum-lista"></ul>
      <p class="ayuda" id="dum-ninguna" hidden>No hay ninguna dummy en el proyecto.</p>
      <button type="button" id="dum-crear">Crear una dummy</button>
    </aside>
    <section class="exp-principal">
      <div class="exp-aviso" id="dum-sin-explicada" hidden>
        <span>Primero elige la variable explicada: hace falta para comprobar las dummy.</span>
        <button type="button" id="dum-ir-explicada">Elegir la variable explicada</button>
      </div>
      <p class="ayuda dum-vacio" id="dum-vacio" hidden>No has elegido ninguna dummy: se imputa sin ellas.</p>
      <p class="dum-combinadas" id="dum-combinadas" hidden></p>
      <div id="dum-trabajo" class="exp-columna"></div>
    </section>`;
  const q = (sel) => raiz.querySelector(sel);
  dum.ui = { raiz, lista: q("#dum-lista"), ninguna: q("#dum-ninguna"), crear: q("#dum-crear"), sinExplicada: q("#dum-sin-explicada"), vacio: q("#dum-vacio"), combinadas: q("#dum-combinadas"), trabajo: q("#dum-trabajo"), graficas: [] };
  q("#dum-ir-explicada").addEventListener("click", () => irAPestanaImputacion("explicada"));
  dum.ui.crear.addEventListener("click", () => { irAFase("series"); elegirClase("dummy"); });
  const alternar = (id) => {
    const lista = eleccionDummies();
    imputacion.dummies = lista.some((d) => d.serieId === id) ? lista.filter((d) => d.serieId !== id) : [...lista, { serieId: id, modo: "nivel" }];
    programarEstadoProyecto();
    actualizarDummy();
  };
  dum.ui.lista.addEventListener("click", (e) => { const li = e.target.closest("li[data-id]"); if (li) alternar(Number(li.dataset.id)); });
  dum.ui.lista.addEventListener("keydown", (e) => { const li = e.target.closest("li[data-id]"); if (li && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); alternar(Number(li.dataset.id)); } });
  dum.ui.trabajo.addEventListener("change", (e) => {
    const radio = e.target.closest("input[data-modo-de]");
    if (!radio) return;
    const id = Number(radio.dataset.modoDe);
    imputacion.dummies = eleccionDummies().map((d) => (d.serieId === id ? { ...d, modo: radio.value } : d));
    programarEstadoProyecto();
    actualizarDummy();
  });
  dum.ui.trabajo.addEventListener("click", (e) => { const b = e.target.closest("button[data-rellenar]"); if (b) rellenarDummy(Number(b.dataset.rellenar)); });
  return raiz;
}

// Rellena los puntos sin categoría de una dummy con la anterior (y los del principio, con la primera que haya).
// Cambia la serie en la fase Series; una dummy con reglas pasa a ser escrita (deja de seguir su regla).
function rellenarDummy(id) {
  const d = series.find((x) => x.id === id && esDummy(x));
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
  imputacion.dummies = eleccionDummies().filter((d) => dummies.some((x) => x.id === d.serieId));   // las que ya no existen, fuera
  const elegidas = dummiesElegidas();
  // la lista: cada dummy, marcada si está elegida
  dum.ui.lista.replaceChildren();
  for (const d of dummies) {
    const usada = elegidas.some((e) => e.serie === d);
    const li = document.createElement("li");
    li.className = "exp-serie dum-opcion" + (usada ? " usada" : "");
    li.dataset.id = d.id;
    li.tabIndex = 0;
    li.setAttribute("role", "checkbox");
    li.setAttribute("aria-checked", usada);
    const texto = document.createElement("div");
    const fuerte = document.createElement("strong");
    fuerte.textContent = nombreDe(d);
    const pequeno = document.createElement("small");
    const niv = nivelesDe(d);
    pequeno.textContent = esBinaria(d) ? `${d.manual.y.length} puntos · 0 y 1` : `${d.manual.y.length} puntos · ${niv.length} categorías: ${niv.slice(0, 3).join(", ")}${niv.length > 3 ? "…" : ""}`;
    texto.append(fuerte, pequeno);
    li.append(crearPunto(d.color), texto);
    dum.ui.lista.append(li);
  }
  dum.ui.ninguna.hidden = dummies.length > 0;
  dum.ui.crear.hidden = dummies.length > 0;

  const explicada = serieExplicada();
  if (explicada) await asegurarDatos(explicada);
  if (!dum.ui.lista.isConnected) return;
  const obj = objetivoDeExplicada();
  for (const g of dum.ui.graficas) { try { Plotly.purge(g); } catch { /* ya no está */ } }
  dum.ui.graficas = [];
  dum.ui.trabajo.replaceChildren();
  dum.ui.sinExplicada.hidden = Boolean(obj) || !elegidas.length;
  dum.ui.vacio.hidden = elegidas.length > 0;
  const separadas = elegidas.filter((e) => e.modo === "separar");
  dum.ui.combinadas.hidden = separadas.length < 2;
  if (separadas.length >= 2) dum.ui.combinadas.textContent = `Separando por ${separadas.map((e) => nombreDe(e.serie)).join(" y ")} a la vez: cada combinación de sus categorías se imputa por separado.`;
  if (!obj) return;
  for (const e of elegidas) dum.ui.trabajo.append(cajaDummy(e, analizarDummy(e.serie, obj), obj, c));
}

const lineaCheck = (nivel, texto) => {
  const li = document.createElement("li");
  li.className = `dum-check ${nivel}`;
  li.textContent = (nivel === "ok" ? "✓ " : "⚠ ") + texto;
  return li;
};
const cifraDum = (v, dec = 2) => v.toLocaleString("es-ES", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const textoPDummy = (p) => (p < 0.001 ? "p < 0,001" : `p = ${cifraDum(p, 3)}`);

// La caja de una dummy elegida: modo, comprobación, categorías, gráfica y pruebas
function cajaDummy({ serie: d, modo }, a, obj, c) {
  const caja = document.createElement("div");
  caja.className = "caja dum-caja";
  const cab = document.createElement("div");
  cab.className = "caja-cab";
  const titulo = document.createElement("h3");
  titulo.className = "caja-titulo";
  titulo.textContent = `${nombreDe(d)} · ${nivelesDe(d).length} categorías`;
  const modos = document.createElement("div");
  modos.className = "dum-modos-fila";
  modos.setAttribute("role", "radiogroup");
  for (const [valor, texto, ayuda] of [["nivel", "Nivel propio", "Los modelos (regresión, EM, imputación múltiple) la usan como explicativa: cada categoría con su nivel y la relación con las demás explicativas común a todas. Los métodos sin explicativas no la usan."],
    ["separar", "Separar", "Todos los métodos imputan cada categoría por separado, solo con sus propios datos; las interpolaciones y medias móviles no cruzan de una a otra."]]) {
    const l = document.createElement("label");
    l.className = "dum-modo-op" + (modo === valor ? " activa" : "");
    l.title = ayuda;
    const r = document.createElement("input");
    r.type = "radio";
    r.name = `dum-modo-${d.id}`;
    r.value = valor;
    r.dataset.modoDe = d.id;
    r.checked = modo === valor;
    l.append(r, " " + texto);
    modos.append(l);
  }
  cab.append(titulo, modos);
  caja.append(cab);
  const nota = document.createElement("p");
  nota.className = "ayuda dum-nota";
  nota.textContent = modo === "separar" ? "Cada categoría se imputa por separado, solo con sus datos." : "Cada categoría tiene su nivel en los modelos; la relación con las explicativas se estima con todos los datos.";
  caja.append(nota);
  // comprobación
  const lista = document.createElement("ul");
  lista.className = "dum-checks";
  if (a.nd === a.n) lista.append(lineaCheck("ok", `Tiene los mismos puntos que la explicada (${a.n}).`));
  else if (a.nd > a.n) lista.append(lineaCheck("aviso", `Tiene ${a.nd} puntos y la explicada ${a.n}: solo se usan los ${a.n} primeros.`));
  else lista.append(lineaCheck("aviso", `Tiene ${a.nd} puntos y la explicada ${a.n}: desde el punto ${a.nd}, los puntos no tienen categoría.`));
  if (!a.sinValor.length) lista.append(lineaCheck("ok", "Todos los puntos tienen categoría."));
  else {
    const k = a.sinValor.reduce((s, [x, y]) => s + y - x + 1, 0);
    const li = lineaCheck("aviso", `${k === 1 ? "1 punto no tiene" : `${k} puntos no tienen`} categoría (${textoTramos(a.sinValor)})`
      + (a.sinGrupoAImputar ? `; ${a.sinGrupoAImputar === 1 ? "1 que hay que imputar se quedará" : `${a.sinGrupoAImputar} que hay que imputar se quedarán`} sin imputar.` : "."));
    const boton = document.createElement("button");
    boton.type = "button";
    boton.dataset.rellenar = d.id;
    boton.textContent = "Rellenar con la anterior";
    boton.title = "Cambia la dummy en la fase Series" + (d.origen === "reglas" ? ". Como es una dummy con reglas, pasa a ser escrita y deja de seguir su regla." : ".");
    li.append(" ", boton);
    lista.append(li);
  }
  if (a.presentes.length < 2) lista.append(lineaCheck("aviso", "Todos los puntos son de la misma categoría: no separa nada."));
  if (modo === "nivel") {
    const sinDatos = a.presentes.filter((cat) => !cat.conocidos.length);
    for (const cat of sinDatos) lista.append(lineaCheck("aviso", `«${cat.nombre}» no tiene ningún dato conocido de la explicada: toma el nivel medio de las demás categorías.`));
    if (!imputacion.explicativas.length) lista.append(lineaCheck("aviso", "Con nivel propio solo la usan los métodos con explicativas: elige alguna en la pestaña 3, o usa «Separar»."));
  } else {
    for (const cat of a.presentes) {
      if (cat.aImputar && cat.conocidos.length < MIN_POR_GRUPO) lista.append(lineaCheck("aviso", `«${cat.nombre}» tiene que imputar ${cat.aImputar} ${cat.aImputar === 1 ? "punto" : "puntos"} con solo ${cat.conocidos.length} ${cat.conocidos.length === 1 ? "dato conocido" : "datos conocidos"}: es poco para que un método sea fiable.`));
    }
  }
  caja.append(lista);
  // categorías
  const tablaCaja = document.createElement("div");
  tablaCaja.className = "sel-tabla-caja dum-tabla-caja";
  const t = document.createElement("table");
  t.className = "sel-tabla dum-tabla";
  t.innerHTML = `<thead><tr><th>Categoría</th><th>Puntos</th><th title="Datos de la explicada que ven los métodos">Conocidos</th><th title="Los que quitaste en la pestaña 1 para medir el error">Quitados para probar</th><th title="Los que ya le faltaban a la explicada">Le faltaban</th><th>Media</th><th>Desviación</th></tr></thead><tbody></tbody>`;
  const cuerpo = t.querySelector("tbody");
  for (const cat of a.presentes) {
    const fila = cuerpo.insertRow();
    for (const v of [cat.nombre, cat.puntos, cat.conocidos.length, cat.quitados, cat.faltaban,
      cat.conocidos.length ? cifraDum(mediaDe(cat.conocidos)) : "—", cat.conocidos.length > 1 ? cifraDum(Math.sqrt(varianzaDe(cat.conocidos))) : "—"]) fila.insertCell().textContent = v;
  }
  const sinCategoria = a.n - a.presentes.reduce((s, cat) => s + cat.puntos, 0);
  if (sinCategoria) { const fila = cuerpo.insertRow(); for (const v of ["Sin categoría", sinCategoria, "", "", "", "", ""]) fila.insertCell().textContent = v; }
  tablaCaja.append(t);
  caja.append(tablaCaja);
  // gráfica: la explicada, con los puntos de cada categoría en su color
  const g = document.createElement("div");
  g.className = "dum-grafica";
  caja.append(g);
  dum.ui.graficas.push(g);
  // pruebas
  const pruebas = document.createElement("div");
  pruebas.className = "dum-resultado";
  const linea = (texto, clase) => { const s = document.createElement(clase ? "small" : "span"); if (clase) s.className = clase; s.textContent = texto; pruebas.append(s); };
  if (a.welch) {
    const w = a.welch, [c0, c1] = a.presentes;
    const claro = w.inferior > 0 || w.superior < 0;
    linea(`¿Cambia la explicada entre categorías? Diferencia de medias («${c1.nombre}» − «${c0.nombre}»): ${cifraDum(w.diferencia)}, con un intervalo del 95 % de ${cifraDum(w.inferior)} a ${cifraDum(w.superior)} (Welch). `
      + (claro ? "No incluye el 0: la explicada es distinta en cada categoría." : "Incluye el 0: no se ve una diferencia clara."));
  } else if (a.anova) {
    linea(`¿Cambia la explicada entre categorías? ANOVA: F = ${Number.isFinite(a.anova.F) ? cifraDum(a.anova.F) : "∞"}, ${textoPDummy(a.anova.p)}. `
      + (a.anova.p < 0.05 ? "Las medias no son todas iguales: la explicada cambia entre categorías." : "No hay indicios de que la media cambie entre categorías."));
  } else if (a.presentes.length >= 2) linea("Hacen falta al menos 2 datos conocidos en dos categorías para comparar las medias.");
  if (!a.hayFaltantes) linea("¿Faltan más datos en unas categorías? A la explicada no le falta ningún dato (aparte de los que quitaste): no hay nada que comparar.");
  else if (!a.chi) linea("¿Faltan más datos en unas categorías? No se puede calcular: los datos que faltan, o los que hay, están todos en una categoría.");
  else {
    linea(`¿Faltan más datos en unas categorías? Chi-cuadrado = ${cifraDum(a.chi.chi)} (${a.chi.gl} ${a.chi.gl === 1 ? "grado" : "grados"} de libertad), ${textoPDummy(a.chi.p)}. `
      + (a.chi.p < 0.05 ? "Faltan más datos en unas categorías que en otras." : "No hay indicios de que falten más datos en unas que en otras."));
    if (a.chi.esperadoMinimo < 5) linea("Ojo: hay pocos datos faltantes (algún valor esperado de la tabla es menor que 5) y la prueba es poco fiable.", "ayuda");
  }
  linea("Orientativo: en una serie temporal los puntos seguidos no son independientes.", "ayuda");
  caja.append(pruebas);
  requestAnimationFrame(() => pintarGraficaDummy(g, d, obj, c));
  return caja;
}

function pintarGraficaDummy(g, d, obj, c) {
  if (!g.isConnected) return;
  const x = obj.y.map((_, i) => i), niveles = nivelesDe(d);
  const color = (k) => (k < N_COLORES ? c.series[k] : colorInicial(k));
  const trazas = [{ x, y: obj.y.map((v, i) => (obj.objetivo[i] ? null : v)), type: "scatter", mode: "lines", name: nombreDe(obj.serie), line: { color: c.axis, width: 1 }, hoverinfo: "skip", showlegend: false }];
  niveles.forEach((nombre, k) => {
    const y = obj.y.map((v, i) => (i < d.manual.y.length && d.manual.y[i] === k && !obj.objetivo[i] ? v : null));
    if (y.some((v) => v !== null)) trazas.push({ x, y, type: "scatter", mode: "markers", name: nombre, marker: { color: color(k), size: 5 }, hovertemplate: `<b>%{y:.2f}</b> · punto %{x}<extra>${nombre}</extra>` });
  });
  const eje = (texto) => ({ title: { text: texto, font: { color: c.muted, size: 12 }, standoff: 8 }, gridcolor: c.grid, zeroline: false, linecolor: c.axis, tickfont: { color: c.muted, size: 11 }, ticks: "", automargin: true });
  Plotly.react(g, trazas, {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { family: c.fuente, color: c.ink2 },
    margin: { t: 8, r: 12, b: 8, l: 56 }, height: 260,
    xaxis: { ...eje("Punto"), showline: true, showgrid: false }, yaxis: { ...eje("Valor"), showline: false },
    hovermode: "closest", showlegend: true, legend: { orientation: "h", x: 0, y: 1.15, font: { color: c.ink2, size: 12 } },
    hoverlabel: { bgcolor: c.surface, bordercolor: c.axis, font: { color: c.ink, family: c.fuente, size: 13 } },
  }, { responsive: true, displaylogo: false, displayModeBar: false });
}
