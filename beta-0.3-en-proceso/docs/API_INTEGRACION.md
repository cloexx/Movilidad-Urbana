# API para integraciones futuras

Diseñada para que aplicaciones de taxis, transporte público, turismo, plataformas de movilidad, sistemas universitarios u otros recolectores puedan **aportar** recorridos y **consultar** velocidades agregadas. No existe hoy ninguna integración activa con servicios comerciales (WhatsApp, InDrive, Waze, Google Maps): la API queda preparada.

## Credenciales

El equipo crea una credencial por socio en el panel → *Configuración → Integraciones externas*. Se entrega:

```
X-Fuente: taxi-3fa2c1
X-Fuente-Clave: <clave mostrada una sola vez>
```

La credencial puede desactivarse en cualquier momento. Todos los datos recibidos quedan marcados con `origen = externo` y `fuente_id`.

## Formato de un recorrido

```json
{
  "id": "taxi-2027-000123",
  "inicio": 1798700000000,
  "fin": 1798700600000,
  "modo": "taxi",
  "n_puntos": 2,
  "checksum": "<sha256>",
  "puntos": [
    {"lat": -15.8402, "lon": -70.0219, "altitud": 3830, "velocidad": 8.1, "precision_gps": 6, "rumbo": 45, "timestamp": 1798700000000},
    {"lat": -15.8399, "lon": -70.0215, "altitud": 3830, "velocidad": 8.3, "precision_gps": 5, "rumbo": 46, "timestamp": 1798700002000}
  ]
}
```

- `timestamp`, `inicio`, `fin`: milisegundos UTC.
- `velocidad` en m/s; `precision_gps` en metros; `rumbo` en grados.
- `checksum`: SHA-256 en hexadecimal de las líneas `timestamp:lat_e7:lon_e7` unidas por `\n`, donde `lat_e7 = round(lat × 10⁷)` (redondeo hacia arriba en .5), en el mismo orden que `puntos`.

Ejemplo en Python:

```python
import hashlib, math
e7 = lambda v: int(math.floor(v * 1e7 + 0.5))
checksum = hashlib.sha256("\n".join(f"{p['timestamp']}:{e7(p['lat'])}:{e7(p['lon'])}" for p in puntos).encode()).hexdigest()
```

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v1/integracion/esquema` | Descripción del formato (pública) |
| POST | `/api/v1/integracion/recorridos?vehiculo=T12` | Lote `{"recorridos": [...]}` (máx. 50). Responde por recorrido: `estado` (`nuevo`/`duplicado`), `confirmado`, `checksum_servidor` |
| GET | `/api/v1/integracion/velocidades?hora=8&dia=0` | Velocidades medias por arista y franja con al menos 3 observaciones (sin datos personales) |

Códigos: `200` aceptado · `401` credencial inválida · `409` id existente con otros datos · `422` datos no válidos o suma incorrecta · `413` lote demasiado grande.

Reenviar un lote es seguro: los recorridos ya guardados se reconocen como duplicados.
