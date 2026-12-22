# Pruebas — Beta 0.3 en proceso

El 22 de diciembre de 2026 se verificó el servicio de Railway con un cliente de prueba que reproduce las solicitudes HTTP de la aplicación. Los resultados aquí descritos son técnicos y no contienen datos de participantes.

| Prueba | Resultado |
|---|---|
| Salud pública y versión del servidor | HTTP 200, versión `0.3.0-beta-en-proceso` |
| Panel administrativo | HTTP 200 |
| Registro móvil sin clave | HTTP 401, esperado |
| Registro móvil autenticado | HTTP 200 |
| Heartbeat móvil autenticado | HTTP 200 |
| Recorrido marcado como simulado en el servidor real | HTTP 422, esperado |
| Verificación de recorrido simulado rechazado | No existe, esperado |
| Inicio y cierre de sesión de administrador | Correctos |
| Dataset simulado de Candelaria | 4,139 tramos × 168 horas |
| Exportación CSV y listado de datasets | HTTP 200 |
| Compilación del APK en este entorno | Bloqueada por permisos de Gradle |
| Ejecución y envío GPS desde un teléfono físico | Pendientes |

La prueba técnica no guardó recorridos GPS sintéticos en la base real. El dispositivo de prueba fue deshabilitado al finalizar.

## Prueba en un teléfono

1. Compilar el proyecto de `app-android/` en Android Studio y ejecutar la aplicación en un dispositivo autorizado.
2. Configurar el dominio HTTPS del servidor y la clave del proyecto; pulsar Probar conexión.
3. Aceptar el consentimiento y registrar el dispositivo. Realizar un recorrido corto y voluntario con GPS real.
4. Enviar desde la app y comprobar el acuse de recepción y el recorrido en el panel.
5. Repetir utilizando datos móviles y verificar la retención local según los estados de envío.

## Pruebas unitarias

Servidor: `python -m pytest -q tests` desde `servidor/`, con las dependencias instaladas.

Android: `gradlew.bat testDebugUnitTest assembleDebug` desde `app-android/`, con Android SDK y JDK configurados.
