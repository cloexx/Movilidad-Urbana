# Puno en Movimiento — Beta 0.3 en proceso

Proyecto completo: servidor, panel, visualizador, fuentes Android, C++ y utilidades.
El directorio es independiente de Beta 0.2; no contiene su base GPS, credenciales
ni entornos virtuales. El servidor local y el servidor de Railway conservan bases independientes.

## Inicio local

Ejecutar `iniciar-beta03.ps1` en PowerShell. El servidor se inicia en
http://127.0.0.1:8003/panel/ con un usuario y clave locales generados en
`servidor/datos/ACCESO_LOCAL.txt`. Usa una base independiente y la red OSM
incluida, no la base del proyecto original.

## Flujo

1. **Mapa de movilidad** o **Visualizador**: escoger Candelaria (5–11 febrero
   2026) o datos reales, rango de fechas (hasta 7 días), cargar dataset.
2. Seleccionar fecha, hora o línea de tiempo. Los tres colores usan la velocidad
   relativa a la referencia: verde ≥75%, amarillo 50–74%, rojo <50%; gris
   discontinuo representa cierre hipotético y gris tenue ausencia de datos.
3. Seleccionar una calle para revisar velocidad y evolución durante ese día.
4. **Preparar video** permite seleccionar el intervalo de fecha/hora y la
   velocidad (horas simuladas por segundo), previsualizar y generar un WebM.
   El video tiene la geometría real de OSM, no imágenes satelitales o tiles.
5. El CSV reproduce el dataset del mapa/video, no crea recorridos GPS ficticios.
   El modo real agrega observaciones por fecha/hora con una muestra mínima de 3.
   Los demás paneles administrativos continúan mostrando datos reales.

El dataset compacto de Candelaria vive en
`servidor/datasets_temporales/candelaria_2026.json`: 4139 tramos x 168 horas.
Sus velocidades y cierres son hipótesis, no registros históricos ni una
predicción oficial. La geometría procede de OpenStreetMap (ODbL).

La app Android se incluye íntegra como código fuente (versión `0.3.0-beta-en-proceso`).
Su dirección predeterminada es `https://servidor-puno-production.up.railway.app`;
la clave del proyecto se proporciona en la pantalla de identificación, nunca en el repositorio.
La configuración existente de la app puede modificarse en Ajustes. No se redirigen envíos al entorno local automáticamente.

## Servidor en la nube y prueba móvil

- Panel: https://servidor-puno-production.up.railway.app/panel/
- Salud pública: https://servidor-puno-production.up.railway.app/api/v1/salud
- En Android: introducir la URL sin `/panel/` y la clave del proyecto; pulsar **Probar conexión**.
- Tras el consentimiento, registrar el dispositivo, grabar un recorrido real corto y enviarlo desde la sección de envíos. Comprobarlo en Recorridos del panel.
- Railway utiliza el volumen persistente `/data`. Los escenarios simulados y las exportaciones locales no se trasladan automáticamente a producción.
- Prueba de API en Railway: salud, registro, heartbeat, rechazo de recorridos simulados, login administrativo, dataset temporal y CSV verificados. La comprobación desde un teléfono físico requiere ejecutar la app en el dispositivo.

## Descargar y reutilizar datasets

En **Datasets**, selecciona Observaciones, Recorridos o Puntos GPS, escoge
**Fecha de actividad GPS** o **Fecha de recepción en el servidor** y selecciona
Desde/Hasta. El selector de fechas disponibles indica los días con recorridos
reales. Consultar y exportar CSV, JSON, XLSX o GeoJSON conserva los filtros.
Las exportaciones de observaciones quedan en el servidor y pueden reutilizarse
desde Preparar video con el botón Usar en video.

En **Mapa de movilidad** o **Preparar video** selecciona una fuente:

- Candelaria 2026 u observaciones reales: cargar el periodo; descargar el CSV o
  JSON temporal o pulsar Guardar para video para conservar una instantánea.
- Archivo guardado en el servidor: seleccionar una instantánea o un exporte
  de observaciones compatible.
- Subir un archivo de mi PC: cargar CSV, XLSX o JSON (hasta 100 MB) de
  observaciones por arista y hora. Los archivos importados se validan y se
  guardan normalizados en `servidor/datos/datasets_video`, no en la base GPS.

Un CSV básico debe incluir `edge_id` (o `id_arista`), `fecha` y
`hora_local` (o `fecha_hora_local`), y `velocidad_kmh`. Los archivos
temporales de esta aplicación incluyen además estado, referencia y muestras.
El formato JSON temporal conserva la geometría y las matrices por hora.
Los CSV/XLSX deben usar identificadores de aristas del grafo Puno; las aristas
no reconocidas se indican y se omiten. Los periodos para video son de hasta
siete días; se puede seleccionar un subconjunto de un archivo más largo.
Los puntos GPS crudos carecen de una arista asociada: primero hay que
procesarlos para convertirlos en observaciones. El origen declarado por un
archivo subido no se trata como verificado ni se mezcla con datos reales.
