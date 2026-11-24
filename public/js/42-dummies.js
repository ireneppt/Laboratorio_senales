// Variables dummy creadas con reglas: escalón (desde un punto en adelante, como la COVID), pulso (entre dos puntos),
// periódica, por tramos o según otra serie.
// La regla se guarda con la serie (s.reglas) y sus ceros y unos, en s.manual.y como en cualquier serie manual: así la
// imputación y el proyecto las tratan igual que una dummy importada o escrita. Al cambiar la regla se recalculan.
// La regla "según otra serie" se recalcula también al abrir la dummy, por si esa serie ha cambiado.

const reglasUI = {
  tipo: document.getElementById("reglas-tipo"),
  cambio: document.getElementById("reglas-cambio"),
  desde: document.getElementById("reglas-desde"),
  hastaCampo: document.getElementById("reglas-hasta-campo"),
  hasta: document.getElementById("reglas-hasta"),
  nCampo: document.getElementById("reglas-n-campo"),
  n: document.getElementById("reglas-n"),
  periodica: document.getElementById("reglas-periodica"),
  periodo: document.getElementById("reglas-periodo"),
  duracion: document.getElementById("reglas-duracion"),
  inicio: document.getElementById("reglas-inicio"),
  tramos: document.getElementById("reglas-tramos"),
  lista: document.getElementById("reglas-lista"),
  umbral: document.getElementById("reglas-umbral"),
  serie: document.getElementById("reglas-serie"),
  comparacion: document.getElementById("reglas-comparacion"),
  valor: document.getElementById("reglas-valor"),
  invertir: document.getElementById("reglas-invertir"),
  estado: document.getElementById("reglas-estado"),
};

// Por defecto: un escalón en la mitad de la serie (0 antes, 1 desde ahí: un cambio como el de la COVID)
const reglasIniciales = (n) => ({
  tipo: "escalon", n, desde: Math.floor(n / 2), hasta: Math.min(n - 1, Math.floor(n / 2) + Math.max(1, Math.floor(n / 10))),
  periodo: 7, duracion: 2, inicio: 5, tramos: "", serieId: null, comparacion: "mayor", valor: "", invertir: false,
});

const enteroEn = (texto, minimo, maximo) => {
  const v = Number(texto);
  return Number.isInteger(v) && v >= minimo && v <= maximo ? v : null;
};

// Lee "10-20" (o un solo punto) en cada línea. Devuelve { tramos: [[a, b]...], error }
function leerTramosDummy(texto, n) {
  const tramos = [];
  const lineas = String(texto || "").split("\n");
  for (let k = 0; k < lineas.length; k++) {
    const linea = lineas[k].trim();
    if (!linea) continue;
    const m = linea.match(/^(\d+)\s*(?:[-–]\s*(\d+))?$/);
    if (!m) return { tramos, error: `La línea ${k + 1} («${linea}») no se entiende: escribe «10-20» o un solo punto.` };
    const a = Number(m[1]), b = m[2] === undefined ? a : Number(m[2]);
    if (b < a) return { tramos, error: `En la línea ${k + 1}, el final va antes que el principio.` };
    if (a > n - 1) return { tramos, error: `En la línea ${k + 1}, el punto ${a} se sale de la serie (va del 0 al ${n - 1}).` };
    tramos.push([a, Math.min(b, n - 1)]);
  }
  return { tramos, error: "" };
}

// Los ceros y unos de la regla. Devuelve { y, error }: con un error se conservan los valores que había.
function valoresDeReglas(s) {
  const r = s.reglas;
  let y;
  if (r.tipo === "umbral") {
    const fuente = series.find((x) => x.id === r.serieId && !esDummy(x));
    if (!fuente || !fuente.datos) return { y: s.manual.y, error: "Elige la serie." };
    const umbral = Number(r.valor);
    if (r.valor === "" || !Number.isFinite(umbral)) return { y: s.manual.y, error: "Escribe el valor." };
    y = fuente.datos.y.map((v) => (v === null ? null : (r.comparacion === "mayor" ? v > umbral : v < umbral) ? 1 : 0));
  } else {
    const n = enteroEn(r.n, 2, MAX_PUNTOS_MANUAL);
    if (n === null) return { y: s.manual.y, error: `El número de puntos va de 2 a ${MAX_PUNTOS_MANUAL}.` };
    if (r.tipo === "escalon" || r.tipo === "pulso") {
      const desde = enteroEn(r.desde, 0, n - 1);
      if (desde === null) return { y: s.manual.y, error: `El punto del cambio va del 0 al ${n - 1}.` };
      let hasta = n - 1;
      if (r.tipo === "pulso") {
        hasta = enteroEn(r.hasta, 0, n - 1);
        if (hasta === null) return { y: s.manual.y, error: `El final del pulso va del 0 al ${n - 1}.` };
        if (hasta < desde) return { y: s.manual.y, error: "El final del pulso va antes que el principio." };
      }
      y = Array.from({ length: n }, (_, i) => (i >= desde && i <= hasta ? 1 : 0));
    } else if (r.tipo === "periodica") {
      const periodo = enteroEn(r.periodo, 2, MAX_PUNTOS_MANUAL);
      const duracion = enteroEn(r.duracion, 1, MAX_PUNTOS_MANUAL);
      const inicio = enteroEn(r.inicio, 0, MAX_PUNTOS_MANUAL);
      if (periodo === null) return { y: s.manual.y, error: "«Se repite cada» tiene que ser un número entero de 2 o más." };
      if (duracion === null || duracion >= periodo) return { y: s.manual.y, error: "Los puntos seguidos con 1 tienen que ser menos que el periodo." };
      if (inicio === null) return { y: s.manual.y, error: "Escribe en qué punto va el primer 1." };
      y = Array.from({ length: n }, (_, i) => ((((i - inicio) % periodo) + periodo) % periodo < duracion ? 1 : 0));
    } else {
      const { tramos, error } = leerTramosDummy(r.tramos, n);
      if (error) return { y: s.manual.y, error };
      y = Array(n).fill(0);
      for (const [a, b] of tramos) for (let i = a; i <= b; i++) y[i] = 1;
    }
  }
  if (r.invertir) y = y.map((v) => (v === null ? null : 1 - v));
  return { y, error: "" };
}

