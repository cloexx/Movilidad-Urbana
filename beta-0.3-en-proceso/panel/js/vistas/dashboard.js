import { api, bytes, destruirGraficos, esc, estadoChip, fecha, grafico, hace, kpi, num, tabla } from "../util.js";

export async function render(main, ctx) {
  await pintar(main);
  ctx.intervalo(() => pintar(main).catch(() => {}), 60000);
}

async function pintar(main) {
  const [d, disp] = await Promise.all([api("/api/admin/dashboard"), api("/api/admin/dispositivos")]);
  destruirGraficos();
  const pctCalles = d.calles_total ? (100 * d.calles_observadas / d.calles_total) : 0;
  const pctValidos = d.puntos ? (100 * d.puntos_validos / d.puntos) : null;

  main.innerHTML = `
    ${d.recorridos_simulados_en_base ? `<div class="banda-sim"><b>ATENCIÓN</b> La base activa contiene ${num(d.recorridos_simulados_en_base)} recorridos simulados. Los indicadores excluyen esos recorridos.</div>` : ""}
    <div class="kpis">
      ${kpi("Dispositivos registrados", num(d.dispositivos_registrados), `${num(d.dispositivos_inactivos)} inactivos`)}
      ${kpi("Activos (heartbeat)", num(d.dispositivos_activos), "últimas 24 h", "acento")}
      ${kpi("En recorrido ahora", num(d.dispositivos_en_recorrido), "últimos 10 min")}
      ${kpi("Enviaron datos", num(d.dispositivos_enviando_7d), "últimos 7 días")}
      ${kpi("Recorridos recibidos", num(d.recorridos), `${num(d.recorridos_pendientes_proceso)} por procesar`)}
      ${kpi("Puntos GPS", num(d.puntos), pctValidos === null ? "sin puntos" : `${num(pctValidos, 1)} % válidos`)}
      ${kpi("Calles observadas", num(d.calles_observadas), `de ${num(d.calles_total)} · ${num(pctCalles, 1)} %`, "acento")}
      ${kpi("Velocidad promedio", d.velocidad_promedio === null ? "—" : `${num(d.velocidad_promedio, 1)}<small> km/h</small>`, `${num(d.observaciones)} observaciones`)}
      ${kpi("Anomalías detectadas", num(d.anomalias), "posibles, por verificar", d.anomalias ? "alerta" : "")}
      ${kpi("Último envío", d.ultimo_envio ? hace(d.ultimo_envio.recibido_en) : "—", d.ultimo_envio ? fecha(d.ultimo_envio.recibido_en) : "aún no hay envíos")}
      ${kpi("Espacio utilizado", bytes(d.espacio_db_bytes), `respaldos ${bytes(d.espacio_respaldos_bytes)} · libre ${bytes(d.disco_libre_bytes)}`)}
      ${kpi("Estado del servidor", d.servidor === "en_linea" ? "En línea" : esc(d.servidor), `activo ${Math.floor(d.uptime_s / 3600)} h ${Math.floor(d.uptime_s % 3600 / 60)} min`, "acento")}
    </div>
    <div class="rejilla r-23">
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Recorridos y puntos por día</h2><span class="der nota">últimos 30 días</span></div>
        <div style="height:250px"><canvas id="g-dia"></canvas></div>
        <div id="g-dia-vacio"></div>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Velocidad por hora del día</h2></div>
        <div style="height:250px"><canvas id="g-hora"></canvas></div>
        <div id="g-hora-vacio"></div>
      </section>
    </div>
    <div class="rejilla r2" style="margin-top:16px">
      <section class="tarjeta plana">
        <div class="tarjeta-cab" style="padding:14px 16px 0"><h2>Dispositivos</h2><a class="der" href="#/dispositivos">Ver todos →</a></div>
        <div id="t-disp"></div>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Resultado de los envíos</h2><span class="der nota">confirmaciones del servidor</span></div>
        <div style="height:230px"><canvas id="g-envios"></canvas></div>
        <div id="g-envios-vacio"></div>
      </section>
    </div>
    <p class="nota">Actualizado ${fecha(d.generado)} · Los indicadores se recalculan cada 60 s. Activo = heartbeat en las últimas 24 h.</p>`;

  const s = d.series;
  if (s.recorridos_por_dia.length) {
    grafico(main.querySelector("#g-dia"), {
      data: {
        labels: s.recorridos_por_dia.map(r => r.dia.slice(5)),
        datasets: [
          { type: "bar", label: "Recorridos", data: s.recorridos_por_dia.map(r => r.recorridos), backgroundColor: "#2dd4bf", borderRadius: 3, maxBarThickness: 36, yAxisID: "y" },
          { type: "line", label: "Puntos GPS", data: s.recorridos_por_dia.map(r => r.puntos), borderColor: "#4f8cff", pointRadius: 2, tension: .3, yAxisID: "y2" },
        ],
      },
      options: { scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, y2: { position: "right", beginAtZero: true, grid: { display: false } } } },
    });
  } else main.querySelector("#g-dia-vacio").innerHTML = '<div class="vacio">Aún no se han recibido recorridos reales en los últimos 30 días.</div>';

  if (s.observaciones_por_hora.length) {
    grafico(main.querySelector("#g-hora"), {
      type: "bar",
      data: {
        labels: s.observaciones_por_hora.map(r => String(r.hora).padStart(2, "0")),
        datasets: [{ label: "Velocidad media (km/h)", data: s.observaciones_por_hora.map(r => r.vel), backgroundColor: "#22c55e88", borderColor: "#22c55e", borderWidth: 1, borderRadius: 3 }],
      },
      options: { plugins: { tooltip: { callbacks: { afterLabel: c => `${s.observaciones_por_hora[c.dataIndex].n} observaciones` } } } },
    });
  } else main.querySelector("#g-hora-vacio").innerHTML = '<div class="vacio">Sin observaciones de velocidad todavía. Se generan al procesar recorridos sobre calles vehiculares.</div>';

  const env = {};
  s.envios_por_dia.forEach(r => { env[r.dia] = env[r.dia] || {}; env[r.dia][r.resultado] = r.n; });
  const dias = Object.keys(env).sort();
  if (dias.length) {
    const col = { nuevo: "#2dd4bf", duplicado: "#4f8cff", rechazado: "#ef4444", conflicto: "#f59e0b" };
    grafico(main.querySelector("#g-envios"), {
      type: "bar",
      data: { labels: dias.map(x => x.slice(5)), datasets: Object.keys(col).map(k => ({ label: k, data: dias.map(x => env[x][k] || 0), backgroundColor: col[k], borderRadius: 2, maxBarThickness: 36 })) },
      options: { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } } } },
    });
  } else main.querySelector("#g-envios-vacio").innerHTML = '<div class="vacio">Sin envíos registrados en los últimos 30 días.</div>';

  main.querySelector("#t-disp").innerHTML = tabla(
    [{ titulo: "Dispositivo", clave: "id" }, { titulo: "Estado", clave: "estado" }, { titulo: "Último heartbeat", clave: "ultimo_heartbeat" }, { titulo: "Recorridos", clave: "recorridos", n: true }],
    disp.slice(0, 8),
    { formato: {
      id: v => `<span class="mono">${esc(v)}</span>`,
      estado: (v, f) => f.en_recorrido && v === "activo" ? estadoChip("en-recorrido", "en recorrido") : estadoChip(v, v.replace("_", " ")),
      ultimo_heartbeat: v => v ? hace(v) : "—",
    }, vacio: "Todavía no hay dispositivos registrados. Comparte el enlace de configuración desde Configuración." },
  );

}
