// Generador visual de grafos: pantalla independiente de los mapas.
// Muestra, sin mapa geográfico, cómo se construye la malla vial a partir de
// los datos del grafo real, del dataset real o de un escenario simulado.
import { api, aviso, esc, grafico, num } from "../util.js";

export async function render(main, ctx) {
  const escenarios = await api("/api/admin/simulador/escenarios").catch(() => []);
  main.innerHTML = `
    <div class="rejilla r-32">
      <div class="lienzo-env" id="env">
        <canvas id="lienzo"></canvas>
        <div class="lienzo-info" id="info">Elige una fuente de datos y pulsa Iniciar</div>
        <div class="sello-sim" id="sello" hidden>SIMULACIÓN</div>
      </div>
      <aside class="rejilla" style="align-content:start">
        <section class="tarjeta">
          <label>Fuente de datos
            <select id="fuente">
              <option value="bfs">Grafo vial OSM · expansión en anchura (BFS)</option>
              <option value="observaciones">Dataset real · orden de primera observación</option>
              ${escenarios.filter(e => e.estado === "ejecutado").map(e => `<option value="sim:${e.id}">Escenario simulado · ${esc(e.nombre)}</option>`).join("")}
            </select>
          </label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
            <button class="btn primario" id="iniciar">▶ Iniciar</button>
            <button class="btn" id="pausar" disabled>❚❚ Pausar</button>
            <button class="btn" id="continuar" disabled>▶ Continuar</button>
            <button class="btn" id="reiniciar" disabled>↺ Reiniciar</button>
          </div>
          <label style="margin-top:14px">Velocidad de animación: <b id="vel-txt" class="mono">20</b> aristas/s
            <input type="range" id="vel" min="1" max="600" value="20">
          </label>
        </section>
        <section class="tarjeta">
          <div class="contadores">
            <div class="mini"><span>Nodos</span><b id="c-nodos">0</b></div>
            <div class="mini"><span>Aristas</span><b id="c-aristas">0</b></div>
            <div class="mini"><span>Intersecciones</span><b id="c-inter">0</b></div>
            <div class="mini"><span>Componentes</span><b id="c-comp">0</b></div>
          </div>
          <p class="nota" id="c-extra"></p>
          <div style="height:140px;margin-top:8px"><canvas id="g-crec"></canvas></div>
        </section>
        <section class="tarjeta"><h3>Eventos de construcción</h3><ul id="eventos" class="nota" style="padding-left:16px;margin:8px 0 0;min-height:120px"></ul></section>
      </aside>
    </div>`;

  const $ = s => main.querySelector(s);
  const cv = $("#lienzo");
  const c2 = cv.getContext("2d");
  let datos = null, paso = 0, corriendo = false, ultimo = 0, acumulado = 0;
  let pos = {}, grado = new Map(), padre = new Map(), componentes = 0, intersecciones = 0, visibles = new Set();
  const nacimiento = new Map();
  let vista = { s: 1, x: 0, y: 0 };
  const historia = { labels: [], nodos: [], aristas: [] };

  const g = grafico($("#g-crec"), {
    type: "line",
    data: { labels: historia.labels, datasets: [
      { label: "Nodos", data: historia.nodos, borderColor: "#2dd4bf", pointRadius: 0, tension: .2 },
      { label: "Aristas", data: historia.aristas, borderColor: "#4f8cff", pointRadius: 0, tension: .2 }] },
    options: { animation: false, scales: { x: { display: false } } },
  });

  function raiz(x) { while (padre.get(x) !== x) { padre.set(x, padre.get(padre.get(x))); x = padre.get(x); } return x; }
  function nuevoNodo(n) { if (!padre.has(n)) { padre.set(n, n); componentes++; grado.set(n, 0); nacimiento.set(n, performance.now()); evento(`Aparece el nodo ${n}`); } }
  function unir(a, b) { const ra = raiz(a), rb = raiz(b); if (ra !== rb) { padre.set(ra, rb); componentes--; } }

  function evento(t) {
    const ul = $("#eventos");
    ul.insertAdjacentHTML("afterbegin", `<li>${esc(t)}</li>`);
    while (ul.children.length > 7) ul.lastChild.remove();
  }

  function reiniciarEstado() {
    paso = 0; acumulado = 0; componentes = 0; intersecciones = 0;
    grado = new Map(); padre = new Map(); visibles = new Set(); nacimiento.clear();
    historia.labels.length = historia.nodos.length = historia.aristas.length = 0;
    g.update();
    $("#eventos").innerHTML = "";
  }

  function aplicar(p) {
    const nuevoU = !padre.has(p.u), nuevoV = !padre.has(p.v);
    if (paso === 0) evento(`Punto inicial: nodo ${p.u}`);
    nuevoNodo(p.u); nuevoNodo(p.v);
    if (paso === 0 && nuevoV) evento(`Segundo punto: nodo ${p.v}`);
    unir(p.u, p.v);
    for (const n of [p.u, p.v]) {
      grado.set(n, grado.get(n) + 1);
      if (grado.get(n) === 3) { intersecciones++; evento(`Se forma una intersección en el nodo ${n}`); }
    }
    visibles.add(paso);
    if (!nuevoU && !nuevoV) evento(`Arista ${p.u}–${p.v} cierra un ciclo de la malla`);
    else if (paso > 0) evento(`Nueva arista ${p.u}–${p.v}`);
    paso++;
  }

  function contadores() {
    $("#c-nodos").textContent = num(padre.size);
    $("#c-aristas").textContent = num(paso);
    $("#c-inter").textContent = num(intersecciones);
    $("#c-comp").textContent = num(componentes);
    const tot = datos ? datos.pasos.length : 0;
    $("#c-extra").textContent = datos ? `Progreso ${num(100 * paso / Math.max(1, tot), 1)} % · grado medio ${padre.size ? num(2 * paso / padre.size, 2) : 0} · aristas de la red ${num(datos.total_aristas_grafo)}` : "";
    $("#info").textContent = datos ? `${datos.etiqueta} · paso ${num(paso)} de ${num(tot)}` : "";
  }

  function redimensionar() {
    const r = cv.getBoundingClientRect();
    cv.width = r.width * devicePixelRatio; cv.height = r.height * devicePixelRatio;
  }
  function xy(n) {
    const p = pos[n]; const w = cv.width, h = cv.height, m = Math.min(w, h) * 0.9;
    return [(w - m) / 2 + p[0] * m * vista.s + vista.x, (h - m) / 2 + p[1] * m * vista.s + vista.y];
  }

  function dibujar(t) {
    c2.clearRect(0, 0, cv.width, cv.height);
    if (!datos) return;
    const dpr = devicePixelRatio;
    c2.lineCap = "round";
    const reciente = Math.max(0, paso - 40);
    c2.strokeStyle = "rgba(79,140,255,.55)"; c2.lineWidth = 1.2 * dpr;
    c2.beginPath();
    for (let i = 0; i < reciente; i++) { const p = datos.pasos[i]; const a = xy(p.u), b = xy(p.v); c2.moveTo(a[0], a[1]); c2.lineTo(b[0], b[1]); }
    c2.stroke();
    for (let i = reciente; i < paso; i++) {
      const p = datos.pasos[i]; const a = xy(p.u), b = xy(p.v);
      const k = (i - reciente) / 40;
      c2.strokeStyle = `rgba(45,212,191,${0.35 + 0.65 * k})`; c2.lineWidth = (1.2 + 1.6 * k) * dpr;
      c2.beginPath(); c2.moveTo(a[0], a[1]); c2.lineTo(b[0], b[1]); c2.stroke();
    }
    const radio = Math.max(1.3, Math.min(4, 2200 / Math.max(300, padre.size))) * dpr * Math.sqrt(vista.s);
    for (const [n, gr] of grado) {
      const [x, y] = xy(n);
      const edad = (t - nacimiento.get(n)) / 600;
      const r = radio * (gr >= 3 ? 1.35 : 1) + (edad < 1 ? (1 - edad) * 6 * dpr : 0);
      c2.beginPath(); c2.arc(x, y, r, 0, 6.2832);
      c2.fillStyle = gr >= 3 ? "#2dd4bf" : (gr === 1 ? "#0b121a" : "#8fb3c9");
      c2.fill();
      if (gr === 1) { c2.strokeStyle = "#8fb3c9"; c2.lineWidth = 1 * dpr; c2.stroke(); }
    }
  }

  function ciclo(t) {
    if (!corriendo) { dibujar(t); return; }
    const dt = ultimo ? (t - ultimo) / 1000 : 0; ultimo = t;
    acumulado += dt * +$("#vel").value;
    let n = Math.floor(acumulado); acumulado -= n;
    while (n-- > 0 && paso < datos.pasos.length) aplicar(datos.pasos[paso]);
    if (historia.labels.length === 0 || paso - historia.labels[historia.labels.length - 1] >= Math.max(1, datos.pasos.length / 200)) {
      historia.labels.push(paso); historia.nodos.push(padre.size); historia.aristas.push(paso); g.update("none");
    }
    contadores();
    dibujar(t);
    if (paso >= datos.pasos.length) { corriendo = false; botones("fin"); evento("Construcción completa de la malla vial"); return; }
    marco = requestAnimationFrame(ciclo);
  }
  let marco = null;

  function botones(estado) {
    $("#iniciar").disabled = estado === "corriendo";
    $("#pausar").disabled = estado !== "corriendo";
    $("#continuar").disabled = estado !== "pausa";
    $("#reiniciar").disabled = estado === "inicio";
  }

  async function cargar() {
    const f = $("#fuente").value;
    let d;
    if (f.startsWith("sim:")) {
      d = await api(`/api/admin/simulador/escenarios/${f.slice(4)}/crecimiento`);
      d.etiqueta = "SIMULACIÓN";
    } else {
      d = await api(`/api/admin/grafo/crecimiento?modo=${f}`);
      d.etiqueta = f === "bfs" ? "Grafo OSM (BFS)" : "Dataset real";
    }
    $("#sello").hidden = !f.startsWith("sim:");
    ctx.fuente(f.startsWith("sim:"));
    if (!d.pasos.length) { aviso(f === "observaciones" ? "El dataset real aún no tiene observaciones: no hay crecimiento que mostrar." : "No hay datos para esta fuente.", true); return null; }
    pos = d.nodos;
    return d;
  }

  $("#iniciar").addEventListener("click", async () => {
    cancelAnimationFrame(marco);
    datos = await cargar();
    if (!datos) return;
    reiniciarEstado();
    corriendo = true; ultimo = 0; botones("corriendo");
    marco = requestAnimationFrame(ciclo);
  });
  $("#pausar").addEventListener("click", () => { corriendo = false; botones("pausa"); });
  $("#continuar").addEventListener("click", () => { corriendo = true; ultimo = 0; botones("corriendo"); marco = requestAnimationFrame(ciclo); });
  $("#reiniciar").addEventListener("click", () => { corriendo = false; cancelAnimationFrame(marco); reiniciarEstado(); contadores(); dibujar(0); botones("pausa"); $("#continuar").disabled = false; });
  $("#vel").addEventListener("input", () => { $("#vel-txt").textContent = $("#vel").value; });

  // Zoom con la rueda y desplazamiento arrastrando.
  cv.addEventListener("wheel", ev => {
    ev.preventDefault();
    const f = ev.deltaY < 0 ? 1.15 : 1 / 1.15;
    const r = cv.getBoundingClientRect();
    const mx = (ev.clientX - r.left) * devicePixelRatio, my = (ev.clientY - r.top) * devicePixelRatio;
    vista.x = mx - (mx - vista.x) * f; vista.y = my - (my - vista.y) * f; vista.s *= f;
    if (!corriendo) dibujar(performance.now());
  }, { passive: false });
  let arrastre = null;
  cv.addEventListener("mousedown", ev => { arrastre = [ev.clientX, ev.clientY]; });
  window.addEventListener("mouseup", () => { arrastre = null; });
  cv.addEventListener("mousemove", ev => {
    if (!arrastre) return;
    vista.x += (ev.clientX - arrastre[0]) * devicePixelRatio; vista.y += (ev.clientY - arrastre[1]) * devicePixelRatio;
    arrastre = [ev.clientX, ev.clientY];
    if (!corriendo) dibujar(performance.now());
  });
  cv.addEventListener("dblclick", () => { vista = { s: 1, x: 0, y: 0 }; if (!corriendo) dibujar(performance.now()); });

  const ro = new ResizeObserver(() => { redimensionar(); dibujar(performance.now()); });
  ro.observe($("#env"));
  ctx.alSalir(() => { corriendo = false; cancelAnimationFrame(marco); ro.disconnect(); });
  botones("inicio");
}
