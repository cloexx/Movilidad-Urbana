# Decisiones de diseño y límites del MVP

Registro explicativo reconstruido a partir del código y el artículo del equipo. No se presenta como un historial contemporáneo de los commits.

| Decisión | Justificación | Límite / mejora |
|---|---|---|
| Kotlin con servicio de ubicación en primer plano | Capturar solo durante un recorrido iniciado y mantener notificación visible. | El GPS puede degradarse en interiores y el servicio consume batería. |
| Archivos JSONL en almacenamiento privado y envío manual | Conservar un recorrido aun cuando no hay conexión con la API. | Sin cronograma de sincronización automática o despliegue remoto. |
| FastAPI, Pydantic y SQLite | Validar JSON, exponer endpoints y facilitar persistencia local sin un motor externo. | Un despliegue multiusuario requeriría autenticación, HTTPS y diseño de concurrencia adecuados. |
| OSMnx y grafo no dirigido | Obtener geometría vial abierta y simplificar el MVP académico. | Se ignoran sentidos de circulación; las rutas no constituyen navegación vehicular garantizada. |
| Proyección UTM 19S y STRtree | Medir distancias en metros y evitar comparar exhaustivamente cada punto con todas las calles. | La calle más cercana no siempre es la calle recorrida. Un map-matching más robusto puede considerar continuidad y rumbo. |
| Filtrar puntos y tramos | Reducir ruido: precisión máxima 25 m, salto máximo 90 km/h, tolerancia a calle 20 m y mínimo dos puntos por tramo. | Umbrales iniciales, no validados para todo Puno. No relajarlos solo para aumentar la cobertura. |
| Guardar puntos originales y regenerar derivados | Mantener trazabilidad; volver a calcular observaciones, perfiles, referencias y anomalías. | Respaldar bases privadas antes de reprocesar y no sustituir el grafo con resultados existentes. |
| Perfiles por calle, día y hora | Analizar variaciones temporales con conteo, media y desviación. | Muchas franjas tienen pocos datos; distinguir ausencia de observaciones de baja velocidad. |
| Referencia percentil 85 o velocidad supuesta por tipo | Disponer de una referencia aun cuando la calle tiene poca información. | Exigir diez observaciones para la referencia propia y conservar el método usado. Las referencias supuestas no son mediciones. |
| Posible anomalía estadística | Localizar observaciones inusualmente bajas con historia suficiente, caída y desviación. | No inferir accidentes, congestión u otras causas sin verificar. |
| Leaflet y exportaciones CSV/GeoJSON | Explorar la cobertura y facilitar análisis externo con formatos abiertos. | El fondo cartográfico necesita acceso a teselas; las exportaciones no deben revelar recorridos individuales. |
| C++17 con listas de adyacencia, Welford, BFS y Dijkstra | Demostrar estructuras de datos, estadística incremental, conectividad y ruta de costo mínimo. | El programa usa pesos estáticos, y las velocidades sin observaciones son supuestas. El grafo y el algoritmo se complementan. |
| Bases de simulación y reales separadas | Evaluar el flujo sin presentar tráfico inventado como medición real. | El simulador no reemplaza la campaña de campo. |

## Evolución de cobertura

- El piloto inicial de 700 m permitió desarrollar y evaluar con una red pequeña.
- Se amplió a 3000 m para cubrir una zona mayor, utilizando una base separada.
- La ampliación mejora la cobertura geométrica, no la cantidad ni calidad de mediciones reales.

## Privacidad y publicación

- Solicitar consentimiento antes de registrar ubicaciones y registrar solo durante un recorrido activo.
- No subir bases SQLite, JSONL GPS, archivos de entorno, claves, APK ni otros archivos privados o generados. El `.gitignore` actual excluye estas categorías; revisar siempre qué se prepara con `git status`.
- No publicar recorridos individuales ni mostrar credenciales en capturas. Revisar que los materiales académicos tengan autorización de coautores y titulares de las figuras.
- Los valores de clave empleados localmente son de desarrollo; no sirven como mecanismo de seguridad de producción. Si se despliega un servicio remoto, añadir HTTPS y autenticación adecuada, proteger las consultas de recorridos y fijar controles de acceso.
- Reconocer OpenStreetMap como fuente de las geometrías (© OpenStreetMap contributors) y respetar sus condiciones de uso al distribuir datos.

## Prioridades para concluir el proyecto

1. Completar recorridos reales exteriores y verificar el map-matching.
2. Contrastar los resultados del panel real y C++ con mediciones aceptadas.
3. Mantener una demostración reproducible y distinguir siempre datos reales, simulados y estimados.
4. Como mejora posterior, representar sentidos de circulación, elevar cobertura por franja y evaluar un despliegue remoto seguro.
