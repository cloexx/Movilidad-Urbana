// ==========================================================
// CONFIGURACIÓN GENERAL
// ==========================================================

const DIAS = [
    "Lunes", "Martes", "Miércoles", "Jueves",
    "Viernes", "Sábado", "Domingo"
];

const COLORES = {
    normal: "#2e9e5b",
    lenta: "#f29f05",
    muy_lenta: "#d62839",
    insuficiente: "#b9c6ce",
    sin_datos: "#8aa0ad"
};

const NOMBRES = {
    normal: "Normal",
    lenta: "Lenta",
    muy_lenta: "Muy lenta",
    insuficiente: "Pocos datos",
    sin_datos: "Sin datos"
};

let vista = 1;
let capaCalles = null;
let capaRecorrido = null;
let capaResaltada = null;

let centrado = false;
let solicitudCalles = 0;
let solicitudDetalle = 0;
let solicitudRecorrido = 0;

let calleSeleccionada = null;
let anomaliaSeleccionada = null;
let listaAnomalias = [];

const $ = (id) => document.getElementById(id);


// ==========================================================
// FUNCIONES AUXILIARES
// ==========================================================

function esc(texto) {

    return String(texto ?? "").replace(/[&<>"']/g, c => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[c]);
}

function hora2(hora) {

    return String(hora).padStart(2, "0") + ":00";
}

function fecha(ms) {

    return new Date(ms).toLocaleString("es-PE", {
        dateStyle: "short",
        timeStyle: "short",
        timeZone: "America/Lima"
    });
}

function numero(valor, decimales = 2) {

    if (valor == null || !Number.isFinite(Number(valor))) {
        return "-";
    }

    return Number(valor).toLocaleString("es-PE", {
        maximumFractionDigits: decimales
    });
}

function mostrarError(error) {

    $("estado-proc").textContent = "Error: " + error.message;

    console.error(error);
}


// ==========================================================
// INICIALIZAR MAPA
// ==========================================================

const mapa = L.map("mapa").setView(
    [-15.8402, -70.0219],
    16
);

const mapaBaseOSM = L.tileLayer(
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    {
        maxZoom: 19,
        attribution:
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }
).addTo(mapa);
const mapaSinFondo = L.layerGroup();
mapa.attributionControl.addAttribution('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>');
let erroresMapaBase=0;
mapaBaseOSM.on("tileload",()=>{erroresMapaBase=0;});
mapaBaseOSM.on("tileerror",()=>{
    if(++erroresMapaBase>=3 && mapa.hasLayer(mapaBaseOSM)){
        mapa.removeLayer(mapaBaseOSM); mapaSinFondo.addTo(mapa);
    }
});
L.control.layers({"OpenStreetMap":mapaBaseOSM,"Solo red vial local":mapaSinFondo}).addTo(mapa);


for (let h = 0; h < 24; h++) {

    $("hora").add(new Option(hora2(h), h));
}

$("hora").value = 7;


// ==========================================================
// COMUNICACIÓN CON LA API
// ==========================================================

async function api(ruta, opciones) {

    const respuesta = await fetch(ruta, opciones);

    if (!respuesta.ok) {

        throw new Error(
            `${respuesta.status} ${await respuesta.text()}`
        );
    }

    return respuesta.json();
}


// ==========================================================
// ESTILOS DE LAS ARISTAS
// ==========================================================

function estilo(f) {

    const p = f.properties;

    if (vista === 1) {

        return p.n_obs > 0

            ? {
                color: "#0f7c8c",
                weight: 6,
                opacity: 0.9
            }

            : {
                color: COLORES.sin_datos,
                weight: 3,
                dashArray: "6 6",
                opacity: 0.8
            };
    }

    const datos =
        p.estado !== "sin_datos" &&
        p.estado !== "insuficiente";

    return {
        color: COLORES[p.estado] || COLORES.sin_datos,
        weight: datos ? 7 : 3,
        dashArray: datos ? null : "6 6",
        opacity: 0.9
    };
}


// ==========================================================
// LEYENDA
// ==========================================================

function leyenda() {

    let items;

    if (vista === 1) {

        items = [
            ["#0f7c8c", "Con observaciones"],
            [COLORES.sin_datos, "Sin observaciones"]
        ];

    } else {

        items = Object.keys(COLORES).map(
            estado => [
                COLORES[estado],
                NOMBRES[estado]
            ]
        );
    }

    if (anomaliaSeleccionada) {

        items.push([
            "#b91c1c",
            "Anomalía seleccionada"
        ]);
    }

    $("leyenda").innerHTML = items.map(
        ([color, texto]) => `
            <span>
                <i style="background:${color}"></i>
                ${texto}
            </span>
        `
    ).join("");
}


// ==========================================================
// ELIMINAR RESALTADO ANTERIOR
// ==========================================================

function limpiarResaltado() {

    if (capaResaltada) {

        capaResaltada.remove();

        capaResaltada = null;
    }
}


// ==========================================================
// LOCALIZAR Y RESALTAR UNA ARISTA
// ==========================================================

function resaltarCalle(edgeId, moverMapa = true) {

    limpiarResaltado();

    if (!capaCalles) {
        return false;
    }

    let encontrada = null;

    capaCalles.eachLayer(capa => {

        const propiedades = capa.feature?.properties;

        if (propiedades?.edge_id === edgeId) {

            encontrada = capa;
        }
    });

    if (!encontrada) {
        return false;
    }

    capaResaltada = L.geoJSON(
        encontrada.toGeoJSON(),
        {
            interactive: false,

            style: {
                color: "#b91c1c",
                weight: 10,
                opacity: 1,
                lineCap: "round"
            }
        }
    ).addTo(mapa);

    capaResaltada.bringToFront();

    if (moverMapa) {

        mapa.stop();

        mapa.fitBounds(
            encontrada.getBounds(),
            {
                padding: [80, 80],
                maxZoom: 19,
                animate: true,
                duration: 0.8
            }
        );
    }

    return true;
}


// ==========================================================
// CARGAR LAS CALLES
// ==========================================================

async function cargarCalles() {

    const solicitud = ++solicitudCalles;

    const params = new URLSearchParams();

    if (vista >= 2) {

        params.set("hora", $("hora").value);
    }

    if (vista === 3) {

        params.set("dia", $("dia").value);
    }

    const geo = await api(
        "/api/calles?" + params.toString()
    );

    if (solicitud !== solicitudCalles) {
        return;
    }

    limpiarResaltado();

    if (capaCalles) {

        capaCalles.remove();
    }

    capaCalles = L.geoJSON(geo, {

        style: estilo,

        onEachFeature: (f, capa) => {

            const p = f.properties;

            let texto = `
                <b>${esc(p.nombre || "Sin nombre")}</b>
                <br>${numero(p.n_obs, 0)} observaciones
            `;

            if (vista >= 2) {

                texto += `
                    <br>${NOMBRES[p.estado] || "Sin datos"}
                `;

                if (p.vel_media != null) {

                    texto += `
                        <br>Velocidad: ${numero(p.vel_media)} km/h
                        <br>Referencia: ${numero(p.vel_ref)} km/h
                        <br>Observaciones: ${numero(p.n_franja, 0)}
                    `;
                }
            }

            capa.bindTooltip(texto, {
                sticky: true
            });

            capa.on("click", () => {

                mostrarCalle(p.edge_id).catch(mostrarError);
            });
        }

    }).addTo(mapa);

    if (!centrado && geo.features.length) {

        mapa.fitBounds(
            capaCalles.getBounds(),
            {
                padding: [20, 20]
            }
        );

        centrado = true;
    }

    if (anomaliaSeleccionada) {

        resaltarCalle(
            anomaliaSeleccionada.edge_id,
            false
        );
    }

    leyenda();
}


// ==========================================================
// GENERAR DETALLE DE UNA ANOMALÍA
// ==========================================================

function detalleAnomalia(a) {

    if (!a) {
        return "";
    }

    return `
        <div style="
            background:#fff1f2;
            border:1px solid #fecdd3;
            border-left:4px solid #b91c1c;
            padding:12px;
            border-radius:6px;
            margin:12px 0;
        ">

            <h3 style="color:#b91c1c; margin:0 0 10px;">
                Posible anomalía detectada
            </h3>

            <p>
                <b>Fecha y hora:</b><br>
                ${esc(fecha(a.t))}
            </p>

            <p>
                <b>Velocidad registrada:</b><br>
                <span style="
                    color:#b91c1c;
                    font-size:22px;
                    font-weight:bold;
                ">
                    ${numero(a.vel_obs)} km/h
                </span>
            </p>

            <p>
                <b>Velocidad histórica:</b><br>
                ${numero(a.vel_hist)} km/h
            </p>

            <p>
                <b>Variación:</b><br>
                <strong style="color:#b91c1c;">
                    ${numero(a.variacion_pct)} %
                </strong>
            </p>

            <p>
                <b>Puntuación Z:</b><br>
                ${a.z != null ? numero(a.z) : "No disponible"}
            </p>

            <p>
                <b>Origen:</b><br>
                ${a.simulado ? "Datos simulados" : "Datos no simulados"}
            </p>

            <p class="nota">
                Posible comportamiento anormal.
                No confirma por sí solo un accidente
                ni una congestión real.
            </p>

        </div>
    `;
}


// ==========================================================
// MOSTRAR DETALLE DE UNA CALLE
// ==========================================================

async function mostrarCalle(
    edgeId,
    anomalia = null,
    moverMapa = false
) {

    calleSeleccionada = edgeId;
    anomaliaSeleccionada = anomalia;

    const solicitud = ++solicitudDetalle;

    if (anomalia) {

        if (moverMapa) {

            ++solicitudRecorrido;

            if (capaRecorrido) {

                capaRecorrido.remove();
                capaRecorrido = null;
            }
        }

        resaltarCalle(edgeId, moverMapa);

    } else {

        limpiarResaltado();
    }

    leyenda();

    const c = await api(
        "/api/calles/" + encodeURIComponent(edgeId)
    );

    if (solicitud !== solicitudDetalle) {
        return;
    }

    const dia = Number($("dia").value);

    const filas = c.perfil.filter(
        p => vista !== 3 || p.dia_semana === dia
    );

    const max = Math.max(
        1,
        ...filas.map(p => p.vel_media || 0)
    );

    const ref = c.referencia;

    let texto = `
        <h2>${esc(c.nombre || "Calle sin nombre")}</h2>

        <p class="nota">
            Tipo: ${esc(c.tipo)}<br>
            Longitud: ${numero(c.longitud_m)} m<br>
            ID: ${esc(c.edge_id)}<br>

            Velocidad habitual:
            <b>
                ${ref ? numero(ref.vel_ref) + " km/h" : "-"}
            </b>
        </p>
    `;

    if (ref) {

        texto += ref.metodo === "por_tipo"

            ? `<p class="nota">
                Velocidad estimada según el tipo de vía.
               </p>`

            : `<p class="nota">
                Percentil 85 de ${numero(ref.n, 0)} observaciones.
               </p>`;
    }

    // Incorporar los datos de la anomalía seleccionada
    texto += detalleAnomalia(anomalia);

    if (filas.length) {

        texto += `
            <h2>Perfil de velocidades</h2>

            <table>
                <tr>
                    <th>Franja</th>
                    <th>n</th>
                    <th>km/h</th>
                    <th>Perfil</th>
                </tr>
        `;

        texto += filas.map(p => `

            <tr>

                <td>
                    ${DIAS[p.dia_semana].slice(0, 3)}
                    ${hora2(p.hora)}
                </td>

                <td>${numero(p.n, 0)}</td>

                <td>${numero(p.vel_media)}</td>

                <td style="width:40%">

                    <div class="barra"
                         style="width:${100 * p.vel_media / max}%">
                    </div>

                </td>

            </tr>

        `).join("");

        texto += "</table>";

    } else {

        texto += `
            <p class="nota">
                Sin observaciones
                ${vista === 3 ? "este día" : ""}.
            </p>
        `;
    }

    if (c.anomalias.length) {

        texto += `
            <p>
                <b>
                    ${c.anomalias.length} posible(s) anomalía(s)
                </b>
                en esta calle.
            </p>
        `;
    }

    $("detalle").innerHTML = texto;

    if (moverMapa) {

        document.querySelector("aside").scrollTop = 0;
    }
}


// ==========================================================
// CARGAR ESTADÍSTICAS GENERALES
// ==========================================================

async function cargarPaneles() {

    const r = await api("/api/resumen");

    $("k-calles").textContent =
        `${r.calles_observadas} / ${r.calles_total}`;

    $("k-rec").textContent =
        r.recorridos +
        (r.pendientes
            ? ` (${r.pendientes} sin procesar)`
            : "");

    $("k-vel").textContent =
        r.velocidad_promedio != null
            ? numero(r.velocidad_promedio) + " km/h"
            : "-";

    $("k-anom").textContent = r.anomalias;

    $("aviso-sim").hidden =
        !r.recorridos_simulados;


    // Cargar anomalías

    listaAnomalias = await api("/api/anomalias");

    $("anomalias").innerHTML = listaAnomalias.length

        ? listaAnomalias.slice(0, 20).map((a, i) => `

            <li>

                <b>${esc(a.nombre || a.edge_id)}</b>

                <br>${esc(fecha(a.t))}

                <br>
                ${numero(a.vel_obs)} km/h frente a
                ${numero(a.vel_hist)} km/h habituales.

                <br>

                <strong style="color:#b91c1c;">
                    ${numero(a.variacion_pct)} %
                </strong>

                ${a.simulado ? "<i>Simulada</i>" : ""}

                <button data-anomalia="${i}">
                    Ver
                </button>

            </li>

        `).join("")

        : `<li class="nota">
            Ninguna por ahora.
           </li>`;


    // Cargar recorridos

    const recs = await api("/api/recorridos");

    $("recorridos").innerHTML = recs.length

        ? recs.slice(0, 30).map(x => `

            <li>

                ${esc(fecha(x.inicio))}

                <br>${numero(x.n_puntos, 0)} puntos GPS

                ${x.simulado ? "<i>Simulado</i>" : ""}

                <button data-rec="${esc(x.id)}">
                    Ver
                </button>

            </li>

        `).join("")

        : `<li class="nota">
            Aún no hay recorridos.
           </li>`;
}


// ==========================================================
// VISUALIZAR UN RECORRIDO
// ==========================================================

async function verRecorrido(id) {

    const solicitud = ++solicitudRecorrido;

    const linea = await api(
        `/api/recorridos/${encodeURIComponent(id)}/geojson`
    );

    if (solicitud !== solicitudRecorrido) {
        return;
    }

    limpiarResaltado();

    calleSeleccionada = null;
    anomaliaSeleccionada = null;

    ++solicitudDetalle;

    $("detalle").innerHTML = `
        <h2>Recorrido GPS</h2>
        <p class="nota">
            Recorrido seleccionado: ${esc(id)}
        </p>
    `;

    leyenda();

    if (capaRecorrido) {

        capaRecorrido.remove();
    }

    capaRecorrido = L.geoJSON(linea, {

        style: {
            color: "#5b3e96",
            weight: 4
        }

    }).addTo(mapa);

    mapa.fitBounds(
        capaRecorrido.getBounds(),
        {
            padding: [30, 30],
            maxZoom: 19
        }
    );
}


// ==========================================================
// ACTUALIZAR VISTA Y DETALLE
// ==========================================================

async function actualizarVista() {

    await cargarCalles();

    if (calleSeleccionada) {

        await mostrarCalle(
            calleSeleccionada,
            anomaliaSeleccionada,
            false
        );
    }
}


// ==========================================================
// EVENTOS DE LAS PESTAÑAS
// ==========================================================

document.querySelectorAll(".pestanas button")
    .forEach(b => {

        b.addEventListener("click", () => {

            document.querySelectorAll(".pestanas button")
                .forEach(x => {

                    x.classList.toggle(
                        "activa",
                        x === b
                    );
                });

            vista = Number(b.dataset.vista);

            $("c-hora").hidden = vista === 1;

            $("c-dia").hidden = vista !== 3;

            actualizarVista().catch(mostrarError);
        });
    });


$("hora").addEventListener("change", () => {

    actualizarVista().catch(mostrarError);
});


$("dia").addEventListener("change", () => {

    actualizarVista().catch(mostrarError);
});


// ==========================================================
// EVENTOS DE ANOMALÍAS Y RECORRIDOS
// ==========================================================

document.querySelector("aside")
    .addEventListener("click", e => {

        const b = e.target.closest("button");

        if (!b) {
            return;
        }

        // Seleccionar una anomalía específica

        if (b.dataset.anomalia !== undefined) {

            const indice = Number(b.dataset.anomalia);

            const anomalia = listaAnomalias[indice];

            if (anomalia) {

                mostrarCalle(
                    anomalia.edge_id,
                    anomalia,
                    true
                ).catch(mostrarError);
            }
        }

        // Seleccionar un recorrido

        if (b.dataset.rec) {

            verRecorrido(
                b.dataset.rec
            ).catch(mostrarError);
        }
    });


// ==========================================================
// EJECUTAR PIPELINE
// ==========================================================

$("procesar").addEventListener("click", async () => {

    const clave = $("clave").value;

    if (!clave) {

        $("estado-proc").textContent =
            "Ingresa la clave API.";

        return;
    }

    $("procesar").disabled = true;

    $("estado-proc").textContent =
        "Procesando recorridos...";

    try {

        const r = await api("/api/procesar", {

            method: "POST",

            headers: {
                "X-API-Key": clave
            }
        });

        // Limpiar selección porque las anomalías se recalculan

        ++solicitudDetalle;

        calleSeleccionada = null;
        anomaliaSeleccionada = null;

        limpiarResaltado();

        $("detalle").innerHTML = `
            <h2>Calle</h2>
            <p class="nota">
                Haz clic en una calle del mapa.
            </p>
        `;

        $("estado-proc").textContent = `
            Listo: ${r.recorridos_procesados} recorridos,
            ${r.observaciones_nuevas} observaciones nuevas,
            ${r.anomalias} posibles anomalías.
        `;

        await Promise.all([
            actualizarVista(),
            cargarPaneles()
        ]);

    } catch (error) {

        mostrarError(error);

    } finally {

        $("procesar").disabled = false;
    }
});


// ==========================================================
// CARGA INICIAL
// ==========================================================

Promise.all([
    cargarCalles(),
    cargarPaneles()
]).catch(error => {

    mostrarError(error);

    alert(
        "No se pudo cargar el panel: " + error.message
    );
});
