// Series que no se generan: importar, escribir o dibujar.
// ---------- Series que no se generan: importadas, escritas o dibujadas ----------
// Una serie de este tipo es una serie normal con tipo "manual", un origen ("importar", "escribir" o "dibujar")
// y su propia lista de valores (null = dato faltante). Cada origen enseña solo su panel.
const MAX_PUNTOS_MANUAL = 10000;
const NOMBRE_ORIGEN = { importar: "importada", escribir: "escrita", dibujar: "dibujada", reglas: "con reglas" };
const panelManual = document.getElementById("panel-manual");
const grupos = {
  importar: document.getElementById("grupo-importar"),
  escribir: document.getElementById("grupo-escribir"),
  dibujar: document.getElementById("grupo-dibujar"),
  reglas: document.getElementById("grupo-reglas"),
};
// Eje de las dummy: fijo, con sitio por encima del 1 y por debajo del 0
const EJE_DUMMY = { yMin: -0.2, yMax: 1.2 };
// Importar y escribir leen una tabla y dejan elegir la columna: cada uno con su selector y su texto de estado
const tablaUI = {
  importar: { campo: document.getElementById("importar-col-campo"), selector: document.getElementById("importar-columna"), estado: document.getElementById("importar-estado") },
  escribir: { campo: document.getElementById("escribir-col-campo"), selector: document.getElementById("escribir-columna"), estado: document.getElementById("escribir-estado") },
};
const textoManual = document.getElementById("manual-texto");           // en "Escribir o pegar"
const textoDibujo = document.getElementById("manual-texto-dibujar");   // en "Dibujar": los mismos valores, por escrito
const nManual = document.getElementById("manual-n");
const yMinManual = document.getElementById("manual-ymin");
const yMaxManual = document.getElementById("manual-ymax");
const graficaEl = document.getElementById("chart");
// Herramienta de dibujo elegida en la barra de la gráfica: "pincel", "goma" o ninguna (null: la gráfica vuelve a hacer zoom)
let herramientaDibujo = null;
let dibujando = false;   // = hay herramienta: los ejes se fijan para que el cursor corresponda siempre al mismo valor

function esManual(s) { return Boolean(s) && s.tipo === "manual"; }

// Lo que la gráfica espera de una serie (como lo que devuelve la API, sin componentes).
function recalcularManual(s) {
  const y = s.manual.y;
  s.datos = {
    x: y.map((_, i) => i), y, componentes: null, anomalias: [], huecos: [], y_completa: null,
    n_faltantes: y.filter((v) => v === null).length,
  };
}

function resumenManual(s) {
  const faltan = s.datos.n_faltantes;
  const huecos = faltan ? `  ·  ${faltan} ${faltan === 1 ? "dato faltante" : "datos faltantes"}` : "";
  if (esDummy(s)) {
    if (esBinaria(s)) {
      const unos = s.manual.y.filter((v) => v === 1).length, ceros = s.manual.y.filter((v) => v === 0).length;
      return `${s.manual.y.length} puntos  ·  dummy ${NOMBRE_ORIGEN[s.origen]}  ·  ${unos} con 1 y ${ceros} con 0` + huecos.replace("dato faltante", "punto sin categoría").replace("datos faltantes", "puntos sin categoría");
    }
    const cuenta = s.niveles.map((nombre, k) => `${nombre} (${s.manual.y.filter((v) => v === k).length})`);
    return `${s.manual.y.length} puntos  ·  ${s.niveles.length} categorías: ${cuenta.slice(0, 6).join(", ")}${cuenta.length > 6 ? "…" : ""}`
      + huecos.replace("dato faltante", "punto sin categoría").replace("datos faltantes", "puntos sin categoría");
  }
  return `${s.manual.y.length} puntos  ·  serie ${NOMBRE_ORIGEN[s.origen]}` + huecos;
}

// Las categorías de una dummy a partir de lo escrito o importado (textos): cada valor distinto es una categoría. Si
// solo hay 0 y 1 (o TRUE/FALSE, VERDADERO/FALSO, sí/no), es una dummy de 0 y 1; si la mayoría son TRUE/FALSE, sí/no…,
// también, y lo demás («quizá») queda sin dato. Si todas son números (1, 2, 3…), en orden numérico; si no, en el orden
// en que aparecen. Devuelve { y (número de categoría o null), niveles }.
const palabraLogica = (t) => t.toLowerCase() in VALORES_LOGICOS;
const valorLogico = (t) => (palabraLogica(t) ? VALORES_LOGICOS[t.toLowerCase()] : t === "0" ? 0 : t === "1" ? 1 : null);
// Una columna de sí/no: todo 0/1 o palabras lógicas, o una mayoría de palabras lógicas (los números sueltos no cuentan:
// una columna 0, 1, 2 son tres categorías)
const esColumnaLogica = (presentes) => presentes.length > 0 && (presentes.every((t) => valorLogico(t) !== null) || presentes.filter(palabraLogica).length > presentes.length / 2);
function categoriasDe(valores) {
  const textos = valores.map((v) => (v === null || v === undefined ? null : String(v).trim())).map((v) => (v === "" ? null : v));
  const logico = valorLogico;
  const presentes = textos.filter((t) => t !== null);
  if (esColumnaLogica(presentes)) return { y: textos.map((t) => (t === null ? null : logico(t))), niveles: [...NIVELES_BINARIOS] };
  const numero = (t) => Number(t.replace(",", "."));
  let niveles = [...new Set(presentes)];
  if (niveles.every((t) => Number.isFinite(numero(t)))) niveles.sort((a, b) => numero(a) - numero(b));
  if (!niveles.length) niveles = [...NIVELES_BINARIOS];
  return { y: textos.map((t) => (t === null ? null : niveles.indexOf(t))), niveles };
}
const avisoCategorias = (s) => (esDummy(s) && s.niveles && !esBinaria(s) ? ` ${s.niveles.length} categorías: ${s.niveles.slice(0, 6).join(", ")}${s.niveles.length > 6 ? "…" : ""}.` : "");

