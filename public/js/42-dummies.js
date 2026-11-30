// Variables dummy creadas con reglas. Una dummy dice a qué categoría pertenece cada punto: las de 0 y 1 (escalón como
// la COVID, pulso, periódica, por tramos, según otra serie) tienen dos categorías; las de bloques (España los primeros
// 40 puntos, Francia los 40 siguientes…), las que se repiten (meses, trimestres) o los tramos con nombre, las que sean.
// La regla se guarda con la serie (s.reglas); en s.manual.y va el número de la categoría de cada punto (0, 1, 2…) y en
// s.niveles sus nombres, como en cualquier dummy importada o escrita. Al cambiar la regla se recalculan.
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
  categorias: document.getElementById("reglas-categorias"),
  nombres: document.getElementById("reglas-nombres"),
  largoCampo: document.getElementById("reglas-largo-campo"),
  largo: document.getElementById("reglas-largo"),
  cicloCampos: document.getElementById("reglas-ciclo-campos"),
  ciclo: document.getElementById("reglas-ciclo"),
  cicloInicio: document.getElementById("reglas-ciclo-inicio"),
  invertirCampo: document.getElementById("reglas-invertir-campo"),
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
  nombres: "", largo: Math.max(1, Math.floor(n / 3)), ciclo: 4, cicloInicio: 0,
});
const NIVELES_BINARIOS = ["0", "1"];
const esBinaria = (s) => !s.niveles || (s.niveles.length === 2 && s.niveles[0] === "0" && s.niveles[1] === "1");
const nombresDeTexto = (texto) => String(texto || "").split("\n").map((x) => x.trim()).filter(Boolean);

const enteroEn = (texto, minimo, maximo) => {
  const v = Number(texto);
  return Number.isInteger(v) && v >= minimo && v <= maximo ? v : null;
};

// Lee "10-20" (o un solo punto) en cada línea, con un nombre detrás si es una categoría ("0-39 España").
// Devuelve { tramos: [[a, b, nombre]...], error }
function leerTramosDummy(texto, n) {
  const tramos = [];
  const lineas = String(texto || "").split("\n");
  for (let k = 0; k < lineas.length; k++) {
    const linea = lineas[k].trim();
    if (!linea) continue;
    const m = linea.match(/^(\d+)\s*(?:[-–]\s*(\d+))?\s*(.*)$/);
    if (!m) return { tramos, error: `La línea ${k + 1} («${linea}») no se entiende: escribe «10-20», un solo punto o «0-39 España».` };
    const a = Number(m[1]), b = m[2] === undefined ? a : Number(m[2]);
    if (b < a) return { tramos, error: `En la línea ${k + 1}, el final va antes que el principio.` };
    if (a > n - 1) return { tramos, error: `En la línea ${k + 1}, el punto ${a} se sale de la serie (va del 0 al ${n - 1}).` };
    tramos.push([a, Math.min(b, n - 1), m[3].trim()]);
  }
  const conNombre = tramos.filter((t) => t[2]).length;
  if (conNombre && conNombre < tramos.length) return { tramos, error: "Pon un nombre a todos los tramos, o a ninguno." };
  return { tramos, error: "" };
}

