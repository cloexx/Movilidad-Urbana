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
    <div class="rejilla">
      <section class="tarjeta plana" id="lista-rec" style="min-width:0;overflow-x:auto;scroll-margin-top:90px"><div id="tabla"></div><div class="paginador" id="pag"></div></section>
      <section class="tarjeta ficha" id="det" style="min-width:0;scroll-margin-top:90px">
        <div id="rec-vacio"><h2>Recorrido</h2><p class="nota">Selecciona un recorrido para ver su trazado, puntos válidos y observaciones generadas.</p></div>
        <div id="rec-contenido" hidden>
          <div class="tarjeta-cab" style="flex-wrap:wrap;gap:10px">
            <h2 style="min-width:0;overflow-wrap:anywhere">Recorrido <span class="mono" id="rec-id" style="font-size:12px"></span></h2>
            <div class="der" style="display:flex;flex-wrap:wrap;gap:8px">
              <button class="btn peq" id="rec-centrar" type="button">Centrar recorrido</button>
              <button class="btn peq" id="rec-lista" type="button">Volver a la lista</button>
            </div>
          </div>
          <div id="m-rec" class="mapa" style="height:clamp(320px,66vh,760px);width:100%;box-sizing:border-box;margin-top:10px" aria-label="Mapa del recorrido GPS seleccionado"></div>
          <div style="margin-top:8px">${leyenda([["#4f8cff", "Puntos GPS válidos", true], ["#ef4444", "Puntos descartados", true], ["#2dd4bf", "Trazado GPS"]])}</div>
          <p class="nota">Estos colores identifican el trazado y la calidad del GPS, no la congestión. Para ver el tráfico por calle, consulta el <a href="#/mapa">Mapa de movilidad</a> con datos reales.</p>
          <p class="nota" id="rec-aviso"></p>
          <div id="rec-info" style="min-width:0;overflow-x:auto"></div>
        </div>
      </section>
    </div>`;
  const $ = s => main.querySelector(s);
  let pagina = 1, mapa = null, capaRecorrido = null, solicitud = 0, limites = null;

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

  async function detalle(id, desplazar = true) {
    const peticion = ++solicitud;
    const d = await api(`/api/admin/recorridos/${encodeURIComponent(id)}`);
    if (peticion !== solicitud || !$("#rec-contenido")) return;
    const r = d.recorrido;
    const validos = d.puntos.filter(p => p.valido).length;
    $("#rec-id").textContent = id;
    $("#rec-vacio").hidden = true;
    $("#rec-contenido").hidden = false;
    $("#rec-aviso").textContent = validos < 2 ? "Se necesitan al menos dos puntos GPS válidos para dibujar un trayecto." : "";
    $("#rec-info").innerHTML = `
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
    if (!mapa) {
      mapa = crearMapa($("#m-rec"), { zoom: 15 });
      capaRecorrido = L.layerGroup().addTo(mapa);
    }
    capaRecorrido.clearLayers();
    const pts = d.puntos.map(p => [p.lat, p.lon]);
    limites = pts.length ? L.latLngBounds(pts) : null;
    if (pts.length) {
      const val = d.puntos.filter(p => p.valido).map(p => [p.lat, p.lon]);
      if (val.length > 1) L.polyline(val, { color: "#2dd4bf", weight: 5 }).addTo(capaRecorrido);
      d.puntos.forEach(p => L.circleMarker([p.lat, p.lon], { radius: 4, weight: 1, color: "#ffffff", fillOpacity: .95, fillColor: p.valido ? "#4f8cff" : "#ef4444" })
        .bindTooltip(`${fecha(p.timestamp)}<br>precisión ${num(p.precision_gps, 1)} m<br>${p.velocidad != null ? num(p.velocidad * 3.6, 1) + " km/h" : ""}`).addTo(capaRecorrido));
    }
    const centrar = () => {
      mapa.invalidateSize({ pan: false });
      if (limites) mapa.fitBounds(limites, { padding: [30, 30], maxZoom: 18 });
    };
    $("#rec-centrar").disabled = !limites;
    $("#rec-centrar").onclick = centrar;
    $("#rec-lista").onclick = () => $("#lista-rec").scrollIntoView({ behavior: "smooth", block: "start" });
    centrar();
    if (desplazar) $("#det").scrollIntoView({ behavior: "smooth", block: "start" });
    $("#excluir").onclick = async () => {
      await api(`/api/admin/recorridos/${encodeURIComponent(id)}/excluir?excluido=${!r.excluido}`, { method: "POST" });
      aviso(r.excluido ? "Recorrido reincorporado (se procesará de nuevo)" : "Recorrido excluido; sus puntos crudos se conservan");
      detalle(id, false); cargar();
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