// ----- Leer texto: una columna de valores, o una tabla (copiada de Excel o de un CSV) -----
// Devuelve { nombres, datos } con datos[fila][columna] = número o null.
// Con "logicos" (las dummy), TRUE/FALSE, VERDADERO/FALSO y sí/no se leen como 1 y 0.
const VALORES_LOGICOS = { true: 1, false: 0, verdadero: 1, falso: 0, "sí": 1, si: 1, no: 0, yes: 1 };
// Con "crudo" (las dummy), los valores se devuelven como texto, sin pasarlos a número. Ahí los títulos también son
// texto: con "sinTitulos" no se busca fila de títulos, y en cualquier caso un primer valor que se repite más abajo en su
// columna es un dato (una categoría), no un título.
function interpretarTexto(texto, { logicos = false, crudo = false, sinTitulos = false } = {}) {
  const lineas = texto.replace(/\r/g, "").split("\n");
  if (lineas.length && lineas[lineas.length - 1].trim() === "") lineas.pop(); // el salto de línea del final
  if (!lineas.some((l) => l.trim() !== "")) return { nombres: [], datos: [] };
  // Separador: tabulador (Excel), punto y coma o coma. Con coma como separador, los decimales llevan punto;
  // con cualquiera de los otros, la coma es el decimal (1,5).
  const hayTab = lineas.some((l) => l.includes("\t"));
  const hayPuntoComa = lineas.some((l) => l.includes(";"));
  const hayComa = lineas.some((l) => l.includes(","));
  const comaSepara = !hayTab && !hayPuntoComa && hayComa;
  const partir = hayTab ? (l) => l.split("\t") : hayPuntoComa ? (l) => l.split(";")
    : comaSepara ? (l) => l.split(",") : (l) => l.trim().split(/\s+/);
  const numero = (t) => {
    t = t.trim();
    if (t === "") return null;
    if (logicos && t.toLowerCase() in VALORES_LOGICOS) return VALORES_LOGICOS[t.toLowerCase()];
    const v = Number(comaSepara ? t : t.replace(",", "."));
    return Number.isFinite(v) ? v : NaN; // NaN = texto
  };
  const filas = lineas.map((l) => partir(l).map((t) => t.trim()));
  // Primera fila de títulos: todas sus celdas con algo son texto
  const primera = filas.find((f) => f.some((t) => t !== ""));
  const repetido = (t, k) => t !== "" && filas.filter((f) => f !== primera && (f[k] ?? "").trim() === t).length > 0;
  const conTitulos = !sinTitulos && primera.every((t) => t === "" || Number.isNaN(numero(t))) && !(crudo && primera.some(repetido));
  const nColumnas = Math.max(...filas.map((f) => f.length));
  const nombres = Array.from({ length: nColumnas }, (_, k) => (conTitulos && primera[k]) || `Columna ${k + 1}`);
  const cuerpo = conTitulos ? filas.slice(filas.indexOf(primera) + 1) : filas;
  const datos = cuerpo.map((f) => Array.from({ length: nColumnas }, (_, k) => {
    if (crudo) return (f[k] ?? "").trim() || null;
    const v = numero(f[k] ?? "");
    return Number.isNaN(v) ? null : v;
  }));
  return { nombres, datos };
}