// La categoría de cada punto según la regla. Devuelve { y, niveles, error }: con un error se conservan los valores
// (y las categorías) que había.
function valoresDeReglas(s) {
  const r = s.reglas;
  const igual = (error) => ({ y: s.manual.y, niveles: s.niveles || NIVELES_BINARIOS, error });
  let y, niveles = NIVELES_BINARIOS;
  if (r.tipo === "bloques" || r.tipo === "ciclo") {
    const nombres = nombresDeTexto(r.nombres);
    if (r.tipo === "bloques") {
      if (nombres.length < 2) return igual("Escribe al menos dos categorías, una por línea.");
      const largo = enteroEn(r.largo, 1, MAX_PUNTOS_MANUAL);
      if (largo === null || largo * nombres.length > MAX_PUNTOS_MANUAL) return igual(`Los puntos de cada bloque, por el número de categorías, como mucho ${MAX_PUNTOS_MANUAL}.`);
      return { y: Array.from({ length: largo * nombres.length }, (_, i) => Math.floor(i / largo)), niveles: nombres, error: "" };
    }
    const n = enteroEn(r.n, 2, MAX_PUNTOS_MANUAL);
    if (n === null) return igual(`El número de puntos va de 2 a ${MAX_PUNTOS_MANUAL}.`);
    const ciclo = enteroEn(r.ciclo, 2, 1000);
    if (ciclo === null) return igual("«Se repiten cada» tiene que ser un número entero de 2 o más.");
    const inicio = enteroEn(r.cicloInicio, 0, MAX_PUNTOS_MANUAL);
    if (inicio === null) return igual("Escribe en qué punto va la primera categoría.");
    if (nombres.length && nombres.length !== ciclo) return igual(`Escribe ${ciclo} categorías (una por cada punto del ciclo), o ninguna para numerarlas.`);
    niveles = nombres.length ? nombres : Array.from({ length: ciclo }, (_, k) => String(k + 1));
    return { y: Array.from({ length: n }, (_, i) => (((i - inicio) % ciclo) + ciclo) % ciclo), niveles, error: "" };
  }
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
      if (error) return { y: s.manual.y, niveles: s.niveles || NIVELES_BINARIOS, error };
      if (tramos.length && tramos[0][2]) {   // tramos con nombre: cada uno, su categoría; lo que no cae en ninguno, sin categoría
        niveles = [...new Set(tramos.map((t) => t[2]))];
        y = Array(n).fill(null);
        for (const [a, b, nombre] of tramos) for (let i = a; i <= b; i++) y[i] = niveles.indexOf(nombre);
        return { y, niveles, error: "" };
      }
      y = Array(n).fill(0);
      for (const [a, b] of tramos) for (let i = a; i <= b; i++) y[i] = 1;
    }
  }
  if (r.invertir) y = y.map((v) => (v === null ? null : 1 - v));
  return { y, niveles, error: "" };
}

// Recalcula la dummy con su regla y lo enseña
function aplicarReglas(s) {
  const { y, niveles, error } = valoresDeReglas(s);
  s.manual.y = y;
  s.niveles = niveles;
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
  reglasUI.nombres.value = r.nombres ?? "";
  reglasUI.largo.value = r.largo ?? "";
  reglasUI.ciclo.value = r.ciclo ?? "";
  reglasUI.cicloInicio.value = r.cicloInicio ?? "";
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
  reglasUI.categorias.hidden = tipo !== "bloques" && tipo !== "ciclo";
  reglasUI.largoCampo.hidden = tipo !== "bloques";
  reglasUI.cicloCampos.hidden = tipo !== "ciclo";
  reglasUI.nombres.placeholder = tipo === "ciclo" ? "T1\nT2\nT3\nT4" : "España\nFrancia\nItalia";
  reglasUI.nCampo.hidden = tipo === "umbral" || tipo === "bloques";   // con otra serie, sus puntos; en bloques, bloques × puntos
  reglasUI.invertirCampo.hidden = tipo === "bloques" || tipo === "ciclo";   // invertir solo tiene sentido con 0 y 1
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
    nombres: reglasUI.nombres.value, largo: reglasUI.largo.value, ciclo: reglasUI.ciclo.value, cicloInicio: reglasUI.cicloInicio.value,
  });
  mostrarTipoRegla(r.tipo);
  clearTimeout(temporizadorReglas);
  const listo = () => aplicarReglas(s);
  if (r.tipo === "umbral") {
    const fuente = series.find((x) => x.id === r.serieId);
    if (fuente && !fuente.datos) { cargarSerie(fuente).then(listo); return; }
  }
  // al escribir los tramos se espera a que pare de teclear; lo demás, al momento
  if (e.target === reglasUI.lista || e.target === reglasUI.nombres) temporizadorReglas = setTimeout(listo, 300);
  else listo();
});
