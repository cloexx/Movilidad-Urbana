import { DIAS, api, aviso, bytes, descargar, esc, fecha, num, tabla } from "../util.js";

export async function render(main) {
  const catalogo = await api("/api/admin/datasets");
  const q = new URLSearchParams(location.hash.split("?")[1] || "");
  main.innerHTML = `
    <section class="tarjeta">
      <div class="filtros" id="filtros">
        <label>Dataset<select id="tipo">${catalogo.map(c => `<option value="${c.tipo}">${esc(c.titulo)}</option>`).join("")}</select></label>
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
        <span class="nota" style="margin:0">Exportar con los filtros actuales:</span>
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
    </div>`;

  const $ = s => main.querySelector(s);
  let pagina = 1, orden = null, desc = false;

  function filtros() {
    const f = {};
    ["desde", "hasta", "recorrido", "dispositivo", "calle", "vel_min", "vel_max", "hora", "dia"].forEach(k => {
      const el = $("#" + k);
      if (el && !el.closest("label").hidden && el.value !== "") f[k] = el.value;
    });
    return f;
  }

  function ajustar() {
    const c = catalogo.find(x => x.tipo === $("#tipo").value);
    main.querySelectorAll("#filtros [data-f]").forEach(l => { l.hidden = !c.filtros.includes(l.dataset.f); });
    $("#b-geo").disabled = !c.geojson;
    $("#sensible").hidden = !c.sensible;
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
        ruta: v => `<a href="/api/admin/exportes/descargar?ruta=${encodeURIComponent(v)}">${esc(v)}</a>`, bytes: v => bytes(v), modificado: v => fecha(v),
      }, vacio: "Aún no se exportaron archivos." });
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
  $("#consultar").onclick = () => { pagina = 1; consultar(); };
  $("#refrescar").onclick = exportes;
  if (q.get("dispositivo")) $("#tipo").value = "recorridos";
  ajustar();
  consultar();
  exportes();
}
