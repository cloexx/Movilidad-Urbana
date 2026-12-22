"""Endpoints usados por la aplicación Android (API v1)."""

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from . import config, db, sincronizacion
from .modelos import HeartbeatIn, LoteIn, RecorridoV2, RegistroIn
from .seguridad import con_db, exigir_clave, exigir_dispositivo, hash_token, ip_cliente

router = APIRouter(prefix="/api/v1", tags=["app móvil"])


def ip_reducida(request: Request) -> str:
    """IP truncada (sin último octeto) para la bitácora de seguridad."""
    ip = ip_cliente(request)
    if "." in ip:
        return ".".join(ip.split(".")[:3]) + ".x"
    if ":" in ip:
        return ":".join(ip.split(":")[:3]) + "::x"
    return ip


def politica() -> dict:
    return {
        "sync_dias": config.SYNC_DIAS,
        "retencion_dias": config.RETENCION_DIAS,
        "intervalo_gps_ms": config.INTERVALO_GPS_MS,
        "precision_max_m": config.PRECISION_MAX_M,
        "heartbeat_min": 60,
    }


@router.get("/salud")
def salud():
    """Comprobación pública de conexión (no expone datos)."""
    return {"ok": True, "servicio": "puno-en-movimiento", "version": config.VERSION, "hora": db.ahora_iso()}


@router.post("/dispositivos/registro", dependencies=[Depends(exigir_clave)])
def registrar(reg: RegistroIn, request: Request, con=Depends(con_db)):
    token = secrets.token_urlsafe(32)
    existe = con.execute("SELECT habilitado FROM dispositivos WHERE id=?", (reg.dispositivo_id,)).fetchone()
    if existe and not existe["habilitado"]:
        raise HTTPException(403, "Dispositivo deshabilitado por el equipo de investigación")
    con.execute(
        "INSERT INTO dispositivos(id, token_hash, tipo_vehiculo, modelo, version_app, android_sdk, "
        "consentimiento_version, consentimiento_fecha, registrado_en, ultimo_heartbeat) VALUES (?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET token_hash=excluded.token_hash, tipo_vehiculo=excluded.tipo_vehiculo, "
        "modelo=excluded.modelo, version_app=excluded.version_app, android_sdk=excluded.android_sdk, "
        "consentimiento_version=excluded.consentimiento_version, consentimiento_fecha=excluded.consentimiento_fecha, "
        "ultimo_heartbeat=excluded.ultimo_heartbeat",
        (reg.dispositivo_id, hash_token(token), reg.tipo_vehiculo, reg.modelo, reg.version_app, reg.android_sdk,
         reg.consentimiento_version, reg.consentimiento_fecha, db.ahora_iso(), db.ahora_iso()),
    )
    if reg.alias or reg.codigo_participante:
        con.execute(
            "INSERT INTO participantes(dispositivo_id, alias, codigo) VALUES (?,?,?) "
            "ON CONFLICT(dispositivo_id) DO UPDATE SET alias=excluded.alias, codigo=excluded.codigo",
            (reg.dispositivo_id, reg.alias, reg.codigo_participante),
        )
    con.commit()
    db.registrar(con, "registro", f"Dispositivo {reg.dispositivo_id} registrado desde {ip_reducida(request)}")
    return {"ok": True, "dispositivo_id": reg.dispositivo_id, "token": token, "politica": politica()}


@router.post("/heartbeat")
def heartbeat(hb: HeartbeatIn, dispositivo: str = Depends(exigir_dispositivo), con=Depends(con_db)):
    t = db.ahora_iso()
    con.execute(
        "UPDATE dispositivos SET ultimo_heartbeat=?, en_recorrido=?, pendientes_reportados=?, bateria=?, "
        "version_app=COALESCE(?, version_app) WHERE id=?",
        (t, int(hb.en_recorrido), hb.pendientes, hb.bateria, hb.version_app, dispositivo),
    )
    con.execute(
        "INSERT INTO heartbeats(dispositivo_id, t, en_recorrido, pendientes, bateria, version_app) VALUES (?,?,?,?,?,?)",
        (dispositivo, t, int(hb.en_recorrido), hb.pendientes, hb.bateria, hb.version_app),
    )
    con.commit()
    return {"ok": True, "hora_servidor": t, "politica": politica()}


@router.post("/recorridos")
def subir(rec: RecorridoV2, request: Request, dispositivo: str = Depends(exigir_dispositivo), con=Depends(con_db)):
    codigo, cuerpo = sincronizacion.recibir(con, rec.model_dump(), dispositivo, ip_reducida(request))
    return JSONResponse(cuerpo, status_code=codigo)


@router.post("/recorridos/lote")
def subir_lote(lote: LoteIn, request: Request, dispositivo: str = Depends(exigir_dispositivo), con=Depends(con_db)):
    resultados = []
    for rec in lote.recorridos:
        codigo, cuerpo = sincronizacion.recibir(con, rec.model_dump(), dispositivo, ip_reducida(request))
        resultados.append({"http": codigo, **cuerpo})
    return {"ok": all(r["http"] == 200 for r in resultados), "resultados": resultados}


@router.get("/recorridos/{rec_id}/verificacion")
def verificar(rec_id: str, dispositivo: str = Depends(exigir_dispositivo), con=Depends(con_db)):
    return sincronizacion.verificacion(con, rec_id, dispositivo)


@router.get("/politica")
def ver_politica(_: str = Depends(exigir_dispositivo)):
    return politica()
