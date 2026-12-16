# Puno en movimiento

**Sistema de investigación de movilidad urbana mediante GPS y grafos viales**

Proyecto académico del curso Algoritmos y Estructuras de Datos, Escuela Profesional de Ingeniería de Sistemas, Universidad Nacional del Altiplano, Puno.

La aplicación RutaPuno registra recorridos GPS de forma voluntaria. El servidor relaciona sus puntos con las calles de OpenStreetMap y genera observaciones de velocidad, perfiles temporales, posibles anomalías y datasets. Un panel web permite consultar la red y un programa C++ aplica estructuras de datos y algoritmos de grafos para analizarla.

> Estado: prototipo funcional evaluado con datos simulados sobre calles reales de Puno. Las primeras capturas físicas confirmaron la recepción de datos, pero todavía no produjeron observaciones válidas de velocidad por calle. Las cifras simuladas no representan el tráfico real.

## Arquitectura

![Arquitectura del sistema](docs/diagramas/arquitectura.png)

## Estructura del repositorio

| Directorio | Responsabilidad |
|---|---|
| `app-android/` | Recolector GPS en Kotlin y Jetpack Compose. |
| `servidor/` | API FastAPI, SQLite, OSMnx, procesamiento, análisis y exportación. |
| `visualizador/` | Panel de investigación en HTML, CSS, JavaScript y Leaflet. |
| `cpp/` | Análisis de grafos con listas de adyacencia, Welford, BFS y Dijkstra (C++17). |
| [`docs/`](docs/README.md) | Artículo científico, revisión bibliográfica, manuales, diagramas y evidencias. |

## Resultados de la evaluación

| Indicador | Zona de 700 m (simulación) | Zona de 3000 m (capturas reales) |
|---|---:|---:|
| Nodos | 340 | 2727 |
| Aristas | 539 | 4139 |
| Componentes conexas | 1 | 1 |
| Recorridos | 308 simulados | 7 reales |
| Puntos GPS | 14 414 | 20 |
| Observaciones de velocidad | 1676 simuladas | 0 |
| Aristas con observaciones | 450 | 0 |

Fuente: [artículo del equipo, secciones 3.8 y 4](docs/articulos/1_Articulo_Puno_en_movimiento.pdf), evaluación documentada en diciembre de 2026. El conteo real de esta tabla corresponde al artículo más reciente, no a la primera prueba de cinco recorridos.

## Inicio rápido

Requiere Python 3.11 (o una versión compatible con las dependencias del proyecto), conexión a Internet para descargar OSM y, para las demás partes, Android Studio con SDK y un compilador C++17.

En PowerShell, desde la raíz del repositorio:

```powershell
cd servidor
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
```

Consulta el [manual de instalación y demostración](docs/manuales/guia_de_uso.md) para generar una base simulada independiente, levantar FastAPI, abrir el panel y probar un celular físico. El [manual técnico](docs/manuales/Manual_tecnico_Proyecto_Puno.pdf) explica el código módulo por módulo.

## Documentación académica

- [Artículo de investigación](docs/articulos/1_Articulo_Puno_en_movimiento.pdf).
- [Estado del arte](docs/articulos/3_Estado_del_arte_Puno_en_movimiento.pdf).
- [Diagramas y flujo de datos](docs/diagramas/README.md).
- [Evidencias y resultados](docs/evidencias/README.md).
- [Decisiones técnicas y límites](docs/decisiones.md).
- [Presentación técnica](docs/presentacion/Proyecto_Puno_Exposicion_Tecnica.pptx).

## Autores

Según el artículo presentado por el equipo:

- Jhonatan Parillo Umiña
- Alain Nelson Rodriguez Aguilar
- Luiggi Leonel Yefry Choque Galvez
- Melvin Marconi Pandia Quispe

## Datos y privacidad

La geometría de las vías proviene de OpenStreetMap (© OpenStreetMap contributors). Los recorridos GPS originales se conservan en almacenamiento privado; no deben subirse a GitHub. No deben publicarse bases de datos de recorridos, identificadores personales, archivos de entorno ni claves reales. Ver [decisiones y límites](docs/decisiones.md#privacidad-y-publicación).

Los materiales académicos se mantienen con su autoría original. No se ha añadido una licencia general al repositorio: el equipo debe decidirla de común acuerdo.
