"""API para integraciones futuras (taxis, transporte público, turismo,
plataformas de movilidad, sistemas universitarios y otros recolectores).

No hay integraciones activas con servicios comerciales: cada socio recibe un
identificador y una clave propios creados desde el panel (Configuración →
Integraciones). Los datos recibidos se guardan con su ``fuente_id`` y nunca
se mezclan sin identificar con los de la app propia.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from . import config, sincronizacion
from .modelos import LoteIn
from .rutas_movil import ip_reducida
from .seguridad import con_db, exigir_fuente

router = APIRouter(prefix="/api/v1/integracion", tags=["integraciones"])


@router.get("/esquema")
def esquema():
    """Descripción legible del formato de intercambio (pública)."""
    return {
        "version": config.VERSION,
        "autenticacion": "Cabeceras X-Fuente y X-Fuente-Clave emitidas por el equipo del proyecto",
        "recorrido": {
            "id": "texto único 8-64 caracteres [A-Za-z0-9_.:-]",
            "dispositivo": "(se ignora) se usa '<fuente>:<vehiculo>' si se envía 'vehiculo'",
            "inicio": "milisegundos UTC", "fin": "milisegundos UTC (opcional)",
            "n_puntos": "entero", "checksum": "SHA-256 de 'timestamp:lat_e7:lon_e7' unidos por \\n",
            "modo": "taxi | bus | combi | moto | auto | bicicleta | pie | otro",
            "puntos": [{"lat": "grados", "lon": "grados", "altitud": "m", "velocidad": "m/s",
                        "precision_gps": "m", "rumbo": "grados", "timestamp": "ms UTC"}],
        },
        "salidas": ["/api/v1/integracion/velocidades (agregadas por arista y franja, sin datos personales)"],
    }


@router.post("/recorridos")
def recibir_lote(lote: LoteIn, request: Request, vehiculo: Optional[str] = Query(None, max_length=40),
                 fuente: str = Depends(exigir_fuente), con=Depends(con_db)):
    disp = f"{fuente}:{vehiculo or 'flota'}"
    res = []
    for rec in lote.recorridos:
        codigo, cuerpo = sincronizacion.recibir(con, rec.model_dump(), disp, ip_reducida(request), origen="externo", fuente_id=fuente)
        res.append({"http": codigo, **cuerpo})
    return JSONResponse({"ok": all(r["http"] == 200 for r in res), "resultados": res})


@router.get("/velocidades")
def velocidades(hora: Optional[int] = Query(None, ge=0, le=23), dia: Optional[int] = Query(None, ge=0, le=6),
                fuente: str = Depends(exigir_fuente), con=Depends(con_db)):
    """Velocidades agregadas por arista (solo franjas con datos suficientes)."""
    sql = ("SELECT p.edge_id, a.nombre, p.dia_semana, p.hora, p.n, ROUND(p.vel_media,1) vel_media_kmh "
           "FROM perfiles p JOIN aristas a USING(edge_id) WHERE p.n >= ?")
    args = [config.MIN_OBS_FRANJA]
    if hora is not None:
        sql += " AND p.hora=?"; args.append(hora)
    if dia is not None:
        sql += " AND p.dia_semana=?"; args.append(dia)
    return {"fuente": fuente, "minimo_observaciones": config.MIN_OBS_FRANJA,
            "datos": [dict(r) for r in con.execute(sql, args)]}