// Qué columna usar por defecto: la primera que sea en su mayoría numérica, saltándose un índice 0, 1, 2...
// En una dummy (tabla en texto), la primera columna de sí/no (TRUE/FALSE…) o que parezca
// categórica: valores que se repiten, entre 2 y 60 distintos (PAÍS, trimestre, 0/1…); así se saltan el índice y las
// columnas numéricas.
function columnaPorDefecto(tabla, dummy = false) {
  const utiles = columnasUtiles(tabla, dummy);
  return utiles.length ? utiles[0] : 0;
}
const esLogica = (tabla, k) => {
  const col = tabla.datos.map((f) => f[k]).filter((v) => v !== null).map((v) => String(v).trim()).filter((v) => v !== "");
  return esColumnaLogica(col) && col.some(palabraLogica);
};
// Las columnas que sirven como serie, en su orden. Numéricas: las que son números en su mayoría, sin la primera si es
// un índice 0, 1, 2… (o 2020, 2021…) y hay otras. Dummy: las de sí/no y las de categorías (valores que se repiten, de 2 a 60 distintos).
function columnasUtiles(tabla, dummy = false) {
  const n = tabla.nombres.length;
  const todas = Array.from({ length: n }, (_, k) => k);
  if (dummy) {
    return todas.filter((k) => {
      if (esLogica(tabla, k)) return true;
      const col = tabla.datos.map((f) => f[k]).filter((v) => v !== null);
      const distintos = new Set(col).size;
      return col.length && distintos >= 2 && distintos <= 60 && distintos < col.length;
    });
  }
  const candidatas = todas.filter((k) => {
    const col = tabla.datos.map((f) => f[k]);
    const numericos = col.filter((v) => v !== null).length;
    return numericos >= 0.5 * Math.max(col.length, 1) && numericos > 0;
  });
  const esIndice = (k) => {
    const v = tabla.datos.map((f) => f[k]);
    return v.every((x, i) => x !== null && Number.isInteger(x) && (i === 0 || x === v[i - 1] + 1));
  };
  return candidatas.length > 1 && esIndice(candidatas[0]) ? candidatas.slice(1) : candidatas;
}

// Ajusta el eje Y a los datos (un 10 % de margen), o a 0-100 si no hay ninguno.
function ajustarEjeY(s) {
  const valores = s.manual.y.filter((v) => v !== null);
  s.manual.baseY = null;
  if (esDummy(s)) { Object.assign(s.manual, EJE_DUMMY); return; }
  if (valores.length === 0) { s.manual.yMin = 0; s.manual.yMax = 100; return; }
  const minimo = Math.min(...valores), maximo = Math.max(...valores);
  const margen = (maximo - minimo) * 0.1 || Math.abs(maximo) * 0.1 || 1;
  s.manual.yMin = Math.round((minimo - margen) * 100) / 100;
  s.manual.yMax = Math.round((maximo + margen) * 100) / 100;
}

// ----- Mantener al día panel, datos y gráfica -----
// los valores en el cuadro de texto; en una dummy con categorías, sus nombres
const textoDe = (s) => s.manual.y.map((v) => (v === null ? "" : esDummy(s) && !esBinaria(s) ? s.niveles[v] : v)).join("\n") + "\n";

// Rellena el panel de la serie con sus datos. "escribirTexto" es false mientras se teclea en el cuadro.
function pintarPanelManual(s, escribirTexto = true) {
  const total = s.manual.y.length;
  const resumen = `${total - s.datos.n_faltantes} de ${total} puntos con dato.`;
  if (s.origen === "importar" || s.origen === "escribir") {
    const ui = tablaUI[s.origen], tabla = s.manual.tabla;
    ui.campo.hidden = !(tabla && tabla.nombres.length > 1);
    if (tabla) {
      ui.selector.replaceChildren(...tabla.nombres.map((nombre, k) => new Option(nombre, k)));
      ui.selector.value = s.manual.col;
    }
    if (s.origen === "importar") pintarBotonTodas(s);
    const archivo = s.origen === "importar" && s.manual.archivo ? `${s.manual.archivo}: ` : "";
    ui.estado.textContent = (s.origen === "importar" && !s.manual.archivo) ? "" : archivo + resumen
      + (s.manual.avisoCorte ? ` Se usaron solo los primeros ${MAX_PUNTOS_MANUAL}.` : "") + avisoCategorias(s);
  }
  if (s.origen === "escribir" && escribirTexto) textoManual.value = s.manual.y.every((v) => v === null) ? "" : textoDe(s);
  if (s.origen === "dibujar" && escribirTexto) textoDibujo.value = s.manual.y.every((v) => v === null) ? "" : textoDe(s);
  if (s.origen === "dibujar") {
    nManual.value = total;
    yMinManual.value = s.manual.yMin;
    yMaxManual.value = s.manual.yMax;
  }
  actualizarResumenes(); // la línea de la sección "Serie" cuenta puntos y datos faltantes
}

function cambioManual(s, escribirTexto = true) {
  recalcularManual(s);
  pintarPanelManual(s, escribirTexto);
  pintar();
  programarPeriodo(s);   // el periodo estacional sugerido, en segundo plano
}

