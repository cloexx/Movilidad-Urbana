import { api, aviso, esc, fecha, tabla } from "../util.js";

export async function render(main) {
  const [c, fuentes] = await Promise.all([api("/api/admin/configuracion"), api("/api/admin/fuentes")]);
  const p = c.parametros;
  main.innerHTML = `
    <div class="rejilla r2">
      <section class="tarjeta">
        <h2>Conectar las apps al servidor</h2>
        ${c.url_publica ? `
          <p class="nota">Dirección pública que usarán los celulares (HTTPS):</p>
          <div class="codigo">${esc(c.url_publica)}</div>
          <p class="nota" style="margin-top:12px">Enlace de configuración automática. Envíalo por mensaje al participante: al tocarlo en el celular con la app instalada, la app guarda la dirección y la clave sin escribir nada.</p>
          <div class="codigo" id="enlace">${esc(c.enlace_app)}</div>
          <div style="display:flex;gap:8px;margin-top:10px"><button class="btn peq" id="copiar">Copiar enlace</button><a class="btn peq" href="${esc(c.url_publica)}/api/v1/salud" target="_blank" rel="noopener">Probar desde Internet ↗</a></div>
          <p class="nota">El enlace contiene la clave del proyecto: compártelo solo con participantes. Si la clave se filtra, cámbiala con <span class="mono">configurar.bat</span> y vuelve a enviar el enlace.</p>`
        : `<div class="vacio">${esc(c.advertencia_url)}</div>`}
        ${c.clave_api_configurada ? "" : '<p class="error" style="margin-top:10px">La clave del proyecto tiene el valor por defecto. Ejecuta configurar.bat.</p>'}
      </section>
      <section class="tarjeta ficha">
        <h2>Política de las apps</h2>
        <dl>
          <dt>Envío automático</dt><dd>cada ${c.politica_app.sync_dias} días (y manual)</dd>
          <dt>Retención local</dt><dd>${c.politica_app.retencion_dias} días tras confirmación</dd>
          <dt>Intervalo GPS</dt><dd>${c.politica_app.intervalo_gps_ms / 1000} s</dd>
          <dt>Panel solo local</dt><dd>${c.panel_solo_local ? "sí" : "no"}</dd>
          <dt>Proceso automático</dt><dd>cada ${c.tareas.procesar_cada_min} min</dd>
          <dt>Respaldos</dt><dd>cada ${c.tareas.respaldo_cada_h} h · se conservan ${c.tareas.respaldos_conservar}</dd>
          <dt>Recorte anonimizado</dt><dd>${c.privacidad.recorte_extremos_m} m en cada extremo</dd>
          <dt>Decimales anonimizados</dt><dd>${c.privacidad.decimales_anonimo}</dd>
        </dl>
        <p class="nota">Se modifican en <span class="mono">servidor/.env</span> y se aplican al reiniciar.</p>
      </section>
    </div>
    <div class="rejilla r2" style="margin-top:16px">
      <section class="tarjeta ficha">
        <h2>Parámetros científicos (artículo)</h2>
        <dl>
          <dt>Precisión GPS máxima</dt><dd>${p.precision_max_m} m</dd><dt>Salto máximo</dt><dd>${p.vel_max_kmh} km/h</dd>
          <dt>Distancia a la arista</dt><dd>≤ ${p.dist_max_arista_m} m (STRtree)</dd><dt>Puntos por tramo</dt><dd>≥ ${p.min_puntos_tramo}</dd>
          <dt>Observaciones por franja</dt><dd>≥ ${p.min_obs_franja}</dd><dt>Velocidad habitual</dt><dd>p${p.percentil_ref} con ≥ ${p.min_obs_referencia} obs.</dd>
          <dt>Normal / lenta</dt><dd>≥ ${p.umbral_normal * 100} % / ≥ ${p.umbral_lenta * 100} %</dd>
          <dt>Anomalía</dt><dd>caída ≥ ${p.caida_min * 100} %, z ≤ −${p.z_min}, historial ≥ ${p.min_obs_historial}</dd>
          <dt>Referencia por tipo</dt><dd style="font-size:11px">${Object.entries(p.ref_por_tipo).map(([k, v]) => `${k} ${v}`).join(" · ")}</dd>
        </dl>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Integraciones externas</h2><a class="der" href="/api/docs" target="_blank" rel="noopener">Documentación de la API ↗</a></div>
        <p class="nota">Preparado para taxis, transporte público, turismo, sistemas universitarios u otros recolectores. No hay integraciones comerciales activas: cada socio recibe un identificador y una clave propios.</p>
        <div class="filtros" style="margin-top:10px">
          <label>Nombre<input id="f-nombre" placeholder="Cooperativa de taxis…"></label>
          <label>Tipo<select id="f-tipo"><option>taxi</option><option>transporte_publico</option><option>turismo</option><option>movilidad</option><option>universidad</option><option>recolector</option><option>otro</option></select></label>
          <button class="btn" id="f-crear">Crear credencial</button>
        </div>
        <div id="f-clave"></div>
        <div id="fuentes"></div>
      </section>
    </div>
    <section class="tarjeta ficha" style="margin-top:16px"><h2>Rutas de almacenamiento</h2><dl>${Object.entries(c.rutas).map(([k, v]) => `<dt>${esc(k)}</dt><dd style="font-size:11.5px">${esc(v)}</dd>`).join("")}</dl></section>`;
  const $ = s => main.querySelector(s);
  $("#copiar")?.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(c.enlace_app); aviso("Enlace copiado"); } catch { aviso("Selecciona y copia el enlace manualmente", true); }
  });
  $("#fuentes").innerHTML = tabla([{ titulo: "Id", clave: "id" }, { titulo: "Nombre", clave: "nombre" }, { titulo: "Tipo", clave: "tipo" }, { titulo: "Creada", clave: "creada_en" }, { titulo: "", clave: "activa" }],
    fuentes, { formato: { id: v => `<span class="mono">${esc(v)}</span>`, creada_en: v => fecha(v),
      activa: (v, f) => `<button class="btn peq" data-f="${esc(f.id)}" data-a="${v ? 0 : 1}">${v ? "Desactivar" : "Activar"}</button>` }, vacio: "Sin fuentes externas." });
  main.querySelectorAll("[data-f]").forEach(b => b.onclick = async () => {
    await api(`/api/admin/fuentes/${encodeURIComponent(b.dataset.f)}/activa?activa=${b.dataset.a === "1"}`, { method: "POST" }); render(main);
  });
  $("#f-crear").onclick = async () => {
    try {
      const r = await api("/api/admin/fuentes", { method: "POST", json: { nombre: $("#f-nombre").value, tipo: $("#f-tipo").value } });
      $("#f-clave").innerHTML = `<p class="nota">Credencial creada. ${esc(r.aviso)}</p><div class="codigo">X-Fuente: ${esc(r.id)}<br>X-Fuente-Clave: ${esc(r.clave)}</div>`;
    } catch (e) { aviso(e.message, true); }
  };
}
