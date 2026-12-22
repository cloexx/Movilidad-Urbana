// ==========================================================
// Panel administrativo · enrutador y sesión
// ==========================================================
import { $, $$, api, aviso, destruirGraficos, destruirMapas, graficoBase } from "./util.js";

const VISTAS = {
  dashboard: ["Dashboard", "Indicadores calculados en tiempo real desde la base de datos"],
  dispositivos: ["Dispositivos", "Celulares registrados con identificador seudónimo"],
  recorridos: ["Recorridos", "Historial de recorridos recibidos"],
  video: ["Preparar video", "Genera un video del tráfico por fecha y hora desde el dataset seleccionado"],
  mapa_historico: ["Mapas históricos", "Cobertura vial, nodos y perfiles agregados"],
  mapa: ["Mapa de movilidad", "Cobertura vial, estado del tránsito y comportamiento temporal"],
  grafos: ["Grafos", "Red vial de OpenStreetMap: nodos, aristas, conectividad y rutas"],
  generador: ["Generador visual de grafos", "Construcción progresiva de la malla vial"],
  anomalias: ["Anomalías", "Posibles anomalías viales: requieren verificación"],
  estadisticas: ["Estadísticas", "Distribuciones y calidad de los datos"],
  datasets: ["Datasets", "Consulta, filtrado y exportación de datos"],
  simulador: ["Simulador", "Escenarios sintéticos de recolección (no son datos reales)"],
  estado: ["Estado del servidor", "Servicio, base de datos, respaldos y registros"],
  configuracion: ["Configuración", "Conexión de las apps, parámetros e integraciones"],
};

let actual = null;
let limpiezas = [];

const ctx = {
  intervalo(fn, ms) { const id = setInterval(fn, ms); limpiezas.push(() => clearInterval(id)); return id; },
  alSalir(fn) { limpiezas.push(fn); },
  fuente(sim) {
    const b = $("#fuente-datos");
    b.className = "insignia " + (sim ? "sim" : "real");
    b.textContent = sim === "archivo" ? "Dataset de archivo" : sim ? "Simulación" : "Base real";
  },
};

async function mostrar() {
  const nombre = (location.hash.replace(/^#\//, "").split("?")[0]) || "dashboard";
  const vista = VISTAS[nombre] ? nombre : "dashboard";
  limpiezas.forEach(f => { try { f(); } catch { /* nada */ } });
  limpiezas = [];
  destruirGraficos();
  destruirMapas();
  ctx.fuente(false);
  $$("#menu a").forEach(a => a.classList.toggle("activa", a.dataset.v === vista));
  $("#titulo").textContent = VISTAS[vista][0];
  $("#subtitulo").textContent = VISTAS[vista][1];
  document.title = `${VISTAS[vista][0]} · Puno en movimiento`;
  $("#lateral").classList.remove("abierta");
  const main = $("#vista");
  main.innerHTML = '<div class="cargando">Cargando…</div>';
  actual = vista;
  try {
    const mod = await import(`./vistas/${vista}.js`);
    if (actual !== vista) return;
    main.innerHTML = "";
    main.style.animation = "none"; void main.offsetWidth; main.style.animation = "";
    await mod.render(main, ctx);
  } catch (e) {
    if (e.status === 401) return;
    console.error(e);
    main.innerHTML = `<div class="vacio">No se pudo cargar la sección: ${e.message}</div>`;
  }
}

async function salud() {
  const s = $("#salud");
  try {
    const r = await fetch("/api/v1/salud", { cache: "no-store" });
    const ok = r.ok;
    s.className = "salud " + (ok ? "ok" : "mal");
    s.querySelector("b").textContent = ok ? "En línea" : "Sin respuesta";
  } catch {
    s.className = "salud mal";
    s.querySelector("b").textContent = "Sin conexión";
  }
}

function pedirAcceso() {
  $("#app").hidden = true;
  $("#acceso").hidden = false;
  $("#form-acceso [name=usuario]").focus();
}

async function iniciar() {
  graficoBase();
  try {
    const s = await api("/api/admin/sesion");
    $("#usuario").textContent = s.usuario;
    $("#version").textContent = "v" + s.version;
    $("#acceso").hidden = true;
    $("#app").hidden = false;
    mostrar();
    salud();
    setInterval(salud, 30000);
  } catch (e) {
    if (e.status === 403) {
      document.body.innerHTML = `<div class="acceso"><div class="acceso-caja"><strong>Panel restringido</strong><p class="nota">${e.message}</p></div></div>`;
      return;
    }
    pedirAcceso();
  }
}

$("#form-acceso").addEventListener("submit", async ev => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  $("#acceso-error").textContent = "";
  try {
    await api("/api/admin/login", { method: "POST", json: { usuario: f.get("usuario"), clave: f.get("clave") } });
    ev.target.reset();
    iniciar();
  } catch (e) {
    $("#acceso-error").textContent = e.message;
  }
});

$("#salir").addEventListener("click", async () => {
  await api("/api/admin/logout", { method: "POST" }).catch(() => {});
  pedirAcceso();
});
$("#btn-menu").addEventListener("click", () => $("#lateral").classList.toggle("abierta"));
window.addEventListener("hashchange", mostrar);
window.addEventListener("sin-sesion", () => { pedirAcceso(); aviso("La sesión expiró. Vuelve a ingresar.", true); });

iniciar();
