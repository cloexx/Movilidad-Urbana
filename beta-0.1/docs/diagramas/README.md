# Diagramas del sistema

## 1. Arquitectura general

![Arquitectura del recolector, servidor, procesamiento, panel y C++](arquitectura.png)

**Lectura:** RutaPuno registra GPS y envía recorridos mediante HTTP. SQLite conserva los datos y recibe las aristas descargadas de OSM. Python genera los productos analíticos; FastAPI los sirve al panel y los CSV alimentan el programa C++.

Fuente: figura 2 del artículo de investigación del equipo.

## 2. Flujo interno del procesamiento

El siguiente diagrama es editable en Markdown (Mermaid) y se basa en `procesar.py` y `pipeline.py`. Muestra la lógica general, no una transcripción literal de cada función.

```mermaid
flowchart TD
    A["Recorrido GPS recibido"] --> B["Ordenar por tiempo y limpiar puntos"]
    B --> C{"¿Punto válido?"}
    C -- No --> D["Descartar del análisis"]
    C -- Sí --> E["Proyectar coordenadas a UTM 19S"]
    E --> F["Buscar arista cercana con STRtree"]
    F --> G{"¿Distancia ≤ 20 m?"}
    G -- No --> H["Sin calle asociada"]
    G -- Sí --> I["Corregir etiquetas aisladas y agrupar puntos consecutivos"]
    I --> J{"¿Tramo aceptable?"}
    J -- No --> K["No crear observación"]
    J -- Sí --> L["Estimar velocidad en km/h"]
    L --> M["Guardar observación por arista"]
    M --> N["Recalcular perfiles, referencias y anomalías"]
    N --> O["Exportar CSV y GeoJSON"]
    O --> P["Panel Leaflet"]
    O --> Q["Grafo y algoritmos C++"]
```

Puntos GPS con precisión peor que 25 m y saltos superiores a 90 km/h se filtran; se requieren al menos dos puntos por tramo. Consultar `config.py` para los umbrales exactos.

## 3. Modelo relacional SQLite

Diagrama elaborado a partir del esquema comprobado en `servidor/puno/db.py`. Se muestran campos principales; la descripción completa está en el código.

```mermaid
erDiagram
    RECORRIDOS ||--o{ PUNTOS : contiene
    RECORRIDOS ||--o{ OBSERVACIONES : produce
    ARISTAS ||--o{ OBSERVACIONES : recibe
    ARISTAS ||..o{ PERFILES : agrupa
    ARISTAS ||..o| REFERENCIAS : describe
    OBSERVACIONES o|--o| ANOMALIAS : origina
    ARISTAS ||..o{ ANOMALIAS : localiza

    RECORRIDOS {
        TEXT id PK
        TEXT dispositivo
        INTEGER inicio
        INTEGER fin
        INTEGER n_puntos
        INTEGER simulado
        INTEGER procesado
        TEXT recibido_en
    }
    PUNTOS {
        INTEGER id PK
        TEXT recorrido_id FK
        REAL lat
        REAL lon
        REAL velocidad
        REAL precision_gps
        INTEGER timestamp
        INTEGER valido
    }
    ARISTAS {
        TEXT edge_id PK
        INTEGER u
        INTEGER v
        TEXT nombre
        TEXT tipo
        REAL longitud_m
        TEXT geometria
    }
    OBSERVACIONES {
        INTEGER id PK
        TEXT recorrido_id FK
        TEXT edge_id FK
        INTEGER n_puntos
        REAL velocidad_kmh
        INTEGER dia_semana
        INTEGER hora
        INTEGER simulado
    }
    PERFILES {
        TEXT edge_id PK
        INTEGER dia_semana PK
        INTEGER hora PK
        INTEGER n
        REAL vel_media
        REAL vel_desv
        REAL tiempo_medio_s
    }
    REFERENCIAS {
        TEXT edge_id PK
        REAL vel_ref
        INTEGER n
        TEXT metodo
    }
    ANOMALIAS {
        INTEGER id PK
        INTEGER observacion_id FK, UK
        TEXT edge_id
        REAL vel_obs
        REAL vel_hist
        REAL variacion_pct
        REAL z
        INTEGER simulado
    }
```

**Nota:** las relaciones hacia perfiles, referencias y el campo `edge_id` de anomalías son lógicas (este esquema no declara esas claves externas). Las otras relaciones corresponden a las FK explícitas. `observacion_id` de anomalías es único y admite NULL según el esquema SQL. La tabla perfiles usa una clave primaria compuesta por arista, día y hora.

## 4. Red vial como grafo

![Red vial 3000 m y piloto 700 m](red_vial.png)

Fuente: figura 4 del artículo, elaborada sobre datos de OpenStreetMap (© OpenStreetMap contributors).

El círculo de análisis de 3000 m amplía la cobertura de la geometría y no equivale a tener velocidades medidas en toda la ciudad. Las aristas se modelan sin separar direcciones en el MVP.

## 5. Evolución del proyecto

![Evolución del proyecto](evolucion.png)

Fuente: figura 1 del artículo. Resume la evolución registrada por el equipo desde los prototipos hasta el sistema integrado.
