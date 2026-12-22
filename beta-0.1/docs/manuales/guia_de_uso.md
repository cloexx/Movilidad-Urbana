# Guía de instalación, uso y demostración

## 1. Preparar el servidor en Windows

Desde la raíz de `Movilidad-Urbana` o `proyecto_puno`, abrir PowerShell.

```powershell
cd servidor
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
```

Si ya existe `.venv`, no es necesario recrearlo. Las dependencias se instalan dentro del entorno virtual. Las pruebas integradas utilizan bases temporales; no necesitan tus capturas privadas.

## 2. Preparar una práctica simulada independiente

Usar una carpeta nueva destinada solo a la demostración. No seleccionar la base real ni reemplazar un grafo que ya tenga datos procesados. El siguiente comando necesita Internet para descargar OpenStreetMap.

```powershell
$env:PUNO_DATOS = "$PWD\datos\demo_simulada"
.\.venv\Scripts\python.exe -m puno.grafo --radio 700
.\.venv\Scripts\python.exe -m puno.simulador --recorridos 300
.\.venv\Scripts\python.exe -m puno.pipeline --todo
```

El simulador añade recorridos normales y siete del guion de anomalía. El número exacto de aristas, observaciones y perfiles puede diferir del artículo por cambios de OpenStreetMap, fechas, dependencias o registros previos. No repetir el simulador sobre la misma base si se quiere una reproducción limpia.

Para una práctica sin descargar OSM, puede usarse una carpeta nueva y `python -m puno.simulador --grilla --recorridos 30` con el Python del entorno virtual: genera una cuadrícula ficticia, **no** la red de Puno.

## 3. Encender el servidor y abrir el panel

Mantener el mismo `PUNO_DATOS` en la terminal. Elegir una clave local de prueba y usar esa misma configuración en la app si se realizarán envíos. No escribir claves privadas en archivos que se suban al repositorio.

```powershell
$env:PUNO_API_KEY = "REEMPLAZAR_POR_CLAVE_LOCAL"
.\.venv\Scripts\python.exe -m uvicorn puno.api:app --host 127.0.0.1 --port 8001
```

| Dirección | Función |
|---|---|
| http://127.0.0.1:8001/docs | Documentación interactiva de FastAPI. |
| http://127.0.0.1:8001/panel/ | Panel de investigación. |
| http://127.0.0.1:8001/api/resumen | Resumen de los datos en JSON. |

El servidor debe permanecer ejecutándose mientras se consulta o se reciben recorridos. `Ctrl+C` lo detiene. No exponer directamente esta API de desarrollo a Internet.

### Elegir la base real en lugar de la simulación

Solo si existe una copia local de los recorridos y del grafo real:

```powershell
$env:PUNO_DATOS = "$PWD\datos\reales_3000"
$env:PUNO_API_KEY = "REEMPLAZAR_POR_CLAVE_LOCAL"
.\.venv\Scripts\python.exe -m uvicorn puno.api:app --host 127.0.0.1 --port 8001
```

No se incluye una base de datos privada en GitHub ni en esta documentación.

## 4. Compilar e instalar RutaPuno

1. Abrir `app-android` con Android Studio.
2. Esperar la sincronización de Gradle y la instalación del SDK necesario.
3. Para celular físico: activar opciones de desarrollador y depuración USB, conectar el celular y aceptar la autorización.
4. Seleccionar el dispositivo y pulsar **Run**. Como alternativa, desde `app-android`:

   ```powershell
   .\gradlew.bat assembleDebug
   ```

5. Revisar la configuración de conexión en `Datos.kt`. En el repositorio consultado el URL inicial es el del emulador (10.0.2.2:8000); para USB y el puerto de esta guía se necesita la URL local del teléfono indicada abajo. El manifiesto principal tiene tráfico HTTP sin cifrar desactivado; si el APK de desarrollo no permite esta conexión, hace falta una configuración exclusivamente debug que habilite el HTTP local. No desactivar esa protección en producción.

### Conectar el celular físico mediante USB

