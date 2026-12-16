# Resultados y pruebas

## Resultados documentados en el artículo

| Comprobación | Resultado informado | Naturaleza |
|---|---|---|
| Red piloto, 700 m | 340 nodos, 539 aristas, 37,7 km de vías, 1 componente | Geometría OSM |
| Red ampliada, 3000 m | 2727 nodos, 4139 aristas, 329,1 km, 1 componente | Geometría OSM |
| pytest | 2 pruebas aprobadas | Verificación automatizada |
| Procesamiento piloto | 308 recorridos, 14 414 puntos; 12 539 pasan limpieza | Simulación |
| Cobertura y análisis | 1676 observaciones, 450 aristas con datos, 1360 perfiles, 539 referencias, 3 posibles anomalías | Simulación |
| Recepción de GPS | 7 recorridos y 20 puntos, 2 válidos, 0 asociados a calle | Capturas reales de conexión |
| Velocidades reales por arista | 0 observaciones | Aún no validadas |
| Comparación de rutas | Ruta temporal C++ coincidente con NetworkX para el caso estudiado | Pesos simulados |

Cifras del artículo original que el equipo entregó. Los tiempos son mediciones de laboratorio puntuales, no una garantía de rendimiento. Ver artículo §4 para metodología, entorno y límites.

## Registros de desarrollo compartidos durante la construcción

- La sesión previa de pytest en Windows mostró `2 passed, 1 warning in 3.93s` después de corregir la configuración de API_KEY. La advertencia era de deprecación de una dependencia del cliente de pruebas.
- La consola de C++ mostró 340 nodos, 539 aristas, una componente, 1676 observaciones simuladas y 450 aristas con datos. La consulta de ruta inicial dio 12 aristas, 1021,23 m y 2,27304 min estimados. Esta es una consulta distinta de la comparada en el artículo.
- El servidor local recibió inicialmente cinco recorridos con 15 puntos. El artículo posterior incorpora dos recorridos y cinco puntos adicionales.
- La descarga de la red ampliada registró 4139 aristas y 329,1 km de vías.

Esta lista transcribe resultados compartidos en el desarrollo; no es un archivo de log original ni una nueva ejecución.

## Plan de validación de campo

| Prueba | Criterio | Estado |
|---|---|---|
| Captura voluntaria GPS | Guardar recorrido sin exigir conexión al servidor | Documentada en la implementación; repetir con recorrido real |
| Envío y deduplicación | Recorrido recibido; reenviar el mismo ID no crea duplicados | API verificada en prueba automatizada; recepción física registrada |
| Filtro de precisión | Identificar puntos válidos y rechazados | Evidencia inicial documentada |
| Asociación a calles | Obtener puntos válidos a 20 m o menos de la arista y tramos suficientes | Pendiente de recorrido de campo |
| Perfiles reales | Registrar velocidades por calle y franja con soporte suficiente | Pendiente |
| Verificación de sentido vial | Respetar calles de un solo sentido | Mejora futura |
| Envío a servidor remoto | Conexión segura fuera del entorno local | No implementado en la versión documentada |

Para una demostración inicial, realizar dos o tres recorridos vehiculares al aire libre de aproximadamente 10–15 minutos si es posible, repetir una vía y comprobar calidad de señal. Esto es una propuesta de prueba, no evidencia de éxito ni garantía de representatividad.

Una vez terminadas las pruebas, registrar únicamente fechas, condiciones generales, conteos agregados, cobertura y resultados de pytest. No subir puntos GPS individuales ni bases de recorridos privados.
