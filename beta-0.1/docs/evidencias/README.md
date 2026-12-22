# Evidencias de funcionamiento y evaluación

Este registro separa resultados de simulación, pruebas de software y capturas reales. Las figuras provienen del artículo suministrado por el equipo; no son nuevas pruebas ejecutadas al organizar esta documentación.

## 1. Simulación sobre la geometría vial real (zona piloto de 700 m)

### Cobertura

![Panel de cobertura simulada](simulacion/01_cobertura.png)

**Evidencia:** 450 de 539 aristas con observaciones, 308 recorridos simulados y 1676 observaciones. El fondo de mapa no se cargó durante esta captura del artículo, pero la geometría de las aristas sí está visible. Figura 5.

### Tráfico por hora

![Panel de tráfico simulado](simulacion/02_trafico.png)

**Evidencia:** a las 18:00, 19 aristas tienen al menos tres observaciones (11 normales y 8 muy lentas). Los demás tramos tienen pocos datos o ninguno. Figura 6.

### Posible anomalía programada

![Anomalía programada detectada](simulacion/03_anomalia.png)

**Evidencia:** tres observaciones del mismo evento artificial de baja velocidad, programado a 5 km/h, fueron identificadas en la Avenida Costanera. No constituye un incidente de tráfico comprobado. Figura 7.

### Distancia frente a tiempo

![Comparación de rutas](simulacion/04_comparacion_rutas.png)

**Evidencia:** Dijkstra usando distancia y pesos temporales simulados puede seleccionar rutas distintas. La ruta de menor tiempo (2067,6 m; 4,42 min) frente a la de menor distancia (2049,6 m; 4,53 min con los pesos temporales) ilustra el mecanismo. Figura 10.

## 2. Capturas reales: integración celular-servidor

### Precisión de los puntos

![Precisión GPS real por recorrido](capturas_reales/01_precision_gps.png)

**Evidencia:** el artículo reporta siete recorridos reales con 20 puntos, aunque únicamente dos cumplieron el umbral de precisión de 25 m. Esos puntos quedaron fuera de la tolerancia de asociación a calles (20 m), de modo que no generaron observaciones. Figura 8.

### Panel de la base real

![Panel conectado a la base real](capturas_reales/02_panel_real.png)

**Evidencia:** recepción de siete recorridos y cero aristas observadas de 4139 en el grafo ampliado. No hay velocidades reales por calle en esta evaluación. Figura 9.

## 3. Resumen de comprobaciones

Consultar [resultados registrados y plan de validación](resultados_y_pruebas.md).

Fuente principal para cifras y leyendas: [artículo Puno en movimiento, secciones 3.8 y 4](../articulos/1_Articulo_Puno_en_movimiento.pdf). Las imágenes originales permanecen también en la carpeta LaTeX para que el artículo conserve todas sus dependencias.

## 4. Evidencia pendiente

Una nueva campaña GPS exterior debe producir capturas de buena precisión, puntos asociados a calles y observaciones de velocidad reales. Documentar fecha, criterios y cantidades agregadas; no publicar trayectorias individuales, identificadores únicos, credenciales ni datos que permitan identificar a participantes. Antes de publicar capturas, comprobar que no exponen esos datos.
