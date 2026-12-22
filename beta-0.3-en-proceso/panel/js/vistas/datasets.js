import { DIAS, api, aviso, bytes, descargar, esc, fecha, num, tabla } from "../util.js";

export async function render(main) {
  const catalogo = await api("/api/admin/datasets");
  const fechas = await api("/api/admin/trafico/fechas").catch(()=>({actividad:[],recepcion:[]}));
  const q = new URLSearchParams(location.hash.split("?")[1] || "");
  main.innerHTML = `<section class="tarjeta"><h3>Dataset de tráfico por fecha y hora</h3><p class="nota">Candelaria 2026 y observaciones reales; selecciona el rango de fechas y descarga el CSV utilizado por el mapa y el video.</p><a class="btn" href="#/mapa">Abrir dataset temporal</a> <a class="btn" href="#/video">Preparar video</a></section>
    <section class="tarjeta">
      <div class="filtros" id="filtros">
        <label>Dataset<select id="tipo">${catalogo.map(c => `<option value="${c.tipo}">${esc(c.titulo)}</option>`).join("")}</select></label>
        <label id="base-fecha-label">Filtrar por<select id="base_fecha"><option value="actividad">Fecha de actividad GPS</option><option value="recepcion">Fecha de recepción en el servidor</option></select></label>
        <label id="fecha-disponible-label">Fechas con recorridos<select id="fecha-disponible"></select></label>
        <label data-f="t">Desde<input type="date" id="desde"></label>
        <label data-f="t">Hasta<input type="date" id="hasta"></label>
        <label data-f="recorrido">Recorrido<input id="recorrido" placeholder="id"></label>
        <label data-f="dispositivo">Dispositivo<input id="dispositivo" value="${esc(q.get("dispositivo") || "")}" placeholder="PM-…"></label>
        <label data-f="calle">Calle<input id="calle" placeholder="nombre o id de arista"></label>
        <label data-f="vel">Vel. mín.<input type="number" id="vel_min" style="width:90px"></label>
        <label data-f="vel">Vel. máx.<input type="number" id="vel_max" style="width:90px"></label>
        <label data-f="hora">Hora<select id="hora"><option value="">Todas</option>${Array.from({ length: 24 }, (_, h) => `<option>${h}</option>`).join("")}</select></label>
        <label data-f="dia">Día<select id="dia"><option value="">Todos</option>${DIAS.map((d, i) => `<option value="${i}">${d}</option>`).join("")}</select></label>
        <button class="btn primario" id="consultar">Consultar</button>
      </div>
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
        <span class="nota" style="margin:0">Descargar solo los registros del periodo seleccionado:</span>
        <button class="btn peq" data-x="csv">CSV</button><button class="btn peq" data-x="xlsx">XLSX</button>
        <button class="btn peq" data-x="json">JSON</button><button class="btn peq" data-x="geojson" id="b-geo">GeoJSON</button>
        <label class="chk"><input type="checkbox" id="anonimo"> Anonimizado para investigadores</label>
        <span id="sensible" class="estado error" hidden>Datos sensibles: ubicaciones individuales</span>
      </div>
    </section>
    <section class="tarjeta plana" style="margin-top:14px">
      <div id="tabla"><div class="cargando">Consultando…</div></div>
      <div class="paginador" id="pag"></div>
    </section>
    <div class="rejilla r2" style="margin-top:16px">
      <section class="tarjeta">
        <h2>Paquete por periodo</h2>
        <p class="nota">ZIP con observaciones, velocidades por calle, perfiles, anomalías, red vial y puntos anonimizados, más diccionario de datos y manifiesto SHA-256. Se guarda en <span class="mono">datos/exportes/periodos</span>.</p>
        <div class="filtros" style="margin-top:10px">
          <label>Desde<input type="date" id="p-desde"></label><label>Hasta<input type="date" id="p-hasta"></label>
          <div class="grupo-btn" id="atajos"><button data-m="0">Este mes</button><button data-m="1">Mes anterior</button><button data-m="12">Últimos 12 meses</button></div>
          <button class="btn primario" id="paquete">Generar paquete</button>
        </div>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cab"><h2>Archivos exportados</h2><button class="btn peq der" id="refrescar">Actualizar</button></div>
        <div id="exportes"></div>
      </section>
    </div>
    <section class="tarjeta" style="margin-top:16px"><div class="tarjeta-cab"><h2>Datasets guardados para video</h2><a class="btn peq der" href="#/video">Subir o preparar video</a></div><div id="archivos-video"></div></section>`;

  const $ = s => main.querySelector(s);
  let pagina = 1, orden = null, desc = false;

  function filtros() {
    const f = {};
    ["desde", "hasta", "recorrido", "dispositivo", "calle", "vel_min", "vel_max", "hora", "dia"].forEach(k => {
      const el = $("#" + k);
      if (el && !el.closest("label").hidden && el.value !== "") f[k] = el.value;
    });
    if (!$("#base-fecha-label").hidden) f.base_fecha=$("#base_fecha").value;
    return f;
  }

  function ajustar() {
    const c = catalogo.find(x => x.tipo === $("#tipo").value);
    main.querySelectorAll("#filtros [data-f]").forEach(l => { l.hidden = !c.filtros.includes(l.dataset.f); });
    $("#b-geo").disabled = !c.geojson;
    $("#sensible").hidden = !c.sensible;
    $("#base-fecha-label").hidden = !c.recepcion;
    $("#fecha-disponible-label").hidden = !c.recepcion;
    if(!c.recepcion)$("#base_fecha").value="actividad";
    fechasDisponibles();
  }

  function fechasDisponibles(){
    const list=fechas[$("#base_fecha").value]||[];
    $("#fecha-disponible").innerHTML='<option value="">'+(list.length?"Seleccionar fecha":"No hay recorridos en este servidor")+'</option>'+list.filter(x=>x.fecha).map(x=>`<option value="${esc(x.fecha)}">${esc(x.fecha)} · ${num(x.total)} recorridos</option>`).join("");
  }

  async function consultar() {
    const p = new URLSearchParams({ ...filtros(), pagina, limite: 100 });
    if (orden) { p.set("orden", orden); p.set("desc", desc); }
    try {
      const r = await api(`/api/admin/datasets/${$("#tipo").value}?` + p);
      const cols = r.columnas.map((c, i) => ({ titulo: c, clave: i, n: /(_kmh|_m|_s|observaciones|puntos|grado|latitud|longitud|pct|z$|^n_|hora|dia_semana)/.test(c) }));
      $("#tabla").innerHTML = tabla(cols, r.filas, { vacio: "No hay registros con estos filtros." });
      $("#tabla").querySelectorAll("th").forEach((th, i) => {
        th.classList.add("ord");
        th.title = "Ordenar";
        if (r.columnas[i] === orden) th.textContent += desc ? " ↓" : " ↑";
        th.onclick = () => { desc = orden === r.columnas[i] ? !desc : false; orden = r.columnas[i]; consultar(); };
      });
      const paginas = Math.max(1, Math.ceil(r.total / r.limite));
      $("#pag").innerHTML = `${num(r.total)} registros · página ${pagina} de ${num(paginas)}
        <button class="btn peq" id="ant" ${pagina <= 1 ? "disabled" : ""}>‹</button><button class="btn peq" id="sig" ${pagina >= paginas ? "disabled" : ""}>›</button>`;
      $("#ant").onclick = () => { pagina--; consultar(); };
      $("#sig").onclick = () => { pagina++; consultar(); };
    } catch (e) { $("#tabla").innerHTML = `<div class="vacio">${esc(e.message)}</div>`; }
  }

  async function exportes() {
    const l = await api("/api/admin/exportes");
    $("#exportes").innerHTML = tabla([{ titulo: "Archivo", clave: "ruta" }, { titulo: "Tamaño", clave: "bytes", n: true }, { titulo: "Fecha", clave: "modificado" }],
      l.slice(0, 25), { formato: {
        ruta: v => `<a href="/api/admin/exportes/descargar?ruta=${encodeURIComponent(v)}">${esc(v)}</a>${/^(observaciones|trafico_).+\.(csv|json|xlsx)$/i.test(v.split("/").at(-1))?` <button class="btn peq usar-video" data-id="${esc("exporte:"+v)}">Usar en video</button>`:""}`, bytes: v => bytes(v), modificado: v => fecha(v),
      }, vacio: "Aún no se exportaron archivos." });
    $("#exportes").querySelectorAll(".usar-video").forEach(b=>b.onclick=()=>{
      localStorage.setItem("puno.trafico.beta03",JSON.stringify({fuente:"archivo",archivo_id:b.dataset.id,desde:"",hasta:"",hora:12}));
      location.hash="#/video";
    });
  }
  async function archivosVideo(){
    try{
      const l=(await api("/api/admin/trafico/archivos")).filter(a=>a.tipo==="guardado");
      $("#archivos-video").innerHTML=l.length?`<table><thead><tr><th>Dataset</th><th>Periodo</th><th>Acciones</th></tr></thead><tbody>${l.map(a=>`<tr><td>${esc(a.nombre)}</td><td>${esc(a.desde)} a ${esc(a.hasta)}</td><td><a class="btn peq" href="/api/admin/trafico/archivo/descargar?id=${encodeURIComponent(a.id)}&formato=csv">CSV</a> <a class="btn peq" href="/api/admin/trafico/archivo/descargar?id=${encodeURIComponent(a.id)}&formato=json">JSON</a> <button class="btn peq usar-video" data-id="${esc(a.id)}" data-desde="${esc(a.desde)}" data-hasta="${esc(a.hasta)}">Usar en video</button></td></tr>`).join("")}</tbody></table>`:"<p class='nota'>Aún no hay datasets guardados. Usa Guardar para video en Mapa de movilidad o sube un archivo en Preparar video.</p>";
      $("#archivos-video").querySelectorAll(".usar-video").forEach(b=>b.onclick=()=>{
        localStorage.setItem("puno.trafico.beta03",JSON.stringify({fuente:"archivo",archivo_id:b.dataset.id,desde:b.dataset.desde,hasta:b.dataset.hasta,hora:12}));
        location.hash="#/video";
      });
    }catch(e){$("#archivos-video").textContent=e.message;}
  }

  main.querySelectorAll("[data-x]").forEach(b => b.addEventListener("click", () => {
    const p = new URLSearchParams(filtros());
    if ($("#anonimo").checked) p.set("anonimo", "true");
    descargar(`/api/admin/exportar/${$("#tipo").value}.${b.dataset.x}?${p}`);
    aviso("Generando archivo… también queda guardado en datos/exportes");
    setTimeout(exportes, 2500);
  }));

  const iso = d => d.toISOString().slice(0, 10);
  main.querySelectorAll("#atajos button").forEach(b => b.addEventListener("click", () => {
    const hoy = new Date(); const m = +b.dataset.m;
    let ini, fin;
    if (m === 0) { ini = new Date(hoy.getFullYear(), hoy.getMonth(), 1); fin = hoy; }
    else if (m === 1) { ini = new Date(hoy.getFullYear(), hoy.getMonth() - 1, 1); fin = new Date(hoy.getFullYear(), hoy.getMonth(), 0); }
    else { ini = new Date(hoy.getFullYear() - 1, hoy.getMonth(), hoy.getDate() + 1); fin = hoy; }
    $("#p-desde").value = iso(ini); $("#p-hasta").value = iso(fin);
  }));
  $("#paquete").onclick = async () => {
    if (!$("#p-desde").value || !$("#p-hasta").value) return aviso("Elige el periodo", true);
    $("#paquete").disabled = true;
    try {
      const r = await api(`/api/admin/paquete?desde=${$("#p-desde").value}&hasta=${$("#p-hasta").value}`, { method: "POST" });
      aviso(`Paquete generado (${bytes(r.bytes)})`);
      descargar(`/api/admin/exportes/descargar?ruta=${encodeURIComponent(r.archivo)}`);
      exportes();
    } catch (e) { aviso(e.message, true); } finally { $("#paquete").disabled = false; }
  };

  $("#tipo").addEventListener("change", () => { ajustar(); pagina = 1; orden = null; consultar(); });
  $("#base_fecha").onchange=()=>{fechasDisponibles();pagina=1;consultar();};
  $("#fecha-disponible").onchange=()=>{if($("#fecha-disponible").value){$("#desde").value=$("#hasta").value=$("#fecha-disponible").value;pagina=1;consultar();}};
  $("#consultar").onclick = () => { pagina = 1; consultar(); };
  $("#refrescar").onclick = exportes;
  if (q.get("dispositivo")) $("#tipo").value = "recorridos";
  ajustar();
  consultar();
  exportes();
  archivosVideo();
}
