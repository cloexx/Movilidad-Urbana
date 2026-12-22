# Puno en Movimiento — Beta 0.3 en proceso

Plataforma de recolección y análisis de movilidad urbana basada en FastAPI, SQLite, Kotlin y OpenStreetMap.

## Iniciar y probar

- En local: ejecutar `ABRIR_BETA_03.bat` y abrir `http://127.0.0.1:8003/panel/`.
- Servidor en Railway: `https://servidor-puno-production.up.railway.app`.
- Android: abrir `app-android/` en Android Studio, compilar e instalar en un dispositivo; configurar la URL y la clave del proyecto, suministrada de forma privada.

## Estructura

| Carpeta | Contenido |
|---|---|
| `servidor/` | API, procesamiento GPS, perfiles, datasets, simulador y respaldo |
| `panel/` | Panel administrativo y visualización temporal |
| `visualizador/` | Mapa histórico y visualizador |
| `app-android/` | Aplicación Android Kotlin/Compose y pruebas |
| `cpp/` | Algoritmos y utilidades sobre grafos |
| `windows/`, `despliegue/` | Herramientas de instalación y despliegue |
| `docs/` | Documentación técnica y pruebas |

Incluye una red vial de OpenStreetMap y un escenario sintético de Candelaria de siete días. Las velocidades y cierres son simulados, no observaciones de tránsito reales. El repositorio no incluye bases GPS, claves, sesiones ni datos privados de participantes.

Consulta [las novedades y los pasos de la Beta 0.3](README-BETA-03.md) y [el informe de pruebas](docs/INFORME_PRUEBAS.md).
