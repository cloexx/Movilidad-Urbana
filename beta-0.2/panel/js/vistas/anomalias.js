import { api, aviso, crearMapa, esc, estadoChip, fecha, kpi, num, tabla } from "../util.js";

export async function render(main) {
  const lista = await api("/api/admin/anomalias");
  const cuenta = e => lista.filter(a => a.estado_revision === e).length;
  main.innerHTML = `
    <div class="kpis">
      ${kpi("Posibles anomalías", num(lista.length), "caída ≥ 50 % y z ≤ −2", lista.length ? "alerta" : "")}
      ${kpi("Sin revisar", num(cuenta("posible")))}
      ${kpi("Confirmadas", num(cuenta("confirmada")), "", "acento")}
      ${kpi("Descartadas", num(cuenta("descartada")))}
      ${kpi("Simuladas", num(lista.filter(a => a.simulado).length), "no usar como reales")}
    </div>
    <div class="rejilla r-32">
      <section class="tarjeta plana"><div id="tabla"></div></section>
      <section class="tarjeta ficha" id="det"><h2>Revisión</h2><p class="nota">El sistema no atribuye causas: una alerta puede deberse a congestión, una obra, un evento o ruido del GPS. Selecciona una para verificarla.</p><div id="m" class="mapa" style="height:300px;margin-top:10px"></div></section>
    </div>`;
  const mapa = crearMapa(main.querySelector("#m"), { zoom: 14 });
  let capa = null;
  const calles = await api("/api/admin/calles");
  const geo = {};
  calles.features.forEach(f => { geo[f.properties.edge_id] = f; });

  main.querySelector("#tabla").innerHTML = tabla([
    { titulo: "Fecha", clave: "t" }, { titulo: "Calle", clave: "nombre" }, { titulo: "Observada", clave: "vel_obs", n: true },
    { titulo: "Histórica", clave: "vel_hist", n: true }, { titulo: "Variación", clave: "variacion_pct", n: true },
    { titulo: "z", clave: "z", n: true }, { titulo: "Historial", clave: "n_hist", n: true }, { titulo: "Estado", clave: "estado_revision" },
  ], lista, { formato: {
    t: (v, a) => fecha(v) + (a.simulado ? ' <span class="insignia sim">sim</span>' : ""),
    vel_obs: v => num(v, 1) + " km/h", vel_hist: v => num(v, 1) + " km/h", variacion_pct: v => num(v, 1) + " %",
    z: v => v == null ? "—" : num(v, 2), estado_revision: v => estadoChip(v),
  }, vacio: "No se han detectado posibles anomalías. Se requieren al menos 5 observaciones previas de la misma calle en la misma franja." });

  main.querySelectorAll("#tabla tbody tr").forEach(tr => tr.addEventListener("click", () => {
    const a = lista[+tr.dataset.i];
    const det = main.querySelector("#det");
    det.querySelector("h2").textContent = a.nombre || "Calle sin nombre";
    det.querySelector(".nota").innerHTML = `
      <dl><dt>Fecha</dt><dd>${fecha(a.t)}</dd><dt>Velocidad observada</dt><dd>${num(a.vel_obs, 1)} km/h</dd>
      <dt>Media histórica</dt><dd>${num(a.vel_hist, 1)} ± ${num(a.desv_hist, 1)} km/h (${a.n_hist} obs.)</dd>
      <dt>Variación</dt><dd>${num(a.variacion_pct, 1)} %</dd><dt>Puntaje z</dt><dd>${a.z == null ? "—" : num(a.z, 2)}</dd></dl>
      <label style="margin-top:10px">Nota de verificación<textarea id="nota" rows="2">${esc(a.nota || "")}</textarea></label>
      <div style="display:flex;gap:8px;margin-top:8px">
        <button class="btn peq" data-e="confirmada">Confirmar</button><button class="btn peq" data-e="descartada">Descartar</button><button class="btn peq" data-e="posible">Pendiente</button>
      </div>`;
    det.querySelectorAll("[data-e]").forEach(b => b.onclick = async () => {
      await api(`/api/admin/anomalias/${a.observacion_id}/revision`, { method: "POST", json: { estado: b.dataset.e, nota: det.querySelector("#nota").value } });
      aviso("Revisión guardada"); render(main);
    });
    if (capa) capa.remove();
    if (geo[a.edge_id]) {
      capa = L.geoJSON(geo[a.edge_id], { style: { color: "#ef4444", weight: 8 } }).addTo(mapa);
      mapa.fitBounds(capa.getBounds(), { maxZoom: 17, padding: [40, 40] });
    }
  }));
}
