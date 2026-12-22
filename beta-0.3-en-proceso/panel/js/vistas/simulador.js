// SIMULADOR: escenarios sintéticos, completamente separados de los datos reales.
import { COLOR, api, aviso, crearMapa, descargar, esc, grafico, kpi, leyenda, num } from "../util.js";

const TIPOS_VIA = ["primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "service"];

export async function render(main, ctx) {
  ctx.fuente(true);
  const [pl, lista] = await Promise.all([api("/api/admin/simulador/plantillas"), api("/api/admin/simulador/escenarios")]);
  main.innerHTML = `
    <div class="banda-sim"><b>SIMULACIÓN</b> ${esc(pl.aviso.replace(/^SIMULACIÓN\s*—\s*/, ""))} Se guardan en <span class="mono">datos/simulacion.db</span>, separada de la base real.</div>
    <div class="rejilla r-23">
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Parámetros del escenario</h2>
          <div class="der">
            <select id="esc"><option value="">— Nuevo escenario —</option>${lista.map(e => `<option value="${e.id}">#${e.id} · ${esc(e.nombre)} (${e.estado})</option>`).join("")}</select>
            <button class="btn peq peligro" id="borrar" disabled>Eliminar</button>
          </div>
        </div>
        <div class="form" id="form">
          <label style="grid-column:span 2">Nombre<input name="nombre"></label>
          <label>Fecha inicial<input type="date" name="fecha_inicio"></label>
          <label>Fecha final<input type="date" name="fecha_fin"></label>
          <label>Recorridos por día (base)<input type="number" name="recorridos_por_dia" min="1" max="2000"></label>
          <label>Cantidad de vehículos<input type="number" name="vehiculos" min="1" max="5000"></label>
          <label>Adopción en el tiempo<select name="adopcion"><option value="logistica">Logística (lenta → rápida → estable)</option><option value="lineal">Lineal</option><option value="constante">Constante</option></select></label>
          <label>Horarios<select name="horario">${Object.keys(pl.horarios).map(h => `<option>${h}</option>`).join("")}</select></label>
          <label>Intensidad de circulación <b class="mono" id="int-v"></b><input type="range" name="intensidad" min="0" max="2" step="0.05"></label>
          <label>Variación aleatoria <b class="mono" id="var-v"></b><input type="range" name="variacion" min="0" max="0.6" step="0.01"></label>
          <label>Factor fin de semana<input type="number" name="factor_fin_semana" min="0" max="2" step="0.05"></label>
          <label>Semilla<input type="number" name="semilla"></label>
          <label>Aristas mín. por recorrido<input type="number" name="longitud_min" min="1"></label>
          <label>Aristas máx. por recorrido<input type="number" name="longitud_max" min="1"></label>
          <label style="grid-column:1/-1">Calles de inicio (opcional, separadas por coma)<input name="calles" placeholder="Jirón Lima, Avenida El Sol…"></label>
        </div>
        <details style="margin-top:12px"><summary class="nota" style="cursor:pointer">Velocidades libres por tipo de vía (km/h)</summary>
          <div class="form" style="margin-top:10px">${TIPOS_VIA.map(t => `<label>${t}<input type="number" data-vel="${t}" min="5" max="90"></label>`).join("")}</div>
        </details>
        <div class="separador"></div>
        <div class="tarjeta-cab"><h2>Eventos y variaciones del tránsito</h2>
          <div class="der"><select id="plantilla">${pl.eventos.map((e, i) => `<option value="${i}">${esc(e.nombre)}</option>`).join("")}</select><button class="btn peq" id="agregar">+ Agregar evento</button></div>
        </div>
        <p class="nota">Plantillas configurables: las fechas y zonas son sugerencias editables, no registros históricos. Intensidad = fracción de la velocidad que se conserva (0,4 = 60 % más lento). Demanda = multiplicador de recorridos.</p>
        <div id="eventos" class="rejilla" style="margin-top:10px"></div>
        <div style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap">
          <button class="btn" id="guardar">Guardar escenario</button>
          <button class="btn primario" id="ejecutar">Guardar y ejecutar simulación</button>
          <label class="btn" style="display:inline-flex">Importar JSON<input type="file" id="importar" accept=".json" hidden></label>
        </div>
        <div id="progreso" style="margin-top:12px" hidden><div class="barra-prog"><i style="width:0"></i></div><p class="nota" id="prog-txt"></p></div>
      </section>
      <section class="tarjeta" id="resumen"><h2>Resultados</h2><div class="vacio">Guarda y ejecuta un escenario para ver su evolución.</div></section>
    </div>
    <section class="tarjeta" style="margin-top:16px" id="evolucion" hidden>
      <div class="tarjeta-cab"><h2>Evolución del escenario</h2>
        <div class="der">
          <div class="grupo-btn" id="modo"><button data-m="cobertura" class="activo">Cobertura</button><button data-m="transito">Tránsito</button></div>
          <label>Estado vial<select id="ventana"><option value="1">Día exacto</option><option value="30">Perfil de 30 días</option></select></label>
          <label>Hora<select id="hora"><option value="">Todas</option>${Array.from({ length: 24 }, (_, h) => `<option>${h}</option>`).join("")}</select></label>
          <button class="btn peq" id="exp-json">Exportar JSON</button><button class="btn peq" id="exp-csv">Exportar CSV</button>
        </div>
      </div>
      <div class="filtros" style="margin:10px 0">
        <label>Video desde<input type="date" id="video-desde"></label><label>Hasta<input type="date" id="video-hasta"></label>
        <button class="btn primario" id="video-sim">Guardar y preparar video</button>
        <a class="btn" href="#/mapa">Ver dataset Candelaria (red completa por hora)</a>
      </div>
      <div class="linea-tiempo">
        <div class="controles">
          <button class="btn peq" id="atras">⏮</button><button class="btn peq" id="menos">‹ Día</button>
          <button class="btn peq primario" id="play">▶ Reproducir</button>
          <button class="btn peq" id="mas">Día ›</button><button class="btn peq" id="adelante">⏭</button>
          <input type="date" id="ir-fecha">
          <span class="mono" id="dia-txt" style="margin-left:auto"></span>
        </div>
        <input type="range" id="dia" min="0" value="0">
        <div class="hitos" id="hitos"></div>
      </div>
      <div class="kpis" id="kpis-dia" style="margin-top:14px"></div>
      <div class="rejilla r-32">
        <div style="position:relative"><div class="sello-sim">SIMULACIÓN</div><div id="mapa" class="mapa"></div><div id="ley" style="margin-top:8px"></div></div>
        <div class="rejilla" style="align-content:start">
          <div class="tarjeta"><h3>Cobertura acumulada (%)</h3><div style="height:150px"><canvas id="g-cob"></canvas></div></div>
          <div class="tarjeta"><h3>Recorridos por día y perfiles válidos</h3><div style="height:150px"><canvas id="g-rec"></canvas></div></div>
        </div>
      </div>
    </section>`;

  const $ = s => main.querySelector(s);
  const form = $("#form");
  let eventos = [], actual = null, linea = [], capas = {}, mapa = null, play = null, modo = "cobertura", gCob = null, gRec = null,versionResultados=0;

  function cargarFormulario(p) {
    const d = { ...pl.parametros, ...p };
    form.querySelectorAll("[name]").forEach(el => {
      const v = d[el.name];
      el.value = Array.isArray(v) ? v.join(", ") : (v ?? "");
    });
    if (!d.fecha_inicio) {
      const hoy = new Date();
      form.fecha_inicio.value = hoy.toISOString().slice(0, 10);
      form.fecha_fin.value = new Date(hoy.getFullYear() + 1, hoy.getMonth(), hoy.getDate() - 1).toISOString().slice(0, 10);
    }
    main.querySelectorAll("[data-vel]").forEach(el => { el.value = (d.velocidades || {})[el.dataset.vel] ?? ""; });
    eventos = JSON.parse(JSON.stringify(d.eventos || []));
    pintarEventos(); etiquetas();
  }
  form.fecha_inicio = form.querySelector("[name=fecha_inicio]");
  form.fecha_fin = form.querySelector("[name=fecha_fin]");

  function etiquetas() {
    $("#int-v").textContent = (+form.querySelector("[name=intensidad]").value).toFixed(2);
    $("#var-v").textContent = (+form.querySelector("[name=variacion]").value).toFixed(2);
  }
  form.addEventListener("input", etiquetas);

  function leerFormulario() {
    const p = {};
    form.querySelectorAll("[name]").forEach(el => { p[el.name] = el.type === "number" || el.type === "range" ? +el.value : el.value; });
    p.calles = p.calles ? p.calles.split(",").map(s => s.trim()).filter(Boolean) : [];
    p.velocidades = {};
    main.querySelectorAll("[data-vel]").forEach(el => { if (el.value) p.velocidades[el.dataset.vel] = +el.value; });
    leerEventos();
    p.eventos = eventos;
    return p;
  }

  function pintarEventos() {
    $("#eventos").innerHTML = eventos.length ? eventos.map((e, i) => `
      <div class="evento" data-i="${i}">
        <div class="evento-cab"><input data-k="nombre" value="${esc(e.nombre)}"><button class="btn peq peligro" data-quitar="${i}">Quitar</button></div>
        <div class="form">
          <label>Fecha de inicio<input type="date" data-k="fecha_inicio" value="${esc(e.fecha_inicio || "")}"></label>
          <label>Duración (días)<input type="number" data-k="dias" min="1" value="${e.dias}"></label>
          <label>Hora inicio<input type="number" data-k="hora_inicio" min="0" max="23" value="${e.hora_inicio}"></label>
          <label>Hora fin<input type="number" data-k="hora_fin" min="0" max="23" value="${e.hora_fin}"></label>
          <label>Zona: latitud<input type="number" step="0.0001" data-k="zona.lat" value="${e.zona?.lat ?? ""}"></label>
          <label>Zona: longitud<input type="number" step="0.0001" data-k="zona.lon" value="${e.zona?.lon ?? ""}"></label>
          <label>Radio (m)<input type="number" data-k="zona.radio_m" value="${e.zona?.radio_m ?? 300}"></label>
          <label>Intensidad (0–1)<input type="number" step="0.05" min="0" max="1.5" data-k="intensidad" value="${e.intensidad}"></label>
          <label>Demanda (×)<input type="number" step="0.05" min="0" max="5" data-k="demanda" value="${e.demanda}"></label>
          <label class="chk" style="align-self:end"><input type="checkbox" data-k="cierre" ${e.cierre ? "checked" : ""}> Cierre de calles</label>
          <label style="grid-column:1/-1">Calles involucradas (coma)<input data-k="calles" value="${esc((e.calles || []).join(", "))}"></label>
        </div>
      </div>`).join("") : '<div class="vacio">Sin eventos: el escenario usa solo variaciones horarias y aleatorias.</div>';
    main.querySelectorAll("[data-quitar]").forEach(b => b.addEventListener("click", () => { leerEventos(); eventos.splice(+b.dataset.quitar, 1); pintarEventos(); }));
  }

  function leerEventos() {
    main.querySelectorAll("#eventos .evento").forEach(div => {
      const e = eventos[+div.dataset.i];
      div.querySelectorAll("[data-k]").forEach(el => {
        const k = el.dataset.k;
        let v = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value;
        if (k === "calles") v = el.value.split(",").map(s => s.trim()).filter(Boolean);
        if (k.startsWith("zona.")) { e.zona = e.zona || {}; e.zona[k.slice(5)] = v; } else e[k] = v;
      });
    });
  }

  $("#agregar").onclick = () => {
    leerEventos();
    const t = JSON.parse(JSON.stringify(pl.eventos[+$("#plantilla").value]));
    const anio = (form.fecha_inicio.value || new Date().toISOString()).slice(0, 4);
    t.fecha_inicio = `${anio}-${t.mes_dia}`;
    if (t.fecha_inicio < form.fecha_inicio.value) t.fecha_inicio = `${+anio + 1}-${t.mes_dia}`;
    delete t.mes_dia;
    eventos.push(t); pintarEventos();
  };

  async function guardar() {
    const p = leerFormulario();
    const q = actual ? `?escenario_id=${actual}` : "";
    const r = await api("/api/admin/simulador/escenarios" + q, { method: "POST", json: p });
    actual = r.id;
    return r.id;
  }

  $("#guardar").onclick = async () => { try { await guardar(); aviso("Escenario guardado"); recargarLista(); } catch (e) { aviso(e.message, true); } };
  $("#ejecutar").onclick = async () => {
    try {
      const id = await guardar();
      await api(`/api/admin/simulador/escenarios/${id}/ejecutar`, { method: "POST" });
      $("#progreso").hidden = false;
      const t = setInterval(async () => {
        const l = await api(`/api/admin/simulador/escenarios/${id}/linea`);
        const p = l.progreso || {};
        if (p.estado === "ejecutando") {
          $("#progreso i").style.width = p.dias ? `${100 * p.dia / p.dias}%` : "5%";
          $("#prog-txt").textContent = `Simulando día ${p.dia ?? 0} de ${p.dias ?? "…"}`;
          return;
        }
        clearInterval(t);
        $("#progreso").hidden = true;
        if (p.estado === "error") return aviso("Error en la simulación: " + p.error, true);
        aviso("Simulación terminada");
        recargarLista(id);
        mostrarResultados(id);
      }, 700);
      ctx.alSalir(() => clearInterval(t));
    } catch (e) { aviso(e.message, true); }
  };

  $("#importar").onchange = async ev => {
    const f = ev.target.files[0]; if (!f) return;
    try {
      const j = JSON.parse(await f.text());
      actual = null; $("#esc").value = "";
      cargarFormulario(j.parametros || j);
      aviso("Parámetros importados: guarda para crear el escenario");
    } catch { aviso("Archivo JSON no válido", true); }
  };

  async function recargarLista(sel) {
    const l = await api("/api/admin/simulador/escenarios");
    $("#esc").innerHTML = `<option value="">— Nuevo escenario —</option>` + l.map(e => `<option value="${e.id}">#${e.id} · ${esc(e.nombre)} (${e.estado})</option>`).join("");
    if (sel || actual) $("#esc").value = sel || actual;
    $("#borrar").disabled = !$("#esc").value;
    return l;
  }

  $("#esc").onchange = async () => {
    const id = +$("#esc").value || null;
    actual = id;
    versionResultados++;
    $("#borrar").disabled = !id;
    const l = await api("/api/admin/simulador/escenarios");
    if(actual!==id)return;
    const e = l.find(x => x.id === id);
    cargarFormulario(e ? e.parametros : {});
    if (e && e.estado === "ejecutado") mostrarResultados(id); else { $("#evolucion").hidden = true; $("#resumen").innerHTML = '<h2>Resultados</h2><div class="vacio">Escenario sin ejecutar.</div>'; }
  };
  $("#borrar").onclick = async () => {
    if (!actual || !confirm("¿Eliminar el escenario y sus resultados simulados?")) return;
    await api(`/api/admin/simulador/escenarios/${actual}`, { method: "DELETE" });
    actual = null; cargarFormulario({}); recargarLista(); $("#evolucion").hidden = true;
  };

  async function mostrarResultados(id) {
    const version=++versionResultados;
    const l = await api(`/api/admin/simulador/escenarios/${id}/linea`);
    if(version!==versionResultados||actual!==id)return;
    linea = l.dias;
    if (!linea.length) return;
    const ult = linea[linea.length - 1];
    $("#resumen").innerHTML = `<h2>Resultados · <span style="color:var(--sim)">simulados</span></h2>
      <div class="kpis" style="grid-template-columns:1fr 1fr;margin:12px 0 0">
        ${kpi("Días", num(linea.length))}${kpi("Observaciones", num(ult.obs_acumuladas))}
        ${kpi("Cobertura final", num(ult.cobertura_pct, 1) + "<small> %</small>", `${num(ult.aristas_acumuladas)} aristas`, "acento")}
        ${kpi("Perfiles válidos", num(ult.perfiles_validos), "franjas con ≥ 3 obs.")}
      </div>`;
    $("#evolucion").hidden = false;
    $("#dia").max = linea.length - 1;
    $("#ir-fecha").min = linea[0].fecha; $("#ir-fecha").max = ult.fecha;
    $("#video-desde").min=$("#video-hasta").min=linea[0].fecha;
    $("#video-desde").max=$("#video-hasta").max=ult.fecha;
    $("#video-desde").value=linea[0].fecha;$("#video-hasta").value=linea[Math.min(6,linea.length-1)].fecha;
    const hitos = [0, 6, 29, 89, 179, 364].filter(d => d < linea.length);
    if (!hitos.includes(linea.length - 1)) hitos.push(linea.length - 1);
    $("#hitos").innerHTML = hitos.map(d => `<button data-d="${d}">Día ${d + 1}</button>`).join("");
    main.querySelectorAll("#hitos button").forEach(b => b.onclick = () => irA(+b.dataset.d));

    if (!mapa) {
      const geo = await api("/api/admin/grafo/aristas");
      if(version!==versionResultados||actual!==id)return;
      mapa = crearMapa($("#mapa"), { zoom: 14 });
      const lienzo = L.canvas();
      Object.entries(geo).forEach(([eid, a]) => {
        capas[eid] = L.polyline(a.c.map(([x, y]) => [y, x]), { renderer: lienzo, color: "#2a3646", weight: 1.3, opacity: .8 })
          .bindTooltip(`${esc(a.n || "Sin nombre")} · ${a.t}`, { sticky: true }).addTo(mapa);
      });
    }
    gCob?.destroy(); gRec?.destroy();
    gCob = grafico($("#g-cob"), { type: "line", data: { labels: linea.map(d => d.dia + 1), datasets: [{ data: linea.map(d => d.cobertura_pct), borderColor: COLOR.sim, pointRadius: 0, fill: true, backgroundColor: "rgba(192,132,252,.12)" }] },
      options: { animation: false, plugins: { legend: { display: false } }, scales: { x: { ticks: { maxTicksLimit: 8 } }, y: { min: 0, max: 100 } } } });
    gRec = grafico($("#g-rec"), { data: { labels: linea.map(d => d.dia + 1), datasets: [
      { type: "bar", label: "Recorridos", data: linea.map(d => d.recorridos), backgroundColor: "rgba(192,132,252,.5)", yAxisID: "y" },
      { type: "line", label: "Perfiles válidos", data: linea.map(d => d.perfiles_validos), borderColor: "#2dd4bf", pointRadius: 0, yAxisID: "y2" }] },
      options: { animation: false, scales: { x: { ticks: { maxTicksLimit: 8 } }, y2: { position: "right", grid: { display: false } } } } });
    irA(0);
  }

  let solicitud = 0;
  async function irA(d) {
    d = Math.max(0, Math.min(linea.length - 1, d));
    $("#dia").value = d;
    const info = linea[d];
    $("#dia-txt").textContent = `Día ${d + 1} de ${linea.length} · ${info.fecha}`;
    $("#ir-fecha").value = info.fecha;
    const ev = JSON.parse(info.eventos || "[]");
    $("#kpis-dia").innerHTML = `
      ${kpi("Recorridos del día", num(info.recorridos))}${kpi("Observaciones del día", num(info.observaciones))}
      ${kpi("Aristas nuevas", num(info.aristas_nuevas))}${kpi("Cobertura", num(info.cobertura_pct, 1) + "<small> %</small>", `${num(info.km_acumulados, 1)} km`, "acento")}
      ${kpi("Perfiles válidos", num(info.perfiles_validos))}${kpi("Velocidad media", info.vel_media == null ? "—" : num(info.vel_media, 1) + "<small> km/h</small>")}
      ${kpi("Eventos activos", num(ev.length), ev.map(esc).join(", ") || "ninguno", ev.length ? "alerta" : "")}`;
    const s = ++solicitud;
    const q = new URLSearchParams();
    q.set("ventana",$("#ventana").value);
    if ($("#hora").value !== "") q.set("hora", $("#hora").value);
    const est = await api(`/api/admin/simulador/escenarios/${actual}/dia/${d}?${q}`);
    if (s !== solicitud) return;
    const nuevas = new Set(est.nuevas);
    for (const [eid, capa] of Object.entries(capas)) {
      const e = est.aristas[eid];
      if (!e || (modo==="cobertura" && !e[2])) { capa.setStyle({ color: "#2a3646", weight: 1.1, opacity: .7,dashArray:null }); continue; }
      if (modo === "cobertura") capa.setStyle({ color: nuevas.has(eid) ? "#ffffff" : COLOR.sim, weight: nuevas.has(eid) ? 4 : 2.6, opacity: .95,dashArray:null });
      else capa.setStyle({ color: e[0]==="cerrada"?"#b6c1cf":COLOR[e[0]] || COLOR.sin_datos, weight: ["normal", "lenta", "muy_lenta","cerrada"].includes(e[0]) ? 3.5 : 1.6, opacity: .95,dashArray:e[0]==="cerrada"?"6 5":null });
    }
    $("#ley").innerHTML = modo === "cobertura"
      ? leyenda([[COLOR.sim, "Arista cubierta (acumulado)"], ["#ffffff", "Cubierta este día"], ["#2a3646", "Aún sin datos"]])
      : leyenda([[COLOR.normal, "Vía rápida"], [COLOR.lenta, "Tráfico normal"], [COLOR.muy_lenta, "Saturada"], ["#b6c1cf","Cierre simulado"],[COLOR.insuficiente, "Menos de 3 muestras"], ["#2a3646", "Sin datos"]]);
  }

  $("#dia").addEventListener("input", () => irA(+$("#dia").value));
  $("#menos").onclick = () => irA(+$("#dia").value - 1);
  $("#mas").onclick = () => irA(+$("#dia").value + 1);
  $("#atras").onclick = () => irA(0);
  $("#adelante").onclick = () => irA(linea.length - 1);
  $("#ir-fecha").onchange = () => { const i = linea.findIndex(x => x.fecha === $("#ir-fecha").value); if (i >= 0) irA(i); };
  $("#hora").onchange = () => irA(+$("#dia").value);
  $("#ventana").onchange = () => irA(+$("#dia").value);
  $("#video-sim").onclick=async()=>{
    const b=$("#video-sim");b.disabled=true;
    try{
      const q=new URLSearchParams({desde:$("#video-desde").value,hasta:$("#video-hasta").value});
      const meta=await api(`/api/admin/trafico/escenario/${actual}/guardar?${q}`,{method:"POST"});
      localStorage.setItem("puno.trafico.beta03",JSON.stringify({fuente:"archivo",archivo_id:meta.id,desde:meta.desde,hasta:meta.hasta,hora:12}));
      location.hash="#/video";
    }catch(e){aviso(e.message,true);}finally{b.disabled=false;}
  };
  main.querySelectorAll("#modo button").forEach(b => b.onclick = () => {
    main.querySelectorAll("#modo button").forEach(x => x.classList.toggle("activo", x === b));
    modo = b.dataset.m; irA(+$("#dia").value);
  });
  $("#play").onclick = () => {
    if (play) { clearInterval(play); play = null; $("#play").textContent = "▶ Reproducir"; return; }
    $("#play").textContent = "❚❚ Pausar";
    play = setInterval(() => {
      const d = +$("#dia").value + Math.max(1, Math.round(linea.length / 120));
      if (d >= linea.length) { clearInterval(play); play = null; $("#play").textContent = "▶ Reproducir"; irA(linea.length - 1); return; }
      irA(d);
    }, 450);
  };
  ctx.alSalir(() => play && clearInterval(play));
  $("#exp-json").onclick = () => descargar(`/api/admin/simulador/escenarios/${actual}/exportar?formato=json`);
  $("#exp-csv").onclick = () => descargar(`/api/admin/simulador/escenarios/${actual}/exportar?formato=csv`);

  cargarFormulario({});
  const ejecutado = lista.find(e => e.estado === "ejecutado");
  if (ejecutado) { $("#esc").value = ejecutado.id; $("#esc").onchange(); }
}
