// Grafos: estructura de la red vial, conectividad (BFS) y rutas (Dijkstra).
import { DIAS, api, aviso, crearMapa, duracion, esc, grafico, kpi, leyenda, num } from "../util.js";

export async function render(main) {
  const e = await api("/api/admin/grafo/estadisticas");
  if (!e.aristas) {
    main.innerHTML = `<div class="vacio">No hay grafo vial cargado. Ejecuta <span class="mono">python -m puno.grafo</span> (requiere Internet) para descargarlo de OpenStreetMap.</div>`;
    return;
  }
  main.innerHTML = `
    <div class="kpis">
      ${kpi("Nodos", num(e.nodos), `${num(e.intersecciones)} intersecciones (grado ≥ 3)`, "acento")}
      ${kpi("Aristas", num(e.aristas), `grado medio ${num(e.grado_medio, 2)}`)}
      ${kpi("Longitud de la red", `${num(e.km_total, 1)}<small> km</small>`)}
      ${kpi("Componentes conexas", num(e.componentes), `mayor: ${num(e.componente_mayor)} nodos (BFS)`)}
      ${kpi("Aristas observadas", num(e.aristas_observadas), `${num(e.km_observados, 1)} km`)}
      ${kpi("Cobertura", `${num(e.cobertura_pct, 2)}<small> %</small>`, "de la longitud de la red", "acento")}
    </div>
    <div class="rejilla r2">
      <section class="tarjeta"><div class="tarjeta-cab"><h2>Distribución de grado de los nodos</h2></div><div style="height:230px"><canvas id="g-grado"></canvas></div></section>
      <section class="tarjeta"><div class="tarjeta-cab"><h2>Kilómetros por tipo de vía</h2></div><div style="height:230px"><canvas id="g-tipo"></canvas></div></section>
    </div>
    <section class="tarjeta" style="margin-top:16px">
      <div class="tarjeta-cab">
        <h2>Ruta de menor tiempo frente a ruta de menor distancia (Dijkstra)</h2>
        <div class="der">
          <label>Día<select id="r-dia"><option value="">Todos</option>${DIAS.map((d, i) => `<option value="${i}">${d}</option>`).join("")}</select></label>
          <label>Hora<select id="r-hora"><option value="">Todas</option>${Array.from({ length: 24 }, (_, h) => `<option>${h}</option>`).join("")}</select></label>
          <button class="btn" id="r-limpiar">Reiniciar</button>
        </div>
      </div>
      <p class="nota" id="r-ayuda">Haz clic en un nodo de origen y luego en uno de destino. Pesos: perfil de la franja (≥ 3 obs.) → media observada → velocidad supuesta por tipo de vía.</p>
      <div class="rejilla r-32" style="margin-top:10px">
        <div><div id="r-mapa" class="mapa"></div><div style="margin-top:8px">${leyenda([["#2dd4bf", "Menor tiempo"], ["#f59e0b", "Menor distancia"]])}</div></div>
        <div id="r-res" class="ficha"><div class="vacio">Sin ruta calculada.</div></div>
      </div>
    </section>`;

  const $ = s => main.querySelector(s);
  const g = Object.entries(e.grado_distribucion);
  grafico($("#g-grado"), { type: "bar", data: { labels: g.map(x => x[0]), datasets: [{ label: "Nodos", data: g.map(x => x[1]), backgroundColor: "#2dd4bf", borderRadius: 3 }] },
    options: { plugins: { legend: { display: false } }, scales: { x: { title: { display: true, text: "grado (aristas por nodo)" } } } } });
  const t = Object.entries(e.km_por_tipo).slice(0, 10);
  grafico($("#g-tipo"), { type: "bar", data: { labels: t.map(x => x[0]), datasets: [{ label: "km", data: t.map(x => x[1]), backgroundColor: "#4f8cff", borderRadius: 3 }] },
    options: { indexAxis: "y", plugins: { legend: { display: false } } } });

  const mapa = crearMapa($("#r-mapa"), { zoom: 15 });
  const lienzo = L.canvas();
  const nodos = await api("/api/admin/nodos?intersecciones=true");
  const capa = L.layerGroup().addTo(mapa);
  const ruta = L.layerGroup().addTo(mapa);
  let origen = null, destino = null;
  nodos.features.forEach(f => {
    const [lon, lat] = f.geometry.coordinates;
    L.circleMarker([lat, lon], { renderer: lienzo, radius: 2.6, color: "#8193a8", weight: 1, fillColor: "#0b121a", fillOpacity: 1 })
      .bindTooltip(`Nodo ${f.properties.node_id}<br>${f.properties.calles.map(esc).join("<br>")}`)
      .on("click", () => elegir(f.properties.node_id, [lat, lon])).addTo(capa);
  });
  const marcas = L.layerGroup().addTo(mapa);

  function elegir(id, ll) {
    if (!origen || destino) {
      origen = id; destino = null; marcas.clearLayers(); ruta.clearLayers();
      L.circleMarker(ll, { radius: 8, color: "#fff", weight: 2, fillColor: "#2dd4bf", fillOpacity: 1 }).bindTooltip("Origen", { permanent: true }).addTo(marcas);
      $("#r-ayuda").textContent = `Origen: nodo ${id}. Ahora elige el destino.`;
    } else {
      destino = id;
      L.circleMarker(ll, { radius: 8, color: "#fff", weight: 2, fillColor: "#ef4444", fillOpacity: 1 }).bindTooltip("Destino", { permanent: true }).addTo(marcas);
      calcular();
    }
  }

  async function calcular() {
    const q = new URLSearchParams({ origen, destino });
    if ($("#r-dia").value !== "") q.set("dia", $("#r-dia").value);
    if ($("#r-hora").value !== "") q.set("hora", $("#r-hora").value);
    try {
      const r = await api("/api/admin/grafo/ruta?" + q);
      ruta.clearLayers();
      const dibujar = (rr, color, peso) => rr.tramos.forEach(t => L.geoJSON(t.geometry, { style: { color, weight: peso, opacity: .95 } }).addTo(ruta));
      dibujar(r.menor_distancia, "#f59e0b", 7);
      dibujar(r.menor_tiempo, "#2dd4bf", 4);
      const a = r.menor_tiempo, b = r.menor_distancia;
      const origenes = {};
      a.tramos.forEach(t => { origenes[t.origen_velocidad] = (origenes[t.origen_velocidad] || 0) + 1; });
      const tiempoB = b.tramos.reduce((s, t) => s + t.longitud_m / (Math.max(t.vel_kmh, 1) / 3.6), 0);
      $("#r-res").innerHTML = `
        <h2>Resultado</h2>
        <table><thead><tr><th></th><th>Menor tiempo</th><th>Menor distancia</th></tr></thead><tbody>
          <tr><td>Aristas</td><td class="n">${a.aristas}</td><td class="n">${b.aristas}</td></tr>
          <tr><td>Distancia</td><td class="n">${num(a.distancia_m)} m</td><td class="n">${num(b.distancia_m)} m</td></tr>
          <tr><td>Tiempo estimado</td><td class="n">${duracion(a.tiempo_s)}</td><td class="n">${duracion(tiempoB)}</td></tr>
        </tbody></table>
        <p class="nota">Tiempo de cada arista = longitud ÷ (velocidad ÷ 3,6). Origen de las velocidades en la ruta rápida:
        ${Object.entries(origenes).map(([k, v]) => `${esc(k.replace("_", " "))}: ${v}`).join(" · ")}.</p>
        ${origenes.por_tipo === a.aristas ? '<p class="nota">Todas las velocidades son supuestas por tipo de vía: aún no hay observaciones en estas calles.</p>' : ""}`;
    } catch (err) { aviso(err.message, true); }
  }

  $("#r-limpiar").addEventListener("click", () => { origen = destino = null; marcas.clearLayers(); ruta.clearLayers(); $("#r-res").innerHTML = '<div class="vacio">Sin ruta calculada.</div>'; });
  $("#r-dia").addEventListener("change", () => destino && calcular());
  $("#r-hora").addEventListener("change", () => destino && calcular());
}
