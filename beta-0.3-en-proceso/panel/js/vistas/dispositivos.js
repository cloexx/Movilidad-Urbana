import { api, aviso, esc, estadoChip, fecha, hace, kpi, num, tabla } from "../util.js";

export async function render(main) {
  const lista = await api("/api/admin/dispositivos");
  const c = s => lista.filter(d => d.estado === s).length;
  main.innerHTML = `
    <div class="kpis">
      ${kpi("Registrados", num(lista.filter(d => d.estado !== "sin_registro").length))}
      ${kpi("Activos", num(c("activo")), "heartbeat < 24 h", "acento")}
      ${kpi("Inactivos", num(c("inactivo")))}
      ${kpi("En recorrido", num(lista.filter(d => d.en_recorrido && d.estado === "activo").length))}
      ${kpi("Deshabilitados", num(c("deshabilitado")))}
      ${kpi("App v1 sin registro", num(c("sin_registro")), "aparecen por sus recorridos")}
    </div>
    <section class="tarjeta plana">
      <div class="tarjeta-cab" style="padding:14px 16px 0">
        <h2>Dispositivos seudónimos</h2>
        <div class="der"><input id="buscar" placeholder="Buscar identificador o alias…"></div>
      </div>
      <div id="tabla"></div>
    </section>
    <section class="tarjeta" style="margin-top:16px" id="det" hidden></section>
    <p class="nota">Los identificadores son aleatorios y se generan en el teléfono. No se registran IMEI, número telefónico ni nombre. El alias es opcional y solo lo ve el equipo.</p>`;

  const pintar = filtro => {
    const f = lista.filter(d => !filtro || (d.id + " " + (d.alias || "") + " " + (d.codigo || "")).toLowerCase().includes(filtro));
    main.querySelector("#tabla").innerHTML = tabla([
      { titulo: "Identificador", clave: "id" }, { titulo: "Alias", clave: "alias" }, { titulo: "Estado", clave: "estado" },
      { titulo: "Vehículo", clave: "tipo_vehiculo" }, { titulo: "Último heartbeat", clave: "ultimo_heartbeat" },
      { titulo: "Último envío", clave: "ultimo_envio" }, { titulo: "Pend.", clave: "pendientes_reportados", n: true },
      { titulo: "Batería", clave: "bateria", n: true }, { titulo: "Recorridos", clave: "recorridos", n: true },
      { titulo: "Puntos", clave: "puntos", n: true }, { titulo: "App", clave: "version_app" }, { titulo: "", clave: "habilitado" },
    ], f, { formato: {
      id: v => `<span class="mono">${esc(v)}</span>`,
      estado: (v, d) => d.en_recorrido && v === "activo" ? estadoChip("en-recorrido", "en recorrido") : estadoChip(v, v.replace("_", " ")),
      ultimo_heartbeat: v => v ? `<span title="${esc(fecha(v))}">${hace(v)}</span>` : "—",
      ultimo_envio: v => v ? `<span title="${esc(fecha(v))}">${hace(v)}</span>` : "—",
      bateria: v => v == null ? "—" : v + " %", puntos: v => num(v), recorridos: v => num(v),
      habilitado: (v, d) => d.estado === "sin_registro" ? "" : `<button class="btn peq ${v ? "peligro" : ""}" data-id="${esc(d.id)}" data-h="${v ? 0 : 1}">${v ? "Deshabilitar" : "Habilitar"}</button>`,
    }, vacio: "No hay dispositivos todavía." });
    main.querySelectorAll("button[data-id]").forEach(b => b.addEventListener("click", async ev => {
      ev.stopPropagation();
      if (b.dataset.h === "0" && !confirm(`¿Deshabilitar ${b.dataset.id}? Dejará de poder enviar datos (los ya recibidos se conservan).`)) return;
      await api(`/api/admin/dispositivos/${encodeURIComponent(b.dataset.id)}`, { method: "PATCH", json: { habilitado: b.dataset.h === "1" } });
      aviso("Dispositivo actualizado");
      render(main);
    }));
    main.querySelectorAll("#tabla tbody tr").forEach(tr => tr.addEventListener("click", () => detalle(f[+tr.dataset.i])));
  };

  async function detalle(d) {
    const det = main.querySelector("#det");
    det.hidden = false;
    const hb = d.estado === "sin_registro" ? [] : await api(`/api/admin/dispositivos/${encodeURIComponent(d.id)}/heartbeats`);
    det.innerHTML = `<div class="tarjeta-cab"><h2>Dispositivo <span class="mono">${esc(d.id)}</span></h2>
      <div class="der"><a class="btn peq" href="#/recorridos?dispositivo=${encodeURIComponent(d.id)}">Ver recorridos</a>
      <a class="btn peq" href="#/datasets?dispositivo=${encodeURIComponent(d.id)}">Ver datos</a></div></div>
      <div class="form">
        <label>Alias (solo para el equipo)<input id="alias" value="${esc(d.alias || "")}" maxlength="60"></label>
        <label>Modelo<input value="${esc(d.modelo || "—")}" disabled></label>
        <label>Registrado<input value="${esc(fecha(d.registrado_en))}" disabled></label>
        <label>Android SDK<input value="${esc(d.android_sdk ?? "—")}" disabled></label>
      </div>
      <div style="margin-top:10px"><button class="btn" id="g-alias">Guardar alias</button></div>
      <div class="separador"></div><h3>Últimos heartbeats</h3>
      ${tabla([{ titulo: "Hora", clave: "t" }, { titulo: "En recorrido", clave: "en_recorrido" }, { titulo: "Pendientes", clave: "pendientes", n: true }, { titulo: "Batería", clave: "bateria", n: true }, { titulo: "App", clave: "version_app" }],
        hb.slice(0, 30), { formato: { t: v => fecha(v), en_recorrido: v => v ? "sí" : "no" }, vacio: "Sin heartbeats" })}`;
    det.querySelector("#g-alias")?.addEventListener("click", async () => {
      await api(`/api/admin/dispositivos/${encodeURIComponent(d.id)}`, { method: "PATCH", json: { alias: det.querySelector("#alias").value } });
      aviso("Alias guardado");
    });
    det.scrollIntoView({ behavior: "smooth" });
  }

  pintar("");
  main.querySelector("#buscar").addEventListener("input", e => pintar(e.target.value.toLowerCase().trim()));
}
