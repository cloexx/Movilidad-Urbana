import { DIAS, api, esc, grafico, kpi, num, tabla } from "../util.js";

function colorVel(v) {
  if (v == null) return "transparent";
  const t = Math.max(0, Math.min(1, (v - 5) / 40));
  const h = 0 + t * 150;  // rojo → verde
  return `hsl(${h} 65% 38%)`;
}

export async function render(main) {
  const e = await api("/api/admin/estadisticas");
  const cal = e.calidad_gps;
  const pctVal = cal.total ? 100 * cal.validos / cal.total : null;
  main.innerHTML = `
    <div class="kpis">
      ${kpi("Puntos GPS reales", num(cal.total))}
      ${kpi("Puntos válidos", pctVal == null ? "—" : num(pctVal, 1) + "<small> %</small>", `${num(cal.validos)} puntos`, "acento")}
      ${kpi("Precisión media", cal.precision_media == null ? "—" : num(cal.precision_media, 1) + "<small> m</small>", `${num(cal.mala_precision)} con más de 25 m`)}
      ${kpi("Perfiles con datos suficientes", num(e.perfiles.suficientes || 0), `de ${num(e.perfiles.total)} franjas`)}
      ${kpi("Referencias medidas (p85)", num((e.referencias.find(r => r.metodo !== "por_tipo") || {}).n || 0), `${num((e.referencias.find(r => r.metodo === "por_tipo") || {}).n || 0)} supuestas por tipo`)}
    </div>
    <div class="rejilla r2">
      <section class="tarjeta"><div class="tarjeta-cab"><h2>Velocidad media por día y hora</h2><span class="der nota">km/h · número de observaciones al pasar el cursor</span></div><div id="calor"></div></section>
      <section class="tarjeta"><div class="tarjeta-cab"><h2>Distribución de velocidades</h2></div><div style="height:250px"><canvas id="g-hist"></canvas></div><div id="hist-vacio"></div></section>
    </div>
    <div class="rejilla r2" style="margin-top:16px">
      <section class="tarjeta plana"><div class="tarjeta-cab" style="padding:14px 16px 0"><h2>Calles más lentas</h2><span class="der nota">mínimo 3 observaciones</span></div><div id="lentas"></div></section>
      <section class="tarjeta plana"><div class="tarjeta-cab" style="padding:14px 16px 0"><h2>Cobertura por tipo de vía</h2></div><div id="tipos"></div></section>
    </div>`;
  const $ = s => main.querySelector(s);
  const celdas = {};
  e.mapa_calor.forEach(c => { celdas[`${c.dia_semana}-${c.hora}`] = c; });
  let h = '<div class="calor"><div></div>' + Array.from({ length: 24 }, (_, i) => `<div>${i}</div>`).join("");
  DIAS.forEach((d, di) => {
    h += `<div style="justify-content:start">${d.slice(0, 3)}</div>`;
    for (let i = 0; i < 24; i++) {
      const c = celdas[`${di}-${i}`];
      h += `<div class="c" style="background:${c ? colorVel(c.vel) : "#111a24"}" title="${d} ${i}:00 · ${c ? `${c.vel} km/h · ${c.n} obs.` : "sin datos"}">${c && c.n >= 3 ? Math.round(c.vel) : ""}</div>`;
    }
  });
  $("#calor").innerHTML = e.mapa_calor.length ? h + "</div>" : '<div class="vacio">Sin observaciones todavía.</div>';
  if (e.histograma_velocidad.length) {
    grafico($("#g-hist"), { type: "bar", data: { labels: e.histograma_velocidad.map(r => `${r.desde}–${r.desde + 5}`), datasets: [{ label: "Observaciones", data: e.histograma_velocidad.map(r => r.n), backgroundColor: "#2dd4bf", borderRadius: 2 }] },
      options: { plugins: { legend: { display: false } }, scales: { x: { title: { display: true, text: "km/h" } } } } });
  } else $("#hist-vacio").innerHTML = '<div class="vacio">Sin observaciones todavía.</div>';
  $("#lentas").innerHTML = tabla([{ titulo: "Calle", clave: "nombre" }, { titulo: "Tipo", clave: "tipo" }, { titulo: "Obs.", clave: "n", n: true }, { titulo: "Media", clave: "vel", n: true }, { titulo: "Habitual", clave: "vel_ref", n: true }],
    e.calles_mas_lentas, { formato: { nombre: v => esc(v || "Sin nombre") }, vacio: "Aún no hay calles con 3 o más observaciones." });
  $("#tipos").innerHTML = tabla([{ titulo: "Tipo de vía", clave: "tipo" }, { titulo: "Aristas", clave: "aristas", n: true }, { titulo: "km", clave: "km", n: true }, { titulo: "Observadas", clave: "observadas", n: true }, { titulo: "km obs.", clave: "km_observados", n: true }, { titulo: "%", clave: "km", n: true }],
    e.cobertura_por_tipo, { vacio: "Sin red vial." });
  $("#tipos").querySelectorAll("tbody tr").forEach((tr, i) => {
    const r = e.cobertura_por_tipo[i];
    tr.lastElementChild.textContent = r.km ? num(100 * r.km_observados / r.km, 1) : "—";
  });
}
