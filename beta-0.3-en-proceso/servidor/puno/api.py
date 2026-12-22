"""API de movilidad urbana de Puno (versión 2).

* ``/api/v1/...``           app Android (registro, heartbeat, recorridos)
* ``/api/v1/integracion``    socios externos
* ``/api/admin/...``         panel administrativo (sesión)
* ``/api/...``               endpoints de la versión 1 (compatibilidad)
* ``/panel/``                panel administrativo nuevo
* ``/visualizador/``         panel clásico original (tres mapas)
"""

import logging
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import config, db, exportar, pipeline, rutas_admin, rutas_integracion, rutas_movil, seguridad
from . import rutas_trafico
from .modelos import RecorridoIn
from .seguridad import con_db, exigir_admin, exigir_clave

log = logging.getLogger("puno.api")

app = FastAPI(
    title="Puno en movimiento – Plataforma de recolección y análisis de movilidad urbana",
    version=config.VERSION,
    docs_url=None, redoc_url=None, openapi_url="/api/openapi.json",
)

MAX_CUERPO = 40 * 1024 * 1024


@app.middleware("http")
async def seguridad_http(request: Request, call_next):
    largo = request.headers.get("content-length")
    limite = 100 * 1024 * 1024 if request.url.path == "/api/admin/trafico/importar" else MAX_CUERPO
    if largo and largo.isdigit() and int(largo) > limite:
        return JSONResponse({"detail": "Cuerpo demasiado grande"}, status_code=413)
    ruta = request.url.path
    remoto = not seguridad.es_local(request)
    if config.PANEL_SOLO_LOCAL and remoto and (
        ruta.startswith(("/panel", "/visualizador", "/api/admin", "/api/docs", "/api/openapi"))
        or (ruta.startswith("/api/") and not ruta.startswith("/api/v1") and request.method == "GET")
    ):
        return JSONResponse({"detail": "El panel solo está disponible desde la laptop del servidor."}, status_code=403)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    if ruta.startswith(("/panel", "/visualizador")):
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; "
            "style-src 'self' 'unsafe-inline'; media-src 'self' blob:; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
    return resp


app.include_router(rutas_movil.router)
app.include_router(rutas_integracion.router)
app.include_router(rutas_admin.publico)
app.include_router(rutas_admin.router)
app.include_router(rutas_trafico.router)


@app.get("/api/docs", include_in_schema=False)
def documentacion(_: str = Depends(exigir_admin)):
    return get_swagger_ui_html(openapi_url="/api/openapi.json", title="API – Puno en movimiento")


# ==========================================================
# VERSIÓN 1 (compatibilidad con la app y el visualizador originales)
# ==========================================================


@app.post("/api/recorridos", dependencies=[Depends(exigir_clave)], tags=["v1 (compatibilidad)"])
def recibir_recorrido(rec: RecorridoIn, request: Request, con=Depends(con_db)):
    datos = rec.model_dump()
    if datos.get("simulado") and not config.PERMITIR_SIMULADOS:
        raise HTTPException(422, "La base real no acepta recorridos simulados")
    nuevo = db.guardar_recorrido(con, datos, origen="app_v1")
    con.execute("INSERT INTO envios(t, dispositivo_id, recorrido_id, resultado, n_puntos, ip) VALUES (?,?,?,?,?,?)",
                (db.ahora_iso(), rec.dispositivo, rec.id, "nuevo" if nuevo else "duplicado", len(rec.puntos),
                 rutas_movil.ip_reducida(request)))
    con.commit()
    return {"ok": True, "id": rec.id, "duplicado": not nuevo, "puntos": len(rec.puntos)}


def _clave_o_admin(request: Request, con=Depends(con_db)):
    if seguridad.comparar(request.headers.get("x-api-key", ""), config.API_KEY):
        return
    exigir_admin(request, con)


@app.post("/api/procesar", dependencies=[Depends(_clave_o_admin)], tags=["v1 (compatibilidad)"])
def procesar(todo: bool = False, con=Depends(con_db)):
    return pipeline.ejecutar(con, todo=todo)