// Toma los valores de un texto (escrito, pegado o leído de un archivo).
function leerTexto(s, texto, ajustarEje) {
  const nombresAntes = s.manual.tabla ? s.manual.tabla.nombres : [];
  // una dummy escrita a mano, en una sola columna, no lleva títulos (su primera línea ya es una categoría)
  const unaColumna = !texto.split("\n").some((l) => /[\t;]/.test(l));
  const tabla = interpretarTexto(texto, { logicos: esDummy(s), crudo: esDummy(s), sinTitulos: esDummy(s) && s.origen !== "importar" && unaColumna });
  let y;
  if (tabla.nombres.length === 0) {
    y = Array(s.manual.y.length || 100).fill(null); // texto vacío: se conserva el número de puntos
    s.manual.tabla = null;
  } else {
    s.manual.tabla = tabla;
    if (!(s.manual.col < tabla.nombres.length) || ajustarEje) s.manual.col = columnaPorDefecto(tabla, esDummy(s));
    y = tabla.datos.map((f) => f[s.manual.col]);
  }
  s.manual.avisoCorte = y.length > MAX_PUNTOS_MANUAL;
  s.manual.y = y.slice(0, MAX_PUNTOS_MANUAL);
  if (esDummy(s)) Object.assign(s, (({ y, niveles }) => ({ niveles, manual: { ...s.manual, y } }))(categoriasDe(s.manual.y)));
  if (ajustarEje) ajustarEjeY(s);
  nombrarPorColumna(s, nombresAntes);
  cambioManual(s, false);
  if (s.origen === "importar" && activa === s) { form.elements.nombre.value = s.nombre; refrescarNombre(); renderPestanas(); }   // el nombre nuevo, en el panel y en la pestaña
}

// ----- Escribir o pegar -----
// Al pegar, además de leer los datos se ajusta el eje Y a ellos; al teclear, el eje no se toca.
let temporizadorTexto = 0;
let pegado = false;
let antesDelTexto = null;   // en las dibujadas: cómo estaba la serie antes de esta tanda de tecleo (para deshacer)
for (const caja of [textoManual, textoDibujo]) {
  caja.addEventListener("paste", () => { pegado = true; });
  caja.addEventListener("input", () => {
    const ajustarEje = pegado;
    pegado = false;
    const s = activa;
    if (!antesDelTexto && esDibujada(s)) antesDelTexto = fotoDibujo(s);
    clearTimeout(temporizadorTexto);
    temporizadorTexto = setTimeout(() => {
      leerTexto(s, caja.value, ajustarEje);
      apuntarCambio(s, antesDelTexto);
      antesDelTexto = null;
    }, 250);
  });
}

// ----- Elegir columna (importar y escribir) -----
for (const origen of ["importar", "escribir"]) {
  tablaUI[origen].selector.addEventListener("change", () => {
    const s = activa;
    s.manual.col = Number(tablaUI[origen].selector.value);
    s.manual.y = s.manual.tabla.datos.map((f) => f[s.manual.col]).slice(0, MAX_PUNTOS_MANUAL);
    if (esDummy(s)) Object.assign(s, (({ y, niveles }) => ({ niveles, manual: { ...s.manual, y } }))(categoriasDe(s.manual.y)));
    ajustarEjeY(s);
    nombrarPorColumna(s);
    cambioManual(s, origen === "escribir");
    if (origen === "importar") { form.elements.nombre.value = s.nombre; refrescarNombre(); renderPestanas(); }
  });
}

// ----- Importar: una serie con cada columna -----
// Con un archivo de varias columnas útiles, un botón crea una serie más (de la misma clase) por cada una de las otras,
// con el nombre de su columna. La serie del archivo también toma el nombre de su columna si conserva el de por defecto.
const botonTodas = document.getElementById("importar-todas");
const otrasColumnas = (s) => (s.manual.tabla ? columnasUtiles(s.manual.tabla, esDummy(s)).filter((k) => k !== s.manual.col) : []);
function pintarBotonTodas(s) {
  const otras = s.manual.tabla && !s.manual.tabla.repartida ? otrasColumnas(s) : [];
  botonTodas.hidden = !otras.length;
  if (!otras.length) return;
  const nombres = otras.map((k) => s.manual.tabla.nombres[k]);
  botonTodas.textContent = `Crear también ${otras.length === 1 ? "una serie" : `${otras.length} series`} con ${otras.length === 1 ? "la otra columna" : "las otras columnas"}`;
  botonTodas.title = `Una serie ${esDummy(s) ? "dummy" : "numérica"} por columna: ${nombres.slice(0, 8).join(", ")}${nombres.length > 8 ? "…" : ""}`;
}
const nombreDeColumna = (nombre) => nombre.trim().slice(0, 40);
const tieneNombrePorDefecto = (s) => /^(Serie importada \d+|Dummy \d+|Serie \d+)$/.test(s.nombre.trim()) || !s.nombre.trim();
// Una serie importada se llama como su columna, salvo que le hayas puesto tú otro nombre (uno que no sea el de por
// defecto ni el de una columna del archivo). Las columnas sin título («Columna 2») no dan nombre.
function nombrarPorColumna(s, nombresAntes = []) {
  const tabla = s.manual.tabla;
  if (!tabla || s.origen !== "importar") return;
  const nombre = tabla.nombres[s.manual.col];
  if (!nombre || /^Columna \d+$/.test(nombre)) return;
  const actual = s.nombre.trim();
  if (tieneNombrePorDefecto(s) || tabla.nombres.map(nombreDeColumna).includes(actual) || nombresAntes.map(nombreDeColumna).includes(actual)) s.nombre = nombreDeColumna(nombre);
}
function valoresDeColumna(s, k) {
  s.manual.col = k;
  s.manual.y = s.manual.tabla.datos.map((f) => f[k]).slice(0, MAX_PUNTOS_MANUAL);
  if (esDummy(s)) Object.assign(s, (({ y, niveles }) => ({ niveles, manual: { ...s.manual, y } }))(categoriasDe(s.manual.y)));
  ajustarEjeY(s);
  recalcularManual(s);
}
botonTodas.addEventListener("click", () => {
  const base = activa;
  if (!base || !base.manual || !base.manual.tabla) return;
  const tabla = base.manual.tabla;
  const otras = otrasColumnas(base);
  if (!otras.length) return;
  guardarActiva();
  nombrarPorColumna(base);
  for (const k of otras) {
    const s = nuevaSerie();
    s.tipo = "manual";
    s.origen = "importar";
    s.nombre = nombreDeColumna(tabla.nombres[k]);
    s.manual = { y: [], yMin: 0, yMax: 100, col: k, tabla, archivo: base.manual.archivo, avisoCorte: base.manual.avisoCorte };
    s.periodo = periodoVacio();
    if (esDummy(base)) { s.dummy = true; s.niveles = [...NIVELES_BINARIOS]; }
    valoresDeColumna(s, k);
    series.push(s);
    programarPeriodo(s);
  }
  tabla.repartida = true;   // ya están todas: el botón no vuelve a salir
  aplicarSerie(base);
  renderPestanas();
  repintar();
  programarEstadoProyecto();
});

