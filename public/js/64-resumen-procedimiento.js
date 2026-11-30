// Imputación, pestaña 6: el resumen del procedimiento (qué se imputó, con qué y con qué error), para copiarlo o descargarlo.
// ---------- Resumen del procedimiento (pestaña 6) ----------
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
  const dummy = describirDummies() || "ninguna";
  if (!obj) { lineas.push(["Variable explicada", "sin elegir"]); return lineas; }
  lineas.push(["Variable explicada", `${nombreDe(obj.serie)} (${obj.n} puntos, ${obj.y.filter((v) => v === null).length} datos faltantes)`]);
  lineas.push(["Tramos quitados para medir el error", textoTramosQuitados]);
  lineas.push(["Variables dummy", dummy]);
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

