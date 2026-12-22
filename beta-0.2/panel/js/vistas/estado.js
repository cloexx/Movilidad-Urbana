import { api, aviso, bytes, esc, estadoChip, fecha, kpi, num, tabla } from "../util.js";

export async function render(main, ctx) {
  const e = await api("/api/admin/estado");
  const up = `${Math.floor(e.uptime_s / 86400)} d ${Math.floor(e.uptime_s % 86400 / 3600)} h ${Math.floor(e.uptime_s % 3600 / 60)} min`;
  main.innerHTML = `
    <div class="kpis">
      ${kpi("Servicio", "En línea", `pid ${e.pid} · v${esc(e.version)}`, "acento")}
      ${kpi("Tiempo activo", up, `desde ${fecha(e.inicio)}`)}
      ${kpi("Base de datos", bytes(e.base_bytes), `integridad: ${esc(e.integridad_rapida)}`)}
      ${kpi("Base de simulación", bytes(e.base_simulacion_bytes), "separada de la real")}
      ${kpi("Disco libre", bytes(e.disco_libre), `de ${bytes(e.disco_total)}`)}
      ${kpi("URL pública", e.url_publica ? "Configurada" : "Sin URL", esc(e.url_publica || "inicia el túnel o define PUNO_URL_PUBLICA"), e.url_publica ? "acento" : "alerta")}
    </div>
    <div class="rejilla r2">
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Copias de seguridad</h2>
          <div class="der"><button class="btn primario peq" id="respaldo">Crear respaldo ahora</button><button class="btn peq" id="integridad">Verificar integridad</button></div></div>
        <p class="nota">Automáticas cada ${e.respaldo_cada_h} h en <span class="mono">datos/respaldos</span> (comprimidas, con SHA-256 y verificación). Copia también esa carpeta a un disco externo o a la nube.</p>
        <div id="respaldos" style="margin-top:10px"></div>
        <div id="res-integridad" class="nota"></div>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Servicio</h2><div class="der"><button class="btn peq" id="procesar">Procesar recorridos</button></div></div>
        <div class="ficha"><dl>
          <dt>Sistema</dt><dd>${esc(e.sistema)}</dd><dt>Python</dt><dd>${esc(e.python)}</dd>
          <dt>Escucha en</dt><dd>${esc(e.host)}:${e.puerto}</dd><dt>Origen de la URL</dt><dd>${esc(e.url_origen || "—")}</dd>
          <dt>Panel solo local</dt><dd>${e.panel_solo_local ? "sí" : "no (acceso remoto con login)"}</dd>
          <dt>Proceso automático</dt><dd>cada ${e.procesar_cada_min} min</dd>
          <dt>Base real</dt><dd style="font-size:11px">${esc(e.base_datos)}</dd>
        </dl></div>
      </section>
    </div>
    <div class="rejilla r2" style="margin-top:16px">
      <section class="tarjeta plana"><div class="tarjeta-cab" style="padding:14px 16px 0"><h2>Bitácora de eventos</h2></div><div id="bitacora"></div></section>
      <section class="tarjeta"><div class="tarjeta-cab"><h2>Registro del servidor</h2><span class="der nota">datos/logs/servidor.log</span></div><pre class="log" id="log"></pre></section>
    </div>`;
  const $ = s => main.querySelector(s);
  const pintarRespaldos = l => {
    $("#respaldos").innerHTML = tabla([{ titulo: "Archivo", clave: 0 }, { titulo: "Tamaño", clave: 1, n: true }, { titulo: "Fecha", clave: 2 }, { titulo: "", clave: 3 }],
      l, { formato: { 0: v => `<a href="/api/admin/respaldos/${encodeURIComponent(v)}">${esc(v)}</a>`, 1: v => bytes(v), 2: v => fecha(v), 3: v => `<button class="btn peq" data-v="${esc(v)}">Verificar</button>` },
        vacio: "Aún no hay respaldos." });
    $("#respaldos").querySelectorAll("[data-v]").forEach(b => b.onclick = async () => {
      const r = await api(`/api/admin/respaldos/${encodeURIComponent(b.dataset.v)}/verificar`, { method: "POST" });
      aviso(`${r.archivo}: integridad ${r.integridad}, SHA-256 ${r.sha256_correcto ? "correcto" : "NO coincide"}, ${r.recorridos} recorridos`, !(r.integridad === "ok" && r.sha256_correcto));
    });
  };
  // La tabla usa índices de columna; adaptamos las filas.
  const filas = l => l.map(r => [r.archivo, r.bytes, r.fecha, r.archivo]);
  pintarRespaldos(filas(e.respaldos));
  $("#bitacora").innerHTML = tabla([{ titulo: "Hora", clave: "t" }, { titulo: "Tipo", clave: "tipo" }, { titulo: "Mensaje", clave: "mensaje" }], e.bitacora,
    { formato: { t: v => fecha(v), tipo: v => estadoChip(v === "seguridad" ? "posible" : "ok", v) } });
  $("#log").textContent = e.log.join("\n") || "Sin registros todavía.";
  $("#log").scrollTop = 1e9;
  $("#respaldo").onclick = async () => {
    $("#respaldo").disabled = true;
    try {
      const r = await api("/api/admin/respaldos", { method: "POST" });
      aviso(`Respaldo creado: ${r.archivo} (${bytes(r.bytes)}, integridad ${r.integridad})`);
      pintarRespaldos(filas(await api("/api/admin/respaldos")));
    } catch (err) { aviso(err.message, true); } finally { $("#respaldo").disabled = false; }
  };
  $("#integridad").onclick = async () => {
    const r = await api("/api/admin/integridad");
    $("#res-integridad").innerHTML = `integrity_check: <b>${esc(r.integrity_check)}</b> · claves foráneas rotas: ${r.claves_foraneas_rotas.length} · recorridos con puntos faltantes: ${r.recorridos_con_puntos_faltantes} · sin checksum: ${r.recorridos_sin_checksum}`;
  };
  $("#procesar").onclick = async () => {
    try { const r = await api("/api/admin/procesar", { method: "POST" }); aviso(`Procesados ${r.recorridos_procesados} recorridos en ${r.segundos} s`); } catch (err) { aviso(err.message, true); }
  };
  ctx.intervalo(async () => {
    try { const n = await api("/api/admin/estado"); $("#log").textContent = n.log.join("\n"); } catch { /* sin conexión */ }
  }, 15000);
}