// ----- Importar un archivo: CSV / texto, o Excel (con la librería SheetJS, que se descarga al usarla) -----
function cargarXLSX() {
  return new Promise((listo, fallo) => {
    if (window.XLSX) return listo();
    const el = document.createElement("script");
    el.src = "https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js";
    el.onload = listo;
    el.onerror = () => fallo(new Error("No se pudo cargar el lector de Excel (¿sin conexión?). Guarda la hoja como CSV e impórtala."));
    document.head.append(el);
  });
}

document.getElementById("manual-archivo").addEventListener("change", async (e) => {
  const archivo = e.target.files[0];
  e.target.value = ""; // permite elegir el mismo archivo otra vez
  if (!archivo) return;
  const s = activa;
  try {
    let texto;
    if (/\.xlsx?$/i.test(archivo.name)) {
      await cargarXLSX();
      const libro = XLSX.read(await archivo.arrayBuffer(), { type: "array" });
      const filas = XLSX.utils.sheet_to_json(libro.Sheets[libro.SheetNames[0]], { header: 1, raw: true, defval: "" });
      texto = filas.map((f) => f.map((c) => String(c)).join("\t")).join("\n");
    } else {
      texto = await archivo.text();
    }
    s.manual.archivo = archivo.name;
    leerTexto(s, texto, true);
  } catch (err) {
    tablaUI.importar.estado.textContent = err.message || "No se pudo leer el archivo.";
  }
});

// ----- Deshacer y rehacer (solo en las dibujadas) -----
// Antes de cada cambio (un trazo, una pasada de goma, «Vaciar», el número de puntos o lo escrito en el cuadro) se guarda
// cómo estaba la serie. El historial vive en memoria, no en el proyecto: va con el objeto de la serie, así que al abrir
// otro proyecto empieza vacío. Un cambio nuevo borra lo que se podía rehacer.
const MAX_DESHACER = 100;
const historialDibujo = new WeakMap();   // serie -> [fotos, de la más antigua a la más reciente]
const historialRehacer = new WeakMap();  // serie -> [fotos deshechas, la última es la siguiente en rehacerse]
const barraDibujo = document.getElementById("herramientas-dibujo");
const botonPincel = document.getElementById("herr-pincel");
const botonGoma = document.getElementById("herr-goma");
const botonDeshacer = document.getElementById("herr-deshacer");
const botonRehacer = document.getElementById("herr-rehacer");
const esDibujada = (s) => esManual(s) && s.origen === "dibujar";

