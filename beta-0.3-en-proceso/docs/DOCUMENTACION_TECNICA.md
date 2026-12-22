# Documentación técnica
## Puno en movimiento 2.0 – Plataforma de recolección y análisis de movilidad urbana

## 1. Arquitectura

```
┌──────────────────────── Celular (Android 8+) ────────────────────────┐
│ Jetpack Compose (12 pantallas)                                        │
│ RecorridoService (servicio en primer plano, Fused Location, 2 s)      │
│ Almacen: JSONL + meta.json por recorrido (archivos privados)          │
│ Sincronizador + WorkManager (cada 7 días, reintento con red, 12 h)    │
│ Retención: borra puntos confirmados tras 3 días                        │
└───────────────┬───────────────────────────────────────────────────────┘
                │ HTTPS (X-API-Key + X-Dispositivo + Bearer token)
        Cloudflare Tunnel (o Caddy en VPS)
                │ http://127.0.0.1:8001 (nunca expuesto directamente)
┌───────────────▼──────────────── Laptop / VPS ─────────────────────────┐
│ supervisor.py → reinicia servidor y túnel, chequeo de salud           │
│ servidor.py   → uvicorn + tareas (procesar c/15 min, respaldo c/24 h) │
│ FastAPI (api.py)                                                      │
│   /api/v1           app móvil      (rutas_movil.py)                   │
│   /api/v1/integracion socios       (rutas_integracion.py)             │
│   /api/admin        panel (sesión) (rutas_admin.py)                   │
│   /api/*            v1 compatibilidad                                 │
│ Procesamiento: procesar.py (limpieza, STRtree, tramos) → perfiles.py  │
│   → anomalias.py → exportar.py   (pipeline.py, con candado)           │
│ Grafos: grafo.py (OSMnx), nodos.py (nodos, BFS, Dijkstra, crecimiento)│
│ Datos: datasets.py, respaldos.py, estadisticas.py                     │
│ Simulador: simulacion.py (base separada simulacion.db)                │
│ SQLite (WAL): datos/puno.db  ·  datos/simulacion.db                   │
│ Paneles: /panel (nuevo, 12 secciones) · /visualizador (original)      │
└───────────────────────────────────────────────────────────────────────┘
          C++17 (cpp/grafo_aristas.cpp): Welford, BFS, Dijkstra sobre los CSV exportados
```

Principio heredado del artículo: **los puntos crudos nunca se modifican**; todo lo calculado (observaciones, perfiles, referencias, anomalías) se puede borrar y regenerar (`/api/admin/procesar?todo=true`).

## 2. Tecnologías

| Capa | Tecnología | Motivo |
|---|---|---|
| App | Kotlin, Jetpack Compose (Material 3), Navigation Compose, WorkManager, Fused Location, osmdroid | Base existente; WorkManager garantiza reintentos y periodicidad aunque se reinicie el teléfono |
| Servidor | Python 3.11+, FastAPI, Pydantic 2, Uvicorn | Base existente, validación declarativa |
| Datos | SQLite (WAL), pandas, NumPy | Gratuito, un archivo, copias en línea |
| GIS | Shapely 2 (STRtree), pyproj (UTM 19S, EPSG:32719), OSMnx | Igual que el artículo |
| Panel | HTML/CSS/JS sin framework, Leaflet 1.9.4 y Chart.js 4.4.7 **locales** (sin CDN), fuentes IBM Plex (OFL) | Funciona sin Internet en la laptop; CSP estricta |
| Acceso remoto | Cloudflare Tunnel (rápido o con dominio) / Caddy en VPS | HTTPS sin abrir puertos |
| Algoritmos | C++17 | Componente académico del curso |

## 3. Base de datos (esquema v2)

Tablas originales (sin cambios de significado): `recorridos`, `puntos`, `aristas`, `observaciones`, `perfiles`, `referencias`, `anomalias`.

Columnas añadidas a `recorridos` (migración automática con `ALTER TABLE`): `checksum` (SHA-256), `origen` (`app`, `app_v1`, `externo`), `fuente_id`, `version_app`, `distancia_m`, `duracion_s`, `excluido`, `modo`.