En otra ventana PowerShell:

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb devices
& $adb reverse tcp:8001 tcp:8001
```

La app de prueba debe apuntar a `http://127.0.0.1:8001` con la misma clave del servidor. Si cambias la configuración de la app, vuelve a compilar e instalar. Con un emulador, su dirección habitual hacia el host es 10.0.2.2; ajusta también el puerto al que realmente usa Uvicorn.

La configuración de USB que funcionó durante el desarrollo era local. No constituye un servidor público disponible desde cualquier lugar.

## 5. Registrar un recorrido

1. Abrir **Ruta Puno** y aceptar participar voluntariamente.
2. Conceder ubicación precisa y las notificaciones necesarias.
3. En una zona exterior y con el vehículo detenido, pulsar **Iniciar recorrido**. Esperar señal GPS de buena precisión, idealmente de 25 m o menos.
4. Realizar un recorrido vehicular de prueba. No manipular el teléfono mientras se conduce; hacerlo como acompañante o antes/después del trayecto.
5. Al terminar y detenerse en un lugar seguro, seleccionar **Finalizar recorrido**.
6. El archivo permanece almacenado de manera privada en el móvil. Para enviarlo, una vez conectado al servidor, pulsar **Enviar recorridos pendientes**.
7. Revisar el mensaje de éxito y consultar `/api/recorridos` o `/api/resumen` en la laptop.

**Sin cable o sin laptop:** sí se puede registrar y guardar; no se puede enviar a una API inaccesible. Se puede sincronizar más tarde cuando el servidor vuelva a estar disponible. Un despliegue remoto seguro sería una mejora futura.

## 6. Consultar resultados

El panel ofrece tres vistas de la misma red vial:

- Grafo 1: cobertura (aristas con y sin observaciones).
- Grafo 2: tráfico según hora.
- Grafo 3: tráfico según día de semana y hora.
- Detalle de calle y posibles anomalías: valores estadísticos y localización sobre el grafo cuando están disponibles.

La advertencia de datos simulados no debe ocultarse en una exposición. Si no se genera ninguna observación, eso puede deberse a puntos rechazados por precisión, distancia a calle o falta de puntos consecutivos; no prueba que el tránsito sea cero.

Para reprocesar una base local de forma explícita, usar otra terminal con el mismo `PUNO_DATOS`:

```powershell
.\.venv\Scripts\python.exe -m puno.pipeline --todo
```

Los archivos CSV y GeoJSON se generan en la subcarpeta `exportes` de la base configurada. Evitar ejecutar procesos de reconstrucción simultáneos sobre la misma base.

## 7. Ejecutar C++17

Después de producir los CSV, desde la carpeta `cpp` y con un compilador g++ instalado:

```powershell
g++ -std=c++17 -O2 -Wall -Wextra grafo_aristas.cpp -o grafo_aristas.exe
.\grafo_aristas.exe ..\servidor\datos\demo_simulada\exportes\aristas.csv ..\servidor\datos\demo_simulada\exportes\observaciones.csv
```

Para calcular una ruta, añadir dos identificadores numéricos de nodos existentes (columnas `u` y `v` de `aristas.csv`), no las palabras ORIGEN o DESTINO. En una base real con cero observaciones, las velocidades usadas para rutas serán estimadas; no interpretarlas como velocidades medidas.

## 8. Preparar una exposición

- Mostrar la arquitectura y explicar el papel de cada lenguaje.
- Usar primero el panel simulado para mostrar cobertura, tráfico, anomalías y rutas.
- Mostrar después los resultados reales sin confundir recepción de puntos con observaciones de velocidad válidas.
- Ejecutar pytest y C++ en vivo si hay tiempo.
- Cerrar con limitaciones y la validación de campo pendiente.

Ver el [registro de evidencias](../evidencias/README.md) y el [manual técnico](Manual_tecnico_Proyecto_Puno.pdf).

> Esta guía documenta el código consultado y las pruebas registradas. No se ejecutó una nueva prueba de campo ni se comprobó un despliegue remoto al organizar los documentos.