@app.get("/api/resumen", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def resumen(con=Depends(con_db)):
    def q(sql):
        return con.execute(sql).fetchone()[0]
    return {
        "calles_total": q("SELECT COUNT(*) FROM aristas"),
        "calles_observadas": q("SELECT COUNT(DISTINCT edge_id) FROM observaciones"),
        "recorridos": q("SELECT COUNT(*) FROM recorridos"),
        "recorridos_simulados": q("SELECT COUNT(*) FROM recorridos WHERE simulado=1"),
        "pendientes": q("SELECT COUNT(*) FROM recorridos WHERE procesado=0 AND excluido=0"),
        "puntos": q("SELECT COUNT(*) FROM puntos"),
        "observaciones": q("SELECT COUNT(*) FROM observaciones"),
        "velocidad_promedio": q("SELECT ROUND(AVG(velocidad_kmh),1) FROM observaciones"),
        "anomalias": q("SELECT COUNT(*) FROM anomalias"),
    }


@app.get("/api/recorridos", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def listar_recorridos(con=Depends(con_db)):
    return [dict(r) for r in con.execute(
        "SELECT id, dispositivo, inicio, fin, n_puntos, simulado, procesado, recibido_en FROM recorridos ORDER BY inicio DESC")]


@app.get("/api/recorridos/{rec_id}/geojson", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def recorrido_geojson(rec_id: str, con=Depends(con_db)):
    pts = con.execute("SELECT lon, lat FROM puntos WHERE recorrido_id=? AND valido=1 ORDER BY timestamp", (rec_id,)).fetchall()
    if not pts:
        raise HTTPException(404, "Recorrido sin puntos validos")
    if len(pts) < 2:
        raise HTTPException(422, "Se necesitan dos puntos para representar una linea")
    return {"type": "Feature", "properties": {"id": rec_id},
            "geometry": {"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in pts]}}


@app.get("/api/calles", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def calles(dia: Optional[int] = Query(None, ge=0, le=6), hora: Optional[int] = Query(None, ge=0, le=23), con=Depends(con_db)):
    return exportar.geojson_calles(con, dia=dia, hora=hora)


def detalle_calle(edge_id: str, con):
    a = con.execute("SELECT edge_id, u, v, nombre, tipo, longitud_m FROM aristas WHERE edge_id=?", (edge_id,)).fetchone()
    if not a:
        raise HTTPException(404, "Calle no encontrada")
    ref = con.execute("SELECT vel_ref, n, metodo FROM referencias WHERE edge_id=?", (edge_id,)).fetchone()
    perfil = [dict(r) for r in con.execute(
        "SELECT dia_semana, hora, n, ROUND(vel_media,1) vel_media, ROUND(vel_desv,1) vel_desv, "
        "ROUND(tiempo_medio_s) tiempo_medio_s FROM perfiles WHERE edge_id=? ORDER BY dia_semana, hora", (edge_id,))]
    anom = [dict(r) for r in con.execute(
        "SELECT t, vel_obs, vel_hist, variacion_pct, z, simulado FROM anomalias WHERE edge_id=? ORDER BY t DESC", (edge_id,))]
    n_obs = con.execute("SELECT COUNT(*), ROUND(AVG(velocidad_kmh),1) FROM observaciones WHERE edge_id=?", (edge_id,)).fetchone()
    return {**dict(a), "referencia": dict(ref) if ref else None, "perfil": perfil, "anomalias": anom,
            "n_obs": n_obs[0], "vel_media": n_obs[1]}


@app.get("/api/calles/{edge_id}", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def calle(edge_id: str, con=Depends(con_db)):
    return detalle_calle(edge_id, con)


@app.get("/api/anomalias", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def listar_anomalias(con=Depends(con_db)):
    return [dict(r) for r in con.execute(
        "SELECT an.*, a.nombre FROM anomalias an JOIN aristas a USING(edge_id) ORDER BY t DESC")]


@app.get("/api/exportar/{nombre}", dependencies=[Depends(exigir_admin)], tags=["v1 (compatibilidad)"])
def descargar(nombre: str, con=Depends(con_db)):
    disponibles = exportar.exportar(con)
    if nombre not in disponibles:
        raise HTTPException(404, f"Disponibles: {disponibles}")
    return FileResponse(config.EXPORTES / nombre, filename=nombre)


# ==========================================================
# PANELES WEB
# ==========================================================


@app.get("/", include_in_schema=False)
def inicio():
    if config.PANEL.exists():
        return RedirectResponse("/panel/")
    return RedirectResponse("/api/v1/salud")


if config.PANEL.exists():
    app.mount("/panel", StaticFiles(directory=config.PANEL, html=True), name="panel")

if config.VISUALIZADOR.exists():
    app.mount("/visualizador", StaticFiles(directory=config.VISUALIZADOR, html=True), name="visualizador")