Tablas nuevas:

| Tabla | Contenido |
|---|---|
| `nodos` | `node_id`, `lat`, `lon`, `grado`, `interseccion` (grado ≥ 3). Se obtiene de OSMnx o se deriva de los extremos de las aristas |
| `dispositivos` | Seudónimo, hash del token, tipo de vehículo, versión, consentimiento (versión y fecha), último heartbeat, último envío, batería, habilitado |
| `participantes` | Alias/código/contacto **separados** del dataset (nunca se exportan) |
| `heartbeats` | Historial de latidos (actividad real del dispositivo) |
| `envios` | Bitácora de cada intento de envío (`nuevo`, `duplicado`, `rechazado`, `conflicto`), IP truncada |
| `fuentes` | Credenciales de integraciones externas (hash) |
| `sesiones` | Sesiones del panel (hash del token, expiración) |
| `revision_anomalias` | Revisión manual (sobrevive al recálculo) |
| `bitacora`, `meta` | Eventos del sistema, versión del esquema |

`simulacion.db`: `escenarios` (parámetros JSON, resumen), `sim_obs` (observaciones sintéticas por día, arista, hora), `sim_diario` (línea de tiempo).

## 4. Sincronización verificable

**Suma de verificación** (idéntica en Kotlin y Python, probada con el mismo vector en ambos lenguajes):

```
SHA-256( "\n".join( f"{timestamp}:{round(lat·1e7)}:{round(lon·1e7)}" ) )   # orden de captura
```

**Estados en el teléfono**: `GRABANDO → PENDIENTE → ENVIANDO → CONFIRMADO → ELIMINADO_LOCAL`, con `SIN_CONFIRMAR` (respuesta perdida o error temporal) y `ERROR` (rechazo definitivo: 409/422). Solo `CONFIRMADO` con `confirmadoEn + 3 días ≤ ahora` se borra (`Retencion.debeEliminar`, probado con JUnit). Un recorrido en `SIN_CONFIRMAR` se verifica con `GET /verificacion` antes de reenviarse.

**Servidor** (`sincronizacion.recibir`): valida `n_puntos`, rechaza simulados en la base real, compara la suma recibida, inserta recorrido + puntos en **una transacción**, cuenta los puntos guardados y responde `confirmado` solo si coincide todo. Mismo `id` con otros datos → `409 conflicto` (no se sobrescribe).

**Planificación (WorkManager)**: `sync_periodico` cada `syncDias` (7) con red; `sync_ahora` al finalizar un recorrido o con el botón; `mantenimiento` cada 12 h (cierra recorridos interrumpidos, aplica retención, lanza el envío semanal si quedó atrasado, heartbeat). Backoff exponencial y `Result.retry()` sin conexión.

## 5. Procesamiento científico (sin cambios de criterio respecto al artículo)

1. Limpieza: orden temporal, sin duplicados de tiempo, precisión ≤ 25 m, saltos ≤ 90 km/h.
2. Proyección UTM 19S; arista más cercana con STRtree a ≤ 20 m; suavizado de etiquetas aisladas.
3. Tramos de ≥ 2 puntos; velocidad = mediana de la velocidad GPS (o distancia/tiempo × 3,6); se descartan estacionamientos (< 2 km/h durante > 120 s).
4. Perfiles por arista × día × hora; velocidad habitual = p85 con ≥ 10 observaciones o referencia por tipo de vía.
5. Estado: normal ≥ 75 %, lenta 50–75 %, muy lenta < 50 %, insuficiente < 3 observaciones.
6. Posible anomalía: ≥ 5 observaciones previas en la hora ±1, caída ≥ 50 % y z ≤ −2.

**Rutas** (`nodos.dijkstra`): costo de una arista = `longitud_m / (vel_kmh / 3,6)` segundos, velocidad mínima 1 km/h. Prioridad de la velocidad: perfil de la franja (≥ 3 obs.) → media observada → referencia por tipo. Verificado contra NetworkX y contra el programa C++ (mismos pesos ⇒ mismo tiempo y misma cantidad de aristas).