function fotoDibujo(s) {
  const m = s.manual;
  return { y: m.y.slice(), yMin: m.yMin, yMax: m.yMax, baseY: m.baseY ? { ...m.baseY } : null };
}
// guarda "antes" si la serie ha cambiado desde entonces
function apuntarCambio(s, antes) {
  if (!esDibujada(s) || !antes) return;
  const ahora = fotoDibujo(s);
  if (JSON.stringify(ahora.y) === JSON.stringify(antes.y) && ahora.yMin === antes.yMin && ahora.yMax === antes.yMax) return;
  const pila = historialDibujo.get(s) || [];
  pila.push(antes);
  if (pila.length > MAX_DESHACER) pila.shift();
  historialDibujo.set(s, pila);
  historialRehacer.delete(s);
  actualizarBarraDibujo();
}
function conDeshacer(s, cambio) {
  const antes = esDibujada(s) ? fotoDibujo(s) : null;
  cambio();
  apuntarCambio(s, antes);
}
// pasa la última foto de una pila a la serie, y lo que había a la otra pila
function moverEntreHistoriales(desde, hacia) {
  const s = activa;
  const pila = esDibujada(s) && desde.get(s);
  if (!pila || !pila.length) return;
  const otra = hacia.get(s) || [];
  otra.push(fotoDibujo(s));
  hacia.set(s, otra);
  const f = pila.pop();
  Object.assign(s.manual, { y: f.y, yMin: f.yMin, yMax: f.yMax, baseY: f.baseY, tabla: null });
  cambioManual(s);
  actualizarBarraDibujo();
}
const deshacerDibujo = () => moverEntreHistoriales(historialDibujo, historialRehacer);
const rehacerDibujo = () => moverEntreHistoriales(historialRehacer, historialDibujo);

// La barra (pincel, goma, deshacer, rehacer) sale arriba a la derecha de la gráfica cuando se ve una serie dibujada
function actualizarBarraDibujo() {
  const visible = esDibujada(activa) && vista === activa.id;
  barraDibujo.hidden = !visible;
  botonPincel.setAttribute("aria-pressed", herramientaDibujo === "pincel");
  botonGoma.setAttribute("aria-pressed", herramientaDibujo === "goma");
  botonDeshacer.disabled = !(visible && (historialDibujo.get(activa) || []).length);
  botonRehacer.disabled = !(visible && (historialRehacer.get(activa) || []).length);
  graficaEl.classList.toggle("borrando", herramientaDibujo === "goma");
}
// pulsar la herramienta que ya estaba elegida la suelta (y la gráfica vuelve a poder hacer zoom)
function elegirHerramientaDibujo(h) {
  herramientaDibujo = herramientaDibujo === h ? null : h;
  dibujando = herramientaDibujo !== null;
  actualizarBarraDibujo();
  pintar();
}
botonPincel.addEventListener("click", () => elegirHerramientaDibujo("pincel"));
botonGoma.addEventListener("click", () => elegirHerramientaDibujo("goma"));
botonDeshacer.addEventListener("click", deshacerDibujo);
botonRehacer.addEventListener("click", rehacerDibujo);
// Ctrl+Z deshace; Ctrl+Y o Ctrl+Mayús+Z rehace (con la barra a la vista; dentro de un cuadro de texto actúa el navegador)
document.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  const tecla = e.key.toLowerCase();
  const accion = tecla === "z" ? (e.shiftKey ? rehacerDibujo : deshacerDibujo) : tecla === "y" && !e.shiftKey ? rehacerDibujo : null;
  if (!accion || e.target.closest("input, textarea, select, [contenteditable]")) return;
  if (barraDibujo.hidden || !barraDibujo.offsetParent) return;
  e.preventDefault();
  accion();
});

// ----- Dibujar con el cursor -----
nManual.addEventListener("change", () => {
  conDeshacer(activa, () => {
    const n = Math.min(Math.max(parseInt(nManual.value) || 0, 2), MAX_PUNTOS_MANUAL);
    const y = activa.manual.y;
    activa.manual.y = n <= y.length ? y.slice(0, n) : y.concat(Array(n - y.length).fill(null));
    cambioManual(activa);
  });
});

document.getElementById("manual-borrar").addEventListener("click", () => {
  conDeshacer(activa, () => {
    activa.manual.y = activa.manual.y.map(() => null);
    activa.manual.tabla = null;
    cambioManual(activa);
  });
});

for (const [campo, clave] of [[yMinManual, "yMin"], [yMaxManual, "yMax"]]) {
  campo.addEventListener("input", () => {
    const v = parseFloat(campo.value);
    if (!Number.isFinite(v)) return;
    activa.manual[clave] = v;
    activa.manual.baseY = null; // un límite escrito a mano pasa a ser el nuevo original
    if (activa.manual.yMin < activa.manual.yMax) pintar();
  });
}

// Pixel del ratón -> punto de la serie y valor, con los ejes de Plotly. null si está fuera del dibujo.
// Con "libreY" el cursor puede salirse por arriba o por abajo del dibujo (para ampliar el eje y).
function posicionEnGrafica(e, libreY = false) {
  const lay = graficaEl._fullLayout;
  if (!lay || !lay.xaxis || !lay.yaxis) return null;
  const xa = lay.xaxis, ya = lay.yaxis, caja = graficaEl.getBoundingClientRect();
  const px = e.clientX - caja.left - xa._offset, py = e.clientY - caja.top - ya._offset;
  if (px < 0 || px > xa._length || (!libreY && (py < 0 || py > ya._length))) return null;
  // "exceso": cuánto se ha salido el cursor, como fracción de la altura del dibujo (+ por arriba, - por abajo)
  const exceso = py < 0 ? -py / ya._length : py > ya._length ? -(py - ya._length) / ya._length : 0;
  return { i: Math.round(xa.p2l(px)), v: Math.round(ya.p2l(py) * 100) / 100, exceso };
}

