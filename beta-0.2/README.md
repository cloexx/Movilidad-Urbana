# Puno en Movimiento · Beta 0.2

Versión de desarrollo del sistema de movilidad urbana.

## Componentes

- `servidor/`: código Python y dependencias.
- `app-android/`: aplicación Android.
- `panel/` y `visualizador/`: interfaces web.
- `cpp/`: componente C++.
- `despliegue/` y `windows/`: scripts de configuración y ejecución.
- `docs/`: documentación disponible para la versión pública.

## Instalación

Consulta la documentación disponible en `docs/`. Configura tu propio entorno y credenciales localmente; utiliza la plantilla `servidor/.env.example`.

Esta copia pública no incluye bases de datos ni recorridos, respaldos privados, entornos virtuales o archivos de documentación y pruebas que contienen información sensible. Conserva esos archivos localmente y utiliza datos sintéticos para pruebas públicas.

El archivo de GitHub Actions se conserva dentro de esta versión como referencia; GitHub solo ejecuta workflows ubicados en la carpeta .github/workflows de la raíz del repositorio.