// Recalcula la dummy con su regla y lo enseña
function aplicarReglas(s) {
  const { y, error } = valoresDeReglas(s);
  s.manual.y = y;
  reglasUI.estado.textContent = error;
  reglasUI.estado.classList.toggle("error", Boolean(error));
  cambioManual(s);
}

// Vuelca la regla en el panel (y la recalcula: la de "según otra serie" puede haber cambiado)
function pintarPanelReglas(s) {
  const r = s.reglas;
  const numericas = seriesNumericas();
  reglasUI.serie.replaceChildren(new Option("—", ""), ...numericas.map((x) => new Option(nombreDe(x), x.id)));
  reglasUI.tipo.value = r.tipo;
  reglasUI.n.value = r.n;
  reglasUI.desde.value = r.desde ?? "";
  reglasUI.hasta.value = r.hasta ?? "";
  reglasUI.periodo.value = r.periodo;
  reglasUI.duracion.value = r.duracion;
  reglasUI.inicio.value = r.inicio;
  reglasUI.lista.value = r.tramos;
  reglasUI.serie.value = numericas.some((x) => x.id === r.serieId) ? r.serieId : "";
  reglasUI.comparacion.value = r.comparacion;
  reglasUI.valor.value = r.valor;
  reglasUI.invertir.checked = r.invertir;
  mostrarTipoRegla(r.tipo);
  if (r.tipo === "umbral") {
    const fuente = numericas.find((x) => x.id === r.serieId);
    if (fuente && !fuente.datos) cargarSerie(fuente).then(() => { if (activa === s) aplicarReglas(s); });
    else aplicarReglas(s);
  } else {
    reglasUI.estado.textContent = valoresDeReglas(s).error;
  }
}

function mostrarTipoRegla(tipo) {
  reglasUI.cambio.hidden = tipo !== "escalon" && tipo !== "pulso";
  reglasUI.hastaCampo.hidden = tipo !== "pulso";
  reglasUI.periodica.hidden = tipo !== "periodica";
  reglasUI.tramos.hidden = tipo !== "tramos";
  reglasUI.umbral.hidden = tipo !== "umbral";
  reglasUI.nCampo.hidden = tipo === "umbral";   // con otra serie, los puntos son los de esa serie
}

// Cualquier cambio en el panel de reglas: se guarda en la serie y se recalcula
const panelReglas = document.getElementById("grupo-reglas");
let temporizadorReglas = 0;
panelReglas.addEventListener("input", (e) => {
  const s = activa;
  if (!esDummy(s) || s.origen !== "reglas") return;
  const r = s.reglas;
  Object.assign(r, {
    tipo: reglasUI.tipo.value, n: reglasUI.n.value, desde: reglasUI.desde.value, hasta: reglasUI.hasta.value, periodo: reglasUI.periodo.value, duracion: reglasUI.duracion.value,
    inicio: reglasUI.inicio.value, tramos: reglasUI.lista.value, serieId: reglasUI.serie.value === "" ? null : Number(reglasUI.serie.value),
    comparacion: reglasUI.comparacion.value, valor: reglasUI.valor.value, invertir: reglasUI.invertir.checked,
  });
  mostrarTipoRegla(r.tipo);
  clearTimeout(temporizadorReglas);
  const listo = () => aplicarReglas(s);
  if (r.tipo === "umbral") {
    const fuente = series.find((x) => x.id === r.serieId);
    if (fuente && !fuente.datos) { cargarSerie(fuente).then(listo); return; }
  }
  // al escribir los tramos se espera a que pare de teclear; lo demás, al momento
  if (e.target === reglasUI.lista) temporizadorReglas = setTimeout(listo, 300);
  else listo();
});