## 6. Endpoints

Documentación interactiva (con sesión): `http://127.0.0.1:8001/api/docs`.

### App móvil (`/api/v1`)

| Método | Ruta | Autenticación | Descripción |
|---|---|---|---|
| GET | `/api/v1/salud` | — | Prueba de conexión |
| POST | `/api/v1/dispositivos/registro` | X-API-Key | Alta del seudónimo; devuelve token y política |
| POST | `/api/v1/heartbeat` | dispositivo | Actividad, pendientes, batería |
| POST | `/api/v1/recorridos` | dispositivo | Recorrido con `n_puntos` y `checksum`; confirma |
| POST | `/api/v1/recorridos/lote` | dispositivo | Hasta 50 recorridos |
| GET | `/api/v1/recorridos/{id}/verificacion` | dispositivo | ¿Lo tiene el servidor completo? |
| GET | `/api/v1/politica` | dispositivo | sync_dias, retencion_dias, intervalo |

«dispositivo» = cabeceras `X-API-Key`, `X-Dispositivo`, `Authorization: Bearer <token>`.

### Integraciones (`/api/v1/integracion`) – ver `API_INTEGRACION.md`

`GET /esquema` · `POST /recorridos` · `GET /velocidades`

### Panel (`/api/admin`, cookie de sesión `pm_sesion`, HttpOnly, SameSite=Strict)

| Grupo | Rutas |
|---|---|
| Sesión | `POST login`, `POST logout`, `GET sesion` |
| Dashboard | `GET dashboard`, `GET estadisticas` |
| Dispositivos | `GET dispositivos`, `PATCH dispositivos/{id}`, `GET dispositivos/{id}/heartbeats`, `GET envios` |
| Recorridos | `GET recorridos`, `GET recorridos/{id}`, `POST recorridos/{id}/excluir` |
| Mapas y grafo | `GET calles[?dia&hora]`, `GET calles/{edge}`, `GET nodos[?bbox&intersecciones]`, `GET nodos/{id}`, `GET grafo/estadisticas`, `GET grafo/aristas`, `GET grafo/ruta?origen&destino[&dia&hora]`, `GET grafo/crecimiento?modo=bfs|observaciones`, `POST grafo/derivar-nodos` |
| Anomalías | `GET anomalias`, `POST anomalias/{obs}/revision` |
| Proceso | `POST procesar[?todo=true]` |
| Datasets | `GET datasets`, `GET datasets/{tipo}?filtros&pagina&orden`, `GET exportar/{tipo}.{csv|xlsx|json|geojson}?filtros&anonimo`, `POST paquete?desde&hasta`, `GET exportes`, `GET exportes/descargar?ruta` |
| Simulador | `GET simulador/plantillas`, `GET|POST simulador/escenarios`, `DELETE simulador/escenarios/{id}`, `POST …/{id}/ejecutar`, `GET …/{id}/linea`, `GET …/{id}/dia/{d}`, `GET …/{id}/crecimiento`, `GET …/{id}/exportar?formato=json|csv` |
| Sistema | `GET|POST respaldos`, `POST respaldos/{archivo}/verificar`, `GET respaldos/{archivo}`, `GET estado`, `GET integridad`, `GET configuracion`, `GET|POST fuentes`, `POST fuentes/{id}/activa` |

### Compatibilidad v1

`POST /api/recorridos` (X-API-Key) sigue funcionando para la app anterior. `GET /api/resumen`, `/api/calles`, `/api/anomalias`, `/api/recorridos`, `/api/exportar/{nombre}` ahora exigen sesión (antes eran públicos y exponían trazados individuales).

## 7. Módulos del servidor