let trazo = null;          // último punto dibujado en el trazo en curso { i, v }
let antesDelTrazo = null;  // cómo estaba la serie al empezar el trazo (para deshacer)
let repintadoPendiente = false;
let ultimoCrecimiento = null; // instante del último ajuste del eje y durante el trazo

// Goma: los puntos por los que pasa el cursor (a cualquier altura) quedan sin dato
function borrarConGoma(e) {
  const s = activa;
  const pos = posicionEnGrafica(e, true);
  if (!pos || pos.i < 0 || pos.i >= s.manual.y.length) { trazo = null; return; }
  const y = s.manual.y;
  const desde = trazo ? Math.min(trazo.i, pos.i) : pos.i;   // si el cursor va rápido, también los puntos que salta
  const hasta = trazo ? Math.max(trazo.i, pos.i) : pos.i;
  for (let k = desde; k <= hasta; k++) y[k] = null;
  trazo = pos;
  recalcularManual(s);
  if (!repintadoPendiente) {
    repintadoPendiente = true;
    requestAnimationFrame(() => { repintadoPendiente = false; pintar(); });
  }
}

function marcar(e) {
  if (herramientaDibujo === "goma") { borrarConGoma(e); return; }
  const s = activa;
  // en mitad de un trazo el cursor puede salirse por arriba o por abajo: el eje y crece para seguirlo
  const pos = posicionEnGrafica(e, trazo !== null);
  if (!pos || pos.i < 0 || pos.i >= s.manual.y.length) { trazo = null; return; }
  // Fuera del dibujo el eje crece poco a poco: más rápido cuanto más lejos esté el cursor del borde.
  // El trazo se queda pegado al borde, no en el valor al que apunta el cursor (que se escaparía al crecer el eje).
  const m = s.manual;
  if (esDummy(s)) {
    // en una dummy el eje no crece y cada punto toma 0 o 1, lo que esté más cerca del cursor
    const v01 = (v) => (v >= 0.5 ? 1 : 0);
    const valor = pos.exceso > 0 ? 1 : pos.exceso < 0 ? 0 : v01(pos.v);
    const y = m.y;
    if (trazo && Math.abs(pos.i - trazo.i) > 1) {
      const paso = Math.sign(pos.i - trazo.i);
      for (let k = trazo.i + paso; k !== pos.i; k += paso) y[k] = valor;
    }
    y[pos.i] = valor;
    trazo = pos;
    recalcularManual(s);
    if (!repintadoPendiente) {
      repintadoPendiente = true;
      requestAnimationFrame(() => { repintadoPendiente = false; pintar(); });
    }
    return;
  }
  if (pos.exceso !== 0) {
    const ahora = performance.now();
    const dt = Math.min(ahora - (ultimoCrecimiento ?? ahora - 16), 100) / 1000;
    ultimoCrecimiento = ahora;
    const paso = (m.yMax - m.yMin) * Math.min(Math.abs(pos.exceso), 1) * dt * 0.3;
    // El eje solo puede crecer un 20 % del rango original (el de los campos Mínimo y Máximo del panel).
    // Ese límite se renueva al cambiar esos campos o al ajustar el eje a los datos.
    if (!m.baseY) m.baseY = { min: m.yMin, max: m.yMax };
    const margenMax = (m.baseY.max - m.baseY.min) * 0.2;
    if (pos.exceso > 0) { m.yMax = Math.min(Math.round((m.yMax + paso) * 100) / 100, m.baseY.max + margenMax); pos.v = m.yMax; }
    else { m.yMin = Math.max(Math.round((m.yMin - paso) * 100) / 100, m.baseY.min - margenMax); pos.v = m.yMin; }
    // los campos del panel muestran el límite actual (asignar .value no dispara "input", así que no renueva el original)
    yMinManual.value = m.yMin;
    yMaxManual.value = m.yMax;
  } else {
    ultimoCrecimiento = null;
  }
  const y = s.manual.y;
  if (trazo && Math.abs(pos.i - trazo.i) > 1) {
    // si el cursor va rápido salta puntos: se rellenan en línea recta entre el anterior y este
    const paso = Math.sign(pos.i - trazo.i);
    for (let k = trazo.i + paso; k !== pos.i; k += paso) {
      y[k] = Math.round((trazo.v + (pos.v - trazo.v) * (k - trazo.i) / (pos.i - trazo.i)) * 100) / 100;
    }
  }
  y[pos.i] = pos.v;
  trazo = pos;
  recalcularManual(s);
  if (!repintadoPendiente) {
    repintadoPendiente = true;
    requestAnimationFrame(() => { repintadoPendiente = false; pintar(); });
  }
}

