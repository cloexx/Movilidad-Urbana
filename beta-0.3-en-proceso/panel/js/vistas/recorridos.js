import { api, aviso, crearMapa, duracion, esc, fecha, leyenda, num, tabla } from "../util.js";

export async function render(main) {
  const q = new URLSearchParams(location.hash.split("?")[1] || "");
  main.innerHTML = `
    <div class="filtros">
      <label>Desde<input type="date" id="desde"></label>
      <label>Hasta<input type="date" id="hasta"></label>
      <label>Dispositivo<input id="disp" value="${esc(q.get("dispositivo") || "")}" placeholder="PM-…"></label>
      <button class="btn primario" id="filtrar">Filtrar</button>
      <button class="btn" id="procesar" title="Ejecuta limpieza, map-matching, perfiles y anomalías">Procesar recorridos nuevos</button>
    </div>
    <div class="rejilla r-32">
      <section class="tarjeta plana"><div id="tabla"></div><div class="paginador" id="pag"></div></section>
      <section class="tarjeta ficha" id="det"><h2>Recorrido</h2><p class="nota">Selecciona un recorrido para ver su trazado, puntos válidos y observaciones generadas.</p></section>
    </div>`;
  const $ = s => main.querySelector(s);
  let pagina = 1, mapa = null;

  async function cargar() {
    const p = new URLSearchParams({ pagina, limite: 50 });
    if ($("#desde").value) p.set("desde", $("#desde").value);
    if ($("#hasta").value) p.set("hasta", $("#hasta").value);
    if ($("#disp").value.trim()) p.set("dispositivo", $("#disp").value.trim());
    const r = await api("/api/admin/recorridos?" + p);
    const col = r.columnas, ix = n => col.indexOf(n);
    $("#tabla").innerHTML = tabla([
      { titulo: "Inicio", clave: ix("inicio_local") }, { titulo: "Dispositivo", clave: ix("id_dispositivo") },
      { titulo: "Puntos", clave: ix("puntos_gps"), n: true }, { titulo: "Distancia", clave: ix("distancia_m"), n: true },
      { titulo: "Duración", clave: ix("duracion_s"), n: true }, { titulo: "Obs.", clave: ix("observaciones"), n: true },
      { titulo: "Procesado", clave: ix("procesado") }, { titulo: "Origen", clave: ix("origen") },
    ], r.filas, { formato: {
      [ix("id_dispositivo")]: v => `<span class="mono">${esc(v || "—")}</span>`,
      [ix("distancia_m")]: v => v == null ? "—" : `${num(v / 1000, 2)} km`,
      [ix("duracion_s")]: v => duracion(v),
      [ix("procesado")]: v => v ? "sí" : "pendiente",
    }, vacio: "No hay recorridos para estos filtros." });
    main.querySelectorAll("#tabla tbody tr").forEach(tr => tr.addEventListener("click", () => detalle(r.filas[+tr.dataset.i][0])));
    const paginas = Math.max(1, Math.ceil(r.total / r.limite));
    $("#pag").innerHTML = `${num(r.total)} recorridos · página ${pagina} de ${paginas}
      <button class="btn peq" id="ant" ${pagina <= 1 ? "disabled" : ""}>‹</button><button class="btn peq" id="sig" ${pagina >= paginas ? "disabled" : ""}>›</button>`;
    $("#ant").onclick = () => { pagina--; cargar(); };
    $("#sig").onclick = () => { pagina++; cargar(); };
  }

  async function detalle(id) {
    const d = await api(`/api/admin/recorridos/${encodeURIComponent(id)}`);
    const r = d.recorrido;
    const validos = d.puntos.filter(p => p.valido).length;
    $("#det").innerHTML = `
      <h2>Recorrido <span class="mono" style="font-size:12px">${esc(id)}</span></h2>
      <div id="m-rec" class="mapa" style="height:300px;margin-top:10px"></div>
      <div style="margin-top:6px">${leyenda([["#4f8cff", "Puntos válidos", true], ["#ef4444", "Descartados (precisión o salto)", true], ["#2dd4bf", "Trazado"]])}</div>
      <dl>
        <dt>Dispositivo</dt><dd>${esc(r.dispositivo || "—")}</dd>
        <dt>Inicio</dt><dd>${fecha(r.inicio)}</dd><dt>Fin</dt><dd>${fecha(r.fin)}</dd>
        <dt>Recibido</dt><dd>${fecha(r.recibido_en)}</dd>
        <dt>Puntos</dt><dd>${num(r.n_puntos)} (${num(validos)} válidos)</dd>
        <dt>Distancia</dt><dd>${num((r.distancia_m || 0) / 1000, 2)} km</dd>
        <dt>Modo</dt><dd>${esc(r.modo || "—")}</dd>
        <dt>Checksum</dt><dd style="font-size:10.5px">${esc((r.checksum || "—").slice(0, 24))}…</dd>
        <dt>Observaciones</dt><dd>${d.observaciones.length}</dd>
      </dl>
      ${d.observaciones.length ? `<div class="separador"></div><h3>Tramos de calle observados</h3>${tabla([{ titulo: "Calle", clave: "nombre" }, { titulo: "km/h", clave: "velocidad_kmh", n: true }, { titulo: "Puntos", clave: "n_puntos", n: true }], d.observaciones)}` :
        `<p class="nota">${r.procesado ? "No generó observaciones: los puntos válidos no quedaron a menos de 20 m de una calle vehicular o eran muy pocos." : "Aún no se ha procesado."}</p>`}
      <div style="margin-top:12px"><button class="btn peq peligro" id="excluir">${r.excluido ? "Reincorporar al análisis" : "Excluir del análisis"}</button></div>`;
    if (mapa) mapa.remove();
    mapa = crearMapa($("#m-rec"), { zoom: 15 });
    const pts = d.puntos.map(p => [p.lat, p.lon]);
    if (pts.length) {
      const val = d.puntos.filter(p => p.valido).map(p => [p.lat, p.lon]);
      if (val.length > 1) L.polyline(val, { color: "#2dd4bf", weight: 3 }).addTo(mapa);
      d.puntos.forEach(p => L.circleMarker([p.lat, p.lon], { radius: 3, weight: 0, fillOpacity: .9, fillColor: p.valido ? "#4f8cff" : "#ef4444" })
        .bindTooltip(`${fecha(p.timestamp)}<br>precisión ${num(p.precision_gps, 1)} m<br>${p.velocidad != null ? num(p.velocidad * 3.6, 1) + " km/h" : ""}`).addTo(mapa));
      mapa.fitBounds(L.latLngBounds(pts), { padding: [20, 20], maxZoom: 18 });
    }
    $("#excluir").onclick = async () => {
      await api(`/api/admin/recorridos/${encodeURIComponent(id)}/excluir?excluido=${!r.excluido}`, { method: "POST" });
      aviso(r.excluido ? "Recorrido reincorporado (se procesará de nuevo)" : "Recorrido excluido; sus puntos crudos se conservan");
      detalle(id); cargar();
    };
  }

  $("#filtrar").onclick = () => { pagina = 1; cargar(); };
  $("#procesar").onclick = async () => {
    $("#procesar").disabled = true;
    try {
      const r = await api("/api/admin/procesar", { method: "POST" });
      aviso(`Procesados ${r.recorridos_procesados} recorridos · ${r.observaciones_nuevas} observaciones · ${r.anomalias} anomalías (${r.segundos} s)`);
      cargar();
    } catch (e) { aviso(e.message, true); } finally { $("#procesar").disabled = false; }
  };
  await cargar();
}
