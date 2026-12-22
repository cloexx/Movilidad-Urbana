// Mapa de movilidad: los tres mapas originales (cobertura, estado del tránsito
// y comportamiento temporal) mejorados, más la capa de nodos e intersecciones.
import { COLOR, DIAS, NOMBRE_ESTADO, api, crearMapa, esc, grafico, leyenda, num } from "../util.js";

export async function render(main, ctx) {
  main.innerHTML = `
    <div class="mapa-herr">
      <div class="grupo-btn" id="vistas">
        <button data-v="1" class="activo">1 · Cobertura vial</button>
        <button data-v="2">2 · Estado del tránsito</button>
        <button data-v="3">3 · Comportamiento temporal</button>
      </div>
      <label id="c-dia" hidden>Día<select id="dia">${DIAS.map((d, i) => `<option value="${i}">${d}</option>`).join("")}</select></label>
      <label id="c-hora" hidden>Hora<select id="hora">${Array.from({ length: 24 }, (_, h) => `<option value="${h}">${String(h).padStart(2, "0")}:00</option>`).join("")}</select></label>
      <button class="btn" id="reproducir" hidden>▶ Recorrer 24 h</button>
      <span style="margin-left:auto"></span>
      <label class="chk"><input type="checkbox" id="ver-nodos" checked> Nodos e intersecciones</label>
      <label class="chk"><input type="checkbox" id="ver-rec"> Recorridos GPS</label>
    </div>
    <div class="rejilla r-32">
      <div>
        <div id="mapa" class="mapa alto"></div>
        <div style="margin-top:10px" id="leyenda"></div>
      </div>
      <aside class="rejilla" style="align-content:start">
        <section class="tarjeta ficha" id="detalle"><h2>Detalle</h2><p class="nota">Selecciona una calle (arista) o un nodo en el mapa.</p></section>
        <section class="tarjeta" id="resumen-capa"></section>
      </aside>
    </div>`;

  const $ = s => main.querySelector(s);
  const mapa = crearMapa($("#mapa"), { zoom: 15 });
  const lienzo = L.canvas({ padding: 0.3 });
  let vista = 1, capaCalles = null, capaNodos = L.layerGroup().addTo(mapa), capaRec = L.layerGroup().addTo(mapa);
  let geoNodos = null, centrado = false, sol = 0, resaltado = null, reproduciendo = null;
  $("#hora").value = new Date().getHours();
  $("#dia").value = (new Date().getDay() + 6) % 7;

  function estilo(p) {
    if (vista === 1) {
      return p.n_obs > 0 ? { color: COLOR.observada, weight: 4.5, opacity: .95 } : { color: "#3b4b5d", weight: 1.6, opacity: .7, dashArray: "4 5" };
    }
    const hay = p.estado !== "sin_datos" && p.estado !== "insuficiente";
    return { color: COLOR[p.estado] || COLOR.sin_datos, weight: hay ? 5 : (p.estado === "insuficiente" ? 2.2 : 1.4), opacity: hay ? .95 : .75, dashArray: hay ? null : "4 5" };
  }

  function pintarLeyenda() {
    const base = vista === 1
      ? [[COLOR.observada, "Calle con observaciones"], ["#3b4b5d", "Sin observaciones"]]
      : [[COLOR.normal, "Normal (≥ 75 % de la habitual)"], [COLOR.lenta, "Lenta (50–75 %)"], [COLOR.muy_lenta, "Muy lenta (< 50 %)"], [COLOR.insuficiente, "Información insuficiente (< 3 obs.)"], ["#3b4b5d", "Sin datos"]];
    if ($("#ver-nodos").checked) base.push([COLOR.observada, "Nodo observado", true], ["#8193a8", "Nodo sin observaciones", true]);
    $("#leyenda").innerHTML = leyenda(base);
  }

  async function cargarCalles() {
    const s = ++sol;
    const q = new URLSearchParams();
    if (vista >= 2) q.set("hora", $("#hora").value);
    if (vista === 3) q.set("dia", $("#dia").value);
    const geo = await api("/api/admin/calles?" + q);
    if (s !== sol) return;
    if (capaCalles) capaCalles.remove();
    capaCalles = L.geoJSON(geo, {
      renderer: lienzo,
      style: f => estilo(f.properties),
      onEachFeature: (f, capa) => {
        const p = f.properties;
        let t = `<b>${esc(p.nombre || "Sin nombre")}</b><br><span class="mono">${esc(p.tipo || "")}</span> · ${num(p.longitud_m)} m<br>${num(p.n_obs)} observaciones`;
        if (vista >= 2) t += `<br>${NOMBRE_ESTADO[p.estado] || "—"}${p.vel_media != null ? `<br>${num(p.vel_media, 1)} km/h · ref. ${num(p.vel_ref, 1)} km/h · ${p.n_franja} obs.` : ""}`;
        capa.bindTooltip(t, { sticky: true });
        capa.on("click", () => detalleCalle(p.edge_id, capa));
      },
    }).addTo(mapa);
    pintarNodos();
    if (!centrado && geo.features.length) { mapa.fitBounds(capaCalles.getBounds(), { padding: [20, 20] }); centrado = true; }
    resumen(geo);
    pintarLeyenda();
  }

  function resumen(geo) {
    const f = geo.features.map(x => x.properties);
    const obs = f.filter(p => p.n_obs > 0).length;
    let html = `<h2>Resumen de la capa</h2><dl class="ficha"><dt>Aristas</dt><dd>${num(f.length)}</dd><dt>Observadas</dt><dd>${num(obs)} (${num(f.length ? 100 * obs / f.length : 0, 1)} %)</dd>`;
    if (vista >= 2) {
      const c = {};
      f.forEach(p => { c[p.estado] = (c[p.estado] || 0) + 1; });
      html += Object.keys(NOMBRE_ESTADO).map(k => `<dt>${NOMBRE_ESTADO[k]}</dt><dd>${num(c[k] || 0)}</dd>`).join("");
    }
    html += "</dl>";
    if (vista >= 2 && !f.some(p => ["normal", "lenta", "muy_lenta"].includes(p.estado))) {
      html += `<p class="nota">Ninguna calle reúne todavía ${3} observaciones en esta franja. Se colorean automáticamente cuando lleguen más recorridos.</p>`;
    }
    $("#resumen-capa").innerHTML = html;
  }

  async function detalleCalle(edgeId, capa) {
    if (resaltado) resaltado.remove();
    resaltado = L.geoJSON(capa.toGeoJSON(), { interactive: false, style: { color: "#fff", weight: 9, opacity: .35 } }).addTo(mapa);
    const d = await api(`/api/admin/calles/${encodeURIComponent(edgeId)}`);
    const porHora = Array(24).fill(null).map(() => ({ n: 0, s: 0 }));
    d.perfil.forEach(p => { porHora[p.hora].n += p.n; porHora[p.hora].s += p.n * p.vel_media; });
    $("#detalle").innerHTML = `
      <h2>${esc(d.nombre || "Calle sin nombre")}</h2>
      <dl>
        <dt>Arista</dt><dd>${esc(d.edge_id)}</dd>
        <dt>Nodos</dt><dd>${d.u} → ${d.v}</dd>
        <dt>Tipo de vía</dt><dd>${esc(d.tipo || "—")}</dd>
        <dt>Longitud</dt><dd>${num(d.longitud_m, 1)} m</dd>
        <dt>Observaciones</dt><dd>${num(d.n_obs)}</dd>
        <dt>Velocidad media</dt><dd>${d.vel_media != null ? num(d.vel_media, 1) + " km/h" : "—"}</dd>
        <dt>Velocidad habitual</dt><dd>${d.referencia ? `${num(d.referencia.vel_ref, 1)} km/h (${d.referencia.metodo === "por_tipo" ? "supuesta por tipo" : "p85 medido"})` : "—"}</dd>
        <dt>Anomalías</dt><dd>${d.anomalias.length}</dd>
      </dl>
      ${d.perfil.length ? '<div style="height:150px;margin-top:10px"><canvas></canvas></div>' : '<p class="nota">Sin perfil temporal todavía.</p>'}`;
    if (d.perfil.length) {
      grafico($("#detalle canvas"), {
        type: "bar",
        data: { labels: porHora.map((_, h) => h), datasets: [{ label: "km/h por hora", data: porHora.map(x => x.n ? x.s / x.n : null), backgroundColor: "#2dd4bf99", borderRadius: 2 }] },
        options: { plugins: { legend: { display: false } }, scales: { x: { ticks: { maxTicksLimit: 12 } } } },
      });
    }
  }

  async function detalleNodo(id) {
    const n = await api(`/api/admin/nodos/${id}`);
    const calles = [...new Set(n.aristas.map(a => a.nombre).filter(Boolean))];
    $("#detalle").innerHTML = `
      <h2>${n.interseccion ? "Intersección" : "Nodo"} ${n.node_id}</h2>
      <dl>
        <dt>Coordenadas</dt><dd>${n.lat.toFixed(6)}, ${n.lon.toFixed(6)}</dd>
        <dt>Grado</dt><dd>${n.grado} aristas</dd>
        <dt>Calles</dt><dd style="font-family:inherit">${calles.map(esc).join("<br>") || "—"}</dd>
      </dl>
      <div class="separador"></div>
      <h3>Aristas conectadas</h3>
      <table><thead><tr><th>Calle</th><th>Vecino</th><th>Obs.</th><th>km/h</th></tr></thead><tbody>
      ${n.aristas.map(a => `<tr><td>${esc(a.nombre || "—")}</td><td class="n">${a.vecino}</td><td class="n">${a.n_obs}</td><td class="n">${a.vel ?? "—"}</td></tr>`).join("")}
      </tbody></table>`;
  }

  function pintarNodos() {
    capaNodos.clearLayers();
    if (!$("#ver-nodos").checked || !geoNodos) return;
    if (mapa.getZoom() < 14) return;  // evita dibujar miles de puntos a escala de ciudad
    const b = mapa.getBounds().pad(0.1);
    for (const f of geoNodos.features) {
      const [lon, lat] = f.geometry.coordinates;
      if (!b.contains([lat, lon])) continue;
      const p = f.properties;
      const z = mapa.getZoom();
      const r = (p.interseccion ? 3.2 : 2.2) + Math.max(0, z - 15) * 0.9;
      L.circleMarker([lat, lon], {
        renderer: lienzo, radius: r, weight: 1.2,
        color: p.observado ? COLOR.observada : "#8193a8",
        fillColor: p.observado ? COLOR.observada : "#0b121a", fillOpacity: p.observado ? .9 : 1,
      }).bindTooltip(`<b>${p.interseccion ? "Intersección" : "Nodo"} ${p.node_id}</b><br>grado ${p.grado}<br>${p.calles.map(esc).join("<br>")}`)
        .on("click", () => detalleNodo(p.node_id)).addTo(capaNodos);
    }
  }

  async function cargarRecorridos() {
    capaRec.clearLayers();
    if (!$("#ver-rec").checked) return;
    const lista = await api("/api/admin/recorridos?limite=30");
    const ids = lista.filas.map(f => f[0]);
    for (const id of ids) {
      try {
        const g = await api(`/api/recorridos/${encodeURIComponent(id)}/geojson`);
        L.geoJSON(g, { renderer: lienzo, style: { color: "#4f8cff", weight: 2, opacity: .65 } })
          .bindTooltip(`Recorrido ${esc(id.slice(0, 8))}…`).addTo(capaRec);
      } catch { /* recorrido sin puntos válidos */ }
    }
  }

  main.querySelectorAll("#vistas button").forEach(b => b.addEventListener("click", () => {
    main.querySelectorAll("#vistas button").forEach(x => x.classList.toggle("activo", x === b));
    vista = +b.dataset.v;
    $("#c-hora").hidden = vista < 2;
    $("#c-dia").hidden = vista < 3;
    $("#reproducir").hidden = vista < 2;
    cargarCalles();
  }));
  $("#hora").addEventListener("change", cargarCalles);
  $("#dia").addEventListener("change", cargarCalles);
  $("#ver-nodos").addEventListener("change", () => { pintarNodos(); pintarLeyenda(); });
  $("#ver-rec").addEventListener("change", cargarRecorridos);
  mapa.on("moveend zoomend", pintarNodos);
  $("#reproducir").addEventListener("click", () => {
    if (reproduciendo) { clearInterval(reproduciendo); reproduciendo = null; $("#reproducir").textContent = "▶ Recorrer 24 h"; return; }
    $("#reproducir").textContent = "❚❚ Detener";
    reproduciendo = setInterval(() => { $("#hora").value = (+$("#hora").value + 1) % 24; cargarCalles(); }, 1400);
  });
  ctx.alSalir(() => reproduciendo && clearInterval(reproduciendo));

  await cargarCalles();
  geoNodos = await api("/api/admin/nodos");
  pintarNodos();
  pintarLeyenda();
}