const dibujandoAhora = () => dibujando && esManual(activa) && vista === activa.id;
graficaEl.addEventListener("pointerdown", (e) => {
  if (!dibujandoAhora() || e.button !== 0) return;
  graficaEl.setPointerCapture(e.pointerId);
  trazo = null;
  antesDelTrazo = fotoDibujo(activa);
  marcar(e);
});
graficaEl.addEventListener("pointermove", (e) => {
  if (!dibujandoAhora() || !graficaEl.hasPointerCapture(e.pointerId)) return;
  marcar(e);
});
const soltar = (e) => {
  if (!graficaEl.hasPointerCapture(e.pointerId)) return;
  graficaEl.releasePointerCapture(e.pointerId);
  trazo = null;
  apuntarCambio(activa, antesDelTrazo);   // todo el trazo se deshace de una vez
  antesDelTrazo = null;
  pintarPanelManual(activa); // el cuadro de valores refleja lo dibujado
};
graficaEl.addEventListener("pointerup", soltar);
graficaEl.addEventListener("pointercancel", soltar);

// Doble clic para volver del zoom. Plotly solo lo reconoce si los dos clics son muy rápidos.
// Aquí vale cualquier par de clics seguidos (hasta medio segundo) sin arrastrar. Plotly tapa la gráfica
// con una capa mientras se pulsa el ratón, así que el "soltar" se escucha en todo el documento.
let pulsado = null;   // dónde y cuándo se pulsó dentro de la gráfica
let ultimoClic = null;
graficaEl.addEventListener("pointerdown", (e) => { pulsado = { x: e.clientX, y: e.clientY }; });
document.addEventListener("pointerup", (e) => {
  const inicio = pulsado;
  pulsado = null;
  if (!inicio || dibujandoAhora()) { ultimoClic = null; return; } // con el dibujo activo los ejes están fijos
  if (Math.hypot(e.clientX - inicio.x, e.clientY - inicio.y) > 5) { ultimoClic = null; return; } // fue un arrastre (zoom)
  const ahora = performance.now();
  if (ultimoClic && ahora - ultimoClic < 500) {
    ultimoClic = null;
    Plotly.relayout(graficaEl, { "xaxis.autorange": true, "yaxis.autorange": true });
  } else {
    ultimoClic = ahora;
  }
});

// ----- Crear series -----
// Enseña solo el panel del tipo de la serie activa; las dibujadas arrancan con el dibujo activado.
function mostrarModo(s) {
  form.classList.toggle("es-manual", esManual(s));
  panelManual.hidden = !esManual(s);
  for (const [origen, grupo] of Object.entries(grupos)) grupo.hidden = !(esManual(s) && s.origen === origen);
  document.getElementById("manual-ejes").hidden = esDummy(s);   // el eje de una dummy es fijo
  herramientaDibujo = esDibujada(s) ? "pincel" : null;   // las dibujadas arrancan con el pincel
  dibujando = herramientaDibujo !== null;
  actualizarBarraDibujo();
  if (esManual(s)) pintarPanelManual(s);
  if (esDummy(s) && s.origen === "reglas") pintarPanelReglas(s);
}

// Nombre libre para una dummy nueva: "Dummy 1", "Dummy 2"...
function nombreDummyLibre() {
  const usados = new Set(series.map(nombreDe));
  let k = 1;
  while (usados.has(`Dummy ${k}`)) k++;
  return `Dummy ${k}`;
}

// Cuántos puntos tiene una dummy nueva: los de la variable explicada, o los de la primera serie numérica con datos
function puntosParaDummy() {
  const base = serieExplicada() || seriesNumericas().find((x) => x.datos);
  return base && base.datos ? base.datos.y.length : 100;
}

function anadirSerieManual(origen, { dummy = false } = {}) {
  guardarActiva();
  const s = nuevaSerie();
  s.tipo = "manual";
  s.origen = origen;
  s.nombre = dummy ? nombreDummyLibre() : `Serie ${NOMBRE_ORIGEN[origen]} ${s.id}`.slice(0, 30);
  const n = dummy ? puntosParaDummy() : 100;
  s.manual = { y: Array(n).fill(null), yMin: 0, yMax: 100, col: 0, tabla: null, archivo: "", avisoCorte: false };
  s.periodo = periodoVacio();
  if (dummy) {
    s.dummy = true;
    s.niveles = [...NIVELES_BINARIOS];
    Object.assign(s.manual, EJE_DUMMY);
    if (origen === "reglas") { s.reglas = reglasIniciales(n); const v = valoresDeReglas(s); s.manual.y = v.y; s.niveles = v.niveles; }
  }
  recalcularManual(s);
  series.push(s);
  claseSeries = claseDe(s);
  activa = s;
  aplicarSerie(s);
  if (vista !== "todas" || origen === "dibujar") vista = s.id; // dibujar necesita ver solo esta serie
  renderPestanas();
  repintar();
  if (origen === "importar") document.getElementById("manual-archivo").click(); // abre el selector de archivos
  if (origen === "escribir") textoManual.focus();
}
