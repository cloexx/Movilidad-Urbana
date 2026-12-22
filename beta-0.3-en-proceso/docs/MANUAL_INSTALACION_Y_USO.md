# Manual de instalación y uso
## Puno en movimiento – Plataforma de recolección y análisis de movilidad urbana

Este manual explica, paso a paso, cómo dejar la laptop de casa funcionando como **servidor central**, cómo instalar la aplicación en los celulares de los participantes y cómo consultar, exportar y respaldar los datos.

```
 Celulares (app Android)  ──HTTPS──►  Cloudflare Tunnel  ──►  Laptop de casa (servidor FastAPI + SQLite)
   registran GPS solo en               (sin abrir puertos         panel web, procesamiento, respaldos
   recorridos activos                   del router)
```

---

## Índice

1. [Instalación del servidor](#1-instalación-del-servidor)
2. [Configuración de Python](#2-configuración-de-python)
3. [Configuración de SQLite](#3-configuración-de-sqlite)
4. [Configuración de acceso remoto](#4-configuración-de-acceso-remoto-cloudflare-tunnel)
5. [Configuración de HTTPS](#5-configuración-de-https)
6. [Instalación del servicio (inicio automático)](#6-instalación-del-servicio-inicio-automático)
7. [Instalación del APK](#7-instalación-del-apk)
8. [Conexión desde otra red](#8-conexión-desde-otra-red)
9. [Primer envío](#9-primer-envío)
10. [Consulta de datos](#10-consulta-de-datos)
11. [Exportación de datasets](#11-exportación-de-datasets)
12. [Copias de seguridad](#12-copias-de-seguridad)
13. [Solución de problemas](#13-solución-de-problemas)

---

## 1. Instalación del servidor

**Requisitos de la laptop**

| Elemento | Mínimo recomendado |
|---|---|
| Sistema | Windows 10 u 11 (64 bits) |
| Memoria | 4 GB de RAM |
| Disco libre | 5 GB (un año de piloto ocupa del orden de cientos de MB) |
| Red | Internet estable por cable o Wi-Fi; **no** hace falta abrir puertos del router |
| Energía | Conectada a la corriente (ver `evitar_suspension.bat`) |

**Pasos**

1. Descomprime `PunoEnMovimiento.zip` en una ruta sin espacios raros, por ejemplo `C:\PunoEnMovimiento`.
2. Instala Python (sección 2).
3. Abre la carpeta `windows` y ejecuta, en orden:
   - `1_instalar.bat` → crea `servidor\.venv`, instala dependencias y ejecuta las pruebas automáticas (debe terminar con `passed`).
   - `2_configurar.bat` → genera la clave del proyecto, el secreto de sesiones y la clave del administrador del panel (se guarda como *hash*, nunca en texto plano).
   - `3_instalar_cloudflared.bat` → instala Cloudflare Tunnel.
   - `iniciar.bat` → arranca el servidor y el túnel, y abre el panel en `http://127.0.0.1:8001/panel/`.

No se necesita Android Studio ni Visual Studio Code abiertos: el servidor corre solo, en segundo plano.

**Estructura de la carpeta**

```
PunoEnMovimiento/
├─ servidor/            API FastAPI, procesamiento, base de datos (datos/)
│  ├─ puno/             código Python
│  ├─ datos/            puno.db (REAL), simulacion.db, respaldos/, exportes/, logs/
│  ├─ tests/            pruebas automáticas (pytest)
│  └─ herramientas/     cliente_prueba.py (simula un celular)
├─ panel/               panel administrativo web (nuevo)
├─ visualizador/        panel clásico original (tres mapas), conservado
├─ app-android/         proyecto Android Studio (Kotlin + Jetpack Compose)
├─ cpp/                 componente C++17 (Welford, BFS, Dijkstra)
├─ windows/             scripts de instalación, inicio, detención, respaldo
├─ despliegue/          VPS (Caddy + systemd), Cloudflare, PostGIS
├─ docs/                este manual y la documentación técnica
└─ respaldo_original/   copia del proyecto original sin modificar
```

## 2. Configuración de Python

1. Descarga Python **3.11, 3.12 o 3.13** desde <https://www.python.org/downloads/windows/>.
2. En el instalador marca **«Add python.exe to PATH»** y elige *Install Now*.
3. Comprueba en una ventana de comandos: `py --version` (o `python --version`).
4. `1_instalar.bat` crea un entorno virtual propio en `servidor\.venv`; no modifica el Python del sistema.

> El paquete `osmnx` (descarga del grafo vial) es **opcional**: el grafo de Puno de 3 km (2 727 nodos y 4 139 aristas) ya viene cargado en `servidor\datos\puno.db`. Solo instálalo si quieres ampliar o actualizar la red (`python -m puno.grafo --radio 5000`).

## 3. Configuración de SQLite

SQLite no requiere instalación: es un archivo.

| Archivo | Contenido |
|---|---|
| `servidor\datos\puno.db` | **Base REAL**: recorridos, puntos GPS, grafo OSM, observaciones, perfiles, anomalías, dispositivos |
| `servidor\datos\simulacion.db` | **Base del SIMULADOR** (se crea sola). Nunca se mezcla con la real |
| `servidor\datos\pruebas\puno_simulado_700m.db` | Base de demostración del artículo (308 recorridos simulados, rotulados) |
| `servidor\datos\historico\` | Bases y exportes originales de diciembre de 2026 (sin modificar) |

La base se actualiza sola al nuevo esquema (versión 2) sin perder datos: se añaden columnas y tablas, nunca se borran.
Modo WAL activado: el panel puede leer mientras llegan datos.

Para usar otra base (por ejemplo, la de demostración) sin tocar la real, en `servidor\.env`:

```
PUNO_DB=C:\PunoEnMovimiento\servidor\datos\pruebas\puno_simulado_700m.db
PUNO_PERMITIR_SIMULADOS=1
```

## 4. Configuración de acceso remoto (Cloudflare Tunnel)

`127.0.0.1` significa «esta misma computadora»: un celular en la calle **no** puede usarla. El túnel de Cloudflare crea una dirección pública HTTPS que llega a la laptop sin abrir puertos del router y sin exponer el servidor directamente.

### Opción A – Túnel rápido (gratis, sin cuenta, para empezar)

Es la opción por defecto (`PUNO_TUNEL=rapido` en `.env`).

1. Ejecuta `iniciar.bat`.
2. El supervisor lanza `cloudflared tunnel --url http://127.0.0.1:8001` y guarda la URL en `servidor\datos\url_publica.txt` (algo como `https://palabras-al-azar.trycloudflare.com`).
3. La URL aparece en el panel → **Configuración** y en **Estado del servidor**.

⚠️ La URL del túnel rápido **cambia cada vez que se reinicia**. Cuando cambie, vuelve a enviar el enlace de configuración a los participantes (sección 8). Útil para pruebas; para el estudio de campo usa la opción B.

### Opción B – Túnel con dominio fijo (recomendado para el estudio)

Requiere una cuenta gratuita de Cloudflare y un dominio (≈ 10 USD/año; Cloudflare no cobra el túnel).

1. Agrega tu dominio a Cloudflare.
2. En <https://one.dash.cloudflare.com> → *Networks* → *Tunnels* → **Create a tunnel** → tipo *Cloudflared* → nombre `puno`.
3. Copia el **token** que muestra la página.
4. En *Public Hostname*: `puno.tudominio.org` → servicio `HTTP` → `127.0.0.1:8001`.
5. En `servidor\.env`:
   ```
   PUNO_TUNEL=token
   PUNO_TUNEL_TOKEN=<el token copiado>
   PUNO_URL_PUBLICA=https://puno.tudominio.org
   ```
6. `reiniciar.bat`.

La dirección ya no cambia nunca. (Alternativa avanzada con `config.yml`: `despliegue\cloudflare\config.yml.ejemplo`.)

### Opción C – VPS económico (si la laptop no puede estar siempre encendida)

Un VPS Linux de 1 vCPU / 1 GB (≈ 4–6 USD/mes) con Caddy (HTTPS automático):

```
cd despliegue/vps
sudo bash instalar_vps.sh puno.tudominio.org
```

Instala el servidor como servicio `systemd` con reinicio automático. Copia antes tu `servidor/datos/puno.db` si quieres conservar los datos existentes.

## 5. Configuración de HTTPS

- Con Cloudflare (opciones A y B) el HTTPS lo pone Cloudflare: el certificado es válido y se renueva solo. El tramo Cloudflare → laptop viaja dentro del túnel cifrado.
- Con VPS (opción C), Caddy obtiene y renueva el certificado de Let's Encrypt.
- La app **rechaza** direcciones `http://` en la versión de publicación; solo la versión *debug* acepta `http://127.0.0.1` y `http://10.0.2.2` para pruebas locales.
- El servidor escucha solo en `127.0.0.1:8001` (`PUNO_HOST`). No cambies esto a `0.0.0.0` salvo en una red de pruebas controlada.

## 6. Instalación del servicio (inicio automático)

1. Ejecuta `windows\instalar_inicio_automatico.bat`. Crea dos tareas en el **Programador de tareas**:
   - `PunoEnMovimiento\Servidor`: inicia el supervisor al iniciar sesión (sin ventanas).
   - `PunoEnMovimiento\Vigilante`: cada 15 minutos comprueba que siga vivo y, si no, lo arranca.
2. Ejecuta `windows\evitar_suspension.bat` para que la laptop no se suspenda conectada a la corriente.
3. Configura Windows para iniciar sesión automáticamente o deja la sesión abierta y bloqueada.

**Qué hace el supervisor** (`python -m puno.supervisor`):

- reinicia el servidor si se cae o si deja de responder a `/api/v1/salud` durante 3 minutos;
- reinicia el túnel si se cae;
- registra todo en `servidor\datos\logs\` (`servidor.log` rota a los 5 MB, 10 archivos).

**Tareas automáticas del servidor**: procesa los recorridos nuevos cada 15 minutos (`PUNO_PROCESAR_CADA_MIN`) y crea una copia de seguridad cada 24 horas (`PUNO_RESPALDO_CADA_H`).

| Script | Acción |
|---|---|
| `iniciar.bat` | Inicia servidor + túnel y abre el panel |
| `detener.bat` | Detiene servidor y túnel de forma ordenada |
| `reiniciar.bat` | Detiene y vuelve a iniciar (aplica cambios de `.env`) |
| `estado.bat` | Muestra si está en ejecución y la URL pública |
| `respaldo.bat` | Copia de seguridad verificada inmediata |
| `probar_envio_remoto.bat` | Simula un celular contra la URL pública |
| `desinstalar_inicio_automatico.bat` | Quita las tareas programadas |

## 7. Instalación del APK

### Obtener el APK

El APK no viene precompilado en este paquete (ver `docs/INFORME_PRUEBAS.md`). Dos formas de generarlo:

**a) Con Android Studio en la laptop**
1. Abre la carpeta `app-android` en Android Studio y espera la sincronización de Gradle.
2. *Build → Build App Bundle(s) / APK(s) → Build APK(s)*; o ejecuta `windows\compilar_apk.bat`.
3. El archivo queda en `app-android\app\build\outputs\apk\debug\app-debug.apk`.

**b) En la nube con GitHub (sin instalar nada)**
1. Sube el proyecto a un repositorio de GitHub (puede ser privado).
2. Pestaña **Actions** → *APK Android* → *Run workflow*.
3. Al terminar, descarga el artefacto `puno-en-movimiento-apk`.

Opcional: para que el APK ya traiga la dirección del servidor, agrega en `app-android\gradle.properties`:
```
puno.servidor=https://puno.tudominio.org
```
(no es obligatorio: los participantes la reciben con el enlace de configuración).

### Instalar en el celular

1. Envía `app-debug.apk` al celular (WhatsApp, Drive o cable).
2. Ábrelo y permite **«Instalar apps de fuentes desconocidas»** para esa aplicación.
3. Si existía la versión anterior «RutaPuno» compilada **en la misma computadora** (misma firma *debug*), se actualiza conservando sus recorridos (se migran automáticamente). Si Android indica que el paquete «está en conflicto», la versión anterior se firmó con otra clave: envía antes sus recorridos pendientes con la app vieja y luego desinstálala.
4. Requisito: Android 8.0 o superior.

### Primer uso en el celular

1. **Bienvenida** → *Comenzar*.
2. **Identificación**: alias opcional, código de participante opcional, tipo de vehículo, y servidor (pega el enlace de configuración o escribe la dirección y la clave). *Probar conexión*.
3. **Consentimiento informado** (versión 2): leer, marcar las dos casillas y *Acepto participar*. El teléfono se registra en el servidor con su identificador seudónimo (p. ej. `PM-7KQ2-X9TD`).
4. **Inicio** → *Iniciar recorrido* → lista de verificación (ubicación precisa, notificaciones, GPS, batería sin restricción) → *Iniciar recorrido*.
5. Durante el recorrido se puede apagar la pantalla: la notificación «Recorrido activo» indica que se está registrando (punto cada 2 s).
6. *Finalizar recorrido* (en la app o desde la notificación) → **Resumen** del recorrido.

## 8. Conexión desde otra red

1. En el panel → **Configuración** → *Enlace de configuración automática* → **Copiar enlace**. Tiene la forma:
   `punomov://config?servidor=https%3A%2F%2F...&clave=...`
2. Envíalo al participante por un canal privado.
3. En el celular:
   - si el enlace es tocable, abre la app y queda configurada;
   - si la aplicación de mensajería no lo convierte en enlace, copia el texto y en la app usa **Identificación → «Pegar enlace de configuración»**.
4. Comprueba desde una red **distinta** a la de la laptop (datos móviles del celular): en la app, *Ajustes → Probar conexión*, o en otra computadora `windows\probar_envio_remoto.bat` con la URL pública. Debe terminar con `RESULTADO: CORRECTO`.

## 9. Primer envío

- Al finalizar un recorrido la app intenta enviarlo de inmediato si hay Internet; si no, queda **pendiente**.
- Cada 7 días se ejecuta un envío automático (WorkManager); si no hay conexión, Android reintenta cuando vuelve la red.
- Envío manual: pestaña **Envíos** → *Enviar ahora*.

Qué ocurre en cada envío:

1. La app calcula una suma de verificación **SHA-256** de los puntos.
2. El servidor guarda el recorrido en una sola transacción, recalcula la suma y responde `confirmado: true` solo si coinciden los puntos y la suma.
3. Un reenvío del mismo recorrido se reconoce como **duplicado** y no crea copias.
4. Si la respuesta se pierde (sin señal a mitad del envío), el recorrido queda «Enviado, sin confirmar» y antes de reenviarlo la app pregunta al servidor si ya lo tiene (`/verificacion`).
5. Los recorridos **confirmados** permanecen **3 días** en el celular y luego se borran de él (solo los puntos; el resumen queda en el historial). Pendientes, sin confirmar y con error **nunca** se borran.

En el panel, **Dashboard** y **Dispositivos** muestran el envío casi en tiempo real; **Recorridos** muestra el trazado.

## 10. Consulta de datos

Abre `http://127.0.0.1:8001/panel/` en la laptop (por seguridad, el panel solo responde desde la propia laptop: `PUNO_PANEL_SOLO_LOCAL=1`). Secciones:

| Sección | Uso |
|---|---|
| Dashboard | Dispositivos registrados/activos/en recorrido, recorridos, puntos, calles observadas, velocidad promedio, anomalías, espacio, estado. Todo calculado de la base real |
| Dispositivos | Seudónimos, último heartbeat, último envío, batería, pendientes; habilitar/deshabilitar |
| Recorridos | Tabla filtrable; trazado con puntos válidos y descartados; observaciones generadas; excluir del análisis |
| Mapa de movilidad | Los **tres mapas** originales (cobertura, estado del tránsito, comportamiento temporal) + **nodos e intersecciones** de OSM, con detalle por calle y por nodo |
| Grafos | Estadísticas de la red, distribución de grado, componentes (BFS) y ruta de menor tiempo vs menor distancia (Dijkstra) |
| Generador de grafos | Animación de la construcción de la malla vial (sin mapa): grafo OSM, dataset real o escenario simulado |
| Anomalías | Posibles anomalías y su revisión (confirmar/descartar con nota) |
| Estadísticas | Mapa de calor día × hora, histograma de velocidades, calles más lentas, cobertura por tipo de vía, calidad GPS |
| Datasets | Consulta y exportación (sección 11) |
| Simulador | Escenarios sintéticos de meses o un año con eventos de Puno, línea de tiempo interactiva. Siempre rotulado **SIMULACIÓN** |
| Estado del servidor | Respaldos, integridad, bitácora, registro en vivo |
| Configuración | URL pública, enlace para las apps, parámetros científicos, credenciales de integraciones |

El panel clásico original sigue disponible en `/visualizador/` (enlace al pie del menú).

## 11. Exportación de datasets

Panel → **Datasets**:

1. Elige el dataset: observaciones, puntos GPS, recorridos, perfiles, velocidades por calle, anomalías, aristas, nodos.
2. Filtra por fechas, recorrido, dispositivo seudónimo, calle, velocidad, hora o día.
3. Exporta en **CSV**, **XLSX** (con hoja de metadatos), **JSON** o **GeoJSON**.
4. Marca **«Anonimizado para investigadores»** para compartir fuera del equipo: sin identificadores de dispositivo, recorrido cifrado, coordenadas a 4 decimales (~11 m), hora al cuarto de hora y **200 m recortados al inicio y al final** de cada recorrido.
5. **Paquete por periodo**: ZIP mensual/anual con todos los datasets agregados o anonimizados + diccionario de datos + manifiesto SHA-256.

Los archivos se guardan también en `servidor\datos\exportes\AAAA\MM\` y los paquetes en `servidor\datos\exportes\periodos\`.

## 12. Copias de seguridad

- Automáticas cada 24 h y manuales con `respaldo.bat` o desde el panel.
- Se usan la API de respaldo en línea de SQLite (no detiene el servidor), `PRAGMA integrity_check`, compresión gzip y un archivo `.sha256` por copia.
- Se conservan las últimas 30 (`PUNO_RESPALDOS_CONSERVAR`).
- Panel → Estado del servidor → **Verificar** comprueba la suma y la integridad de una copia.
- Restaurar (con el servidor detenido):
  ```
  cd servidor
  .venv\Scripts\python -m puno.respaldos restaurar --archivo datos\respaldos\puno_AAAAMMDD_HHMMSS_auto.db.gz --destino datos\puno_restaurada.db
  ```
  Luego renombra `puno_restaurada.db` a `puno.db` (guarda antes la actual).
- **Regla 3-2-1**: copia periódicamente `servidor\datos\respaldos` a un disco externo y a una nube (Drive/OneDrive).

## 13. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `1_instalar.bat`: «No se encontró Python» | Python no está en el PATH | Reinstala marcando «Add python.exe to PATH» |
| El panel dice «Falta configurar la clave de administrador» | No se ejecutó `2_configurar.bat` | Ejecútalo y `reiniciar.bat` |
| Panel: «solo disponible desde la laptop» | Se abrió por la URL pública | Ábrelo en la laptop con `http://127.0.0.1:8001/panel/` (o `PUNO_PANEL_SOLO_LOCAL=0` para acceso remoto con login) |
| No aparece URL pública | `cloudflared` no instalado o sin Internet | `3_instalar_cloudflared.bat`; revisa `datos\logs\tunel_salida.log` |
| La app: «127.0.0.1 solo funciona en la misma computadora» | Se escribió la dirección local | Usa la URL pública HTTPS |
| La app: «Credenciales no válidas» | Clave del proyecto cambiada | Reenvía el enlace de configuración |
| La app: «Sin conexión con el servidor» | Sin datos móviles, laptop apagada o URL del túnel rápido cambió | Se reintenta solo; comprueba `estado.bat` y, si la URL cambió, reenvía el enlace |
| Recorridos recibidos pero **0 observaciones** | Puntos con precisión > 25 m (interiores) o a más de 20 m de una calle vehicular | Iniciar al aire libre, esperar «GPS conectado», recorrer calles del área del grafo (radio 3 km del centro) |
| Se detiene la grabación con la pantalla apagada | Ahorro de batería del fabricante | En la app: Ajustes → «Funcionamiento con pantalla apagada» → sin restricciones |
| «Demasiados intentos» en el login | 5 claves incorrectas seguidas | Espera 15 minutos |
| Olvidé la clave del panel | — | `servidor\.venv\Scripts\python -m puno.admin_cli clave` (desde la carpeta `servidor`) |
| El servidor no arranca | Puerto 8001 ocupado | Cambia `PUNO_PUERTO` en `.env` (y el servicio del túnel con dominio fijo) |

Registros útiles: `servidor\datos\logs\servidor.log`, `supervisor.log`, `tunel_salida.log`, y la **Bitácora** en *Estado del servidor*.
