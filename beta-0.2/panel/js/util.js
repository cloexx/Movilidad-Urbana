// ==========================================================
// Utilidades compartidas del panel
// ==========================================================

export const DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
export const COLOR = {
  normal: "#22c55e", lenta: "#f59e0b", muy_lenta: "#ef4444",
  insuficiente: "#5b6b7d", sin_datos: "#334155", observada: "#2dd4bf", sim: "#c084fc",
};
export const NOMBRE_ESTADO = {
  normal: "Normal", lenta: "Lenta", muy_lenta: "Muy lenta",
  insuficiente: "Información insuficiente", sin_datos: "Sin datos",
};

export class ErrorApi extends Error {
  constructor(status, msg) { super(msg); this.status = status; }
}

export async function api(ruta, opciones = {}) {
  const op = { credentials: "same-origin", ...opciones, headers: { ...(opciones.headers || {}) } };
  if (op.json !== undefined) {
    op.body = JSON.stringify(op.json);
    op.headers["Content-Type"] = "application/json";
    delete op.json;
  }
  const r = await fetch(ruta, op);
  if (r.status === 401 && !ruta.endsWith("/login") && !ruta.endsWith("/sesion")) {
    window.dispatchEvent(new CustomEvent("sin-sesion"));
  }
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* texto */ }
    throw new ErrorApi(r.status, msg);
  }
  const tipo = r.headers.get("content-type") || "";
  return tipo.includes("json") ? r.json() : r;
}

export const $ = (sel, raiz = document) => raiz.querySelector(sel);
export const $$ = (sel, raiz = document) => [...raiz.querySelectorAll(sel)];

export function esc(t) {
  return String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function num(v, dec = 0) {
  if (v === null || v === undefined || v === "" || !Number.isFinite(Number(v))) return "—";
  return Number(v).toLocaleString("es-PE", { maximumFractionDigits: dec, minimumFractionDigits: 0 });
}

export function bytes(b) {
  if (!b && b !== 0) return "—";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0; let x = b;
  while (x >= 1024 && i < u.length - 1) { x /= 1024; i++; }
  return `${x.toLocaleString("es-PE", { maximumFractionDigits: 1 })} ${u[i]}`;
}

export function fecha(v, conHora = true) {
  if (!v) return "—";
  const d = typeof v === "number" ? new Date(v) : new Date(v);
  if (isNaN(d)) return esc(v);
  return d.toLocaleString("es-PE", { timeZone: "America/Lima", dateStyle: "medium", ...(conHora ? { timeStyle: "short" } : {}) });
}

export function hace(v) {
  if (!v) return "nunca";
  const s = (Date.now() - new Date(v).getTime()) / 1000;
  if (s < 60) return "hace segundos";
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  return `hace ${Math.round(s / 86400)} d`;
}

export function duracion(s) {
  if (s === null || s === undefined) return "—";
  s = Math.round(s);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return h ? `${h} h ${m} min` : m ? `${m} min ${x} s` : `${x} s`;
}

export function aviso(texto, mal = false) {
  const d = document.createElement("div");
  d.className = "aviso" + (mal ? " mal" : "");
  d.textContent = texto;
  $("#avisos").appendChild(d);
  setTimeout(() => d.remove(), mal ? 7000 : 4000);
}

export function html(estructura) {
  const t = document.createElement("template");
  t.innerHTML = estructura.trim();
  return t.content;
}

export function kpi(etiqueta, valor, extra = "", clase = "") {
  const texto = /^[^0-9—<]/.test(String(valor)) ? " texto" : "";
  return `<div class="kpi ${clase}${texto}"><span>${esc(etiqueta)}</span><b>${valor}</b>${extra ? `<small>${extra}</small>` : ""}</div>`;
}

export function estadoChip(estado, texto) {
  return `<span class="estado ${esc(estado)}">${esc(texto || estado)}</span>`;
}

// ---------------- Tablas ----------------

export function tabla(columnas, filas, { formato = {}, alClic = null, vacio = "Sin registros" } = {}) {
  if (!filas.length) return `<div class="vacio">${esc(vacio)}</div>`;
  const cab = columnas.map(c => `<th>${esc(c.titulo || c)}</th>`).join("");
  const cuerpo = filas.map((f, i) => `<tr data-i="${i}" class="${alClic ? "clic" : ""}">${columnas.map((c, j) => {
    const clave = c.clave ?? j;
    const v = Array.isArray(f) ? f[clave] : f[clave];
    const fn = formato[clave] || c.f;
    let celda;
    if (fn) celda = fn(v, f);
    else if (typeof v === "string" && v.length > 26) celda = `<span title="${esc(v)}">${esc(v.slice(0, 12))}…${esc(v.slice(-6))}</span>`;
    else celda = esc(v ?? "—");
    return `<td class="${c.n ? "n" : ""}">${celda}</td>`;
  }).join("")}</tr>`).join("");
  return `<div class="tabla-env"><table><thead><tr>${cab}</tr></thead><tbody>${cuerpo}</tbody></table></div>`;
}

export function enlazarFilas(contenedor, filas, fn) {
  $$("tbody tr", contenedor).forEach(tr => tr.addEventListener("click", () => fn(filas[+tr.dataset.i])));
}

// ---------------- Gráficos ----------------

export function graficoBase() {
  if (!window.Chart) return;
  Chart.defaults.color = "#9aabbd";
  Chart.defaults.borderColor = "#1e2b3a";
  Chart.defaults.font.family = "Plex, system-ui, sans-serif";
  Chart.defaults.font.size = 11.5;
  Chart.defaults.plugins.legend.labels.boxWidth = 10;
  Chart.defaults.plugins.tooltip.backgroundColor = "#0f1a25";
  Chart.defaults.plugins.tooltip.borderColor = "#2a3b4f";
  Chart.defaults.plugins.tooltip.borderWidth = 1;
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.animation.duration = 350;
}

const graficos = new Set();
export function grafico(canvas, config) {
  const g = new Chart(canvas, config);
  graficos.add(g);
  return g;
}
export function destruirGraficos() {
  graficos.forEach(g => g.destroy());
  graficos.clear();
}

// ---------------- Mapas ----------------

export const CENTRO = [-15.8402, -70.0219];
const mapas = new Set();

export function crearMapa(el, { zoom = 15, oscuro = true } = {}) {
  const m = L.map(el, { preferCanvas: true, zoomControl: true, attributionControl: true }).setView(CENTRO, zoom);
  const oscuroCapa = L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
    maxZoom: 20, subdomains: "abcd",
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
  });
  const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  });
  (oscuro ? oscuroCapa : osm).addTo(m);
  L.control.layers({ "Oscuro (CARTO)": oscuroCapa, "OpenStreetMap": osm }, null, { position: "topright" }).addTo(m);
  mapas.add(m);
  return m;
}
export function destruirMapas() {
  mapas.forEach(m => m.remove());
  mapas.clear();
}

export function leyenda(items) {
  return `<div class="leyenda">${items.map(([c, t, p]) => `<span><i class="${p ? "punto" : ""}" style="background:${c}"></i>${esc(t)}</span>`).join("")}</div>`;
}

export function descargar(url) {
  const a = document.createElement("a");
  a.href = url;
  a.download = "";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

export function debounce(fn, ms = 300) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}