| Archivo | Función |
|---|---|
| `config.py` | Parámetros; lee `.env` sin dependencias |
| `db.py` | Esquema, migración, suma de verificación, guardado transaccional |
| `seguridad.py` | PBKDF2 (240 000 iteraciones), sesiones, límite de intentos, dependencias de autenticación, detección de acceso local vs túnel |
| `sincronizacion.py` | Recepción idempotente y confirmación |
| `procesar.py`, `perfiles.py`, `anomalias.py`, `exportar.py`, `pipeline.py` | Procesamiento del artículo (con candado de concurrencia) |
| `grafo.py` | Descarga OSM (OSMnx, importación diferida) y guardado de aristas + nodos |
| `nodos.py` | Nodos, BFS, Dijkstra, estadísticas, secuencias de crecimiento |
| `datasets.py` | Consultas filtradas, exportación en 4 formatos, anonimización, paquetes por periodo |
| `respaldos.py` | Copias en línea con verificación, retención, restauración |
| `estadisticas.py` | Dashboard (solo consultas reales), estadísticas, estado |
| `simulacion.py` | Simulador de escenarios (base separada) |
| `servidor.py`, `supervisor.py`, `admin_cli.py` | Operación |
| `migrar_postgis.py` | CSV + `cargar.sql` para PostgreSQL/PostGIS |
| `simulador.py` | Generador GPS original (para pruebas del pipeline), conservado |

## 8. Simulador

Usa **solo la topología** del grafo OSM. Por cada día: recorridos ~ Poisson(base × adopción(t) × factor fin de semana × demanda de eventos), limitado por vehículos × 4. Cada recorrido es una caminata aleatoria sin retroceso inmediato. Velocidad = libre(tipo) × congestión(hora, tipo, intensidad) × intensidad del evento (si la arista está en la zona/calles del evento y en su horario) × ruido log-normal. Los eventos con `cierre` excluyen sus aristas. La línea de tiempo acumula cobertura y perfiles válidos (≥ 3 obs.); el estado de cada día usa una ventana de 30 días. Las plantillas de eventos de Puno (Candelaria, Aniversario, actividades y paradas universitarias, eventos culturales, desfiles, temporada turística, cierres, desvíos) son **configurables** y sus fechas/zonas son sugerencias, no registros históricos. Exportaciones con encabezado «SIMULACIÓN».

## 9. Privacidad y seguridad (Ley N.º 29733 y su reglamento)

- Consentimiento informado versionado (v2), registrado con fecha en el teléfono y en el servidor; retirable desde la app.
- Recolección solo con recorrido activo y notificación visible.
- Identificador seudónimo aleatorio (`PM-XXXX-XXXX`); el modelo del teléfono ya **no** se envía.
- Datos personales opcionales (alias, código) en tabla separada, nunca exportados.
- HTTPS obligatorio en la app de publicación; respaldo en la nube de Google desactivado para los datos de la app.
- Token individual por dispositivo (hash SHA-256 en el servidor), clave del proyecto, habilitar/deshabilitar dispositivos.
- Panel con usuario y clave (PBKDF2), cookie HttpOnly/SameSite, bloqueo tras 5 intentos, acceso solo local por defecto, cabeceras de seguridad y CSP.
- IP de los envíos truncada; trazados individuales solo para administradores.
- Exportes anonimizados: sin identificadores, coordenadas a 4 decimales, hora a 15 min, extremos de 200 m recortados.
- Pendiente para el equipo: inscribir el banco de datos ante la Autoridad Nacional de Protección de Datos Personales si corresponde, y aprobar el protocolo ante el comité de ética de la universidad.

## 10. Pruebas

- `servidor/tests` (pytest, 13 pruebas): flujo original, sincronización confirmada/idempotente/conflictos/alteración, autenticación y acceso local, pipeline y Dashboard contra consultas SQL directas, Dijkstra vs NetworkX, exportes en 4 formatos y anonimización, respaldos, simulador separado de la base real, integraciones, migración de una base v1 (340 nodos del artículo) y C++ vs Python.
- `app-android/app/src/test` (JUnit): suma de verificación igual a la del servidor, retención de 3 días, pendientes nunca borrados, envío semanal, enlace de configuración.
- Resultados detallados y limitaciones: `INFORME_PRUEBAS.md`.
