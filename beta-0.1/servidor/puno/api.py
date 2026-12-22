"""API de movilidad urbana de Puno."""

from typing import Optional
from importlib.util import find_spec

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, db


app = FastAPI(
    title="Movilidad urbana de Puno",
    version="0.1"
)


# ==========================================================
# MODELOS DE DATOS
# ==========================================================

class PuntoIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    altitud: Optional[float] = None
    velocidad: Optional[float] = None
    precision_gps: Optional[float] = None
    rumbo: Optional[float] = None
    timestamp: int


class RecorridoIn(BaseModel):
    id: str = Field(min_length=8, max_length=64)
    dispositivo: Optional[str] = None
    inicio: int
    fin: Optional[int] = None
    simulado: bool = False
    puntos: list[PuntoIn] = Field(min_length=1)


# ==========================================================
# CONEXIÓN Y SEGURIDAD
# ==========================================================

def con_db():
    con = db.conectar()

    try:
        yield con
    finally:
        con.close()


def exigir_clave(x_api_key: str = Header(default="")):

    if x_api_key != config.API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Clave X-API-Key incorrecta"
        )


# ==========================================================
# RECEPCIÓN DE RECORRIDOS
# ==========================================================

@app.post(
    "/api/recorridos",
    dependencies=[Depends(exigir_clave)]
)
def recibir_recorrido(rec: RecorridoIn, con=Depends(con_db)):

    nuevo = db.guardar_recorrido(con, rec.model_dump())

    return {
        "ok": True,
        "id": rec.id,
        "duplicado": not nuevo,
        "puntos": len(rec.puntos)
    }


# ==========================================================
# PROCESAMIENTO
# ==========================================================

@app.post(
    "/api/procesar",
    dependencies=[Depends(exigir_clave)]
)
def procesar(todo: bool = False, con=Depends(con_db)):

    if find_spec("puno.pipeline") is None:
        raise HTTPException(
            status_code=503,
            detail="Modulo pipeline aun no implementado"
        )

    from . import pipeline

    return pipeline.ejecutar(con, todo=todo)


# ==========================================================
# RESUMEN GENERAL
# ==========================================================

@app.get("/api/resumen")
def resumen(con=Depends(con_db)):

    def q(sql):
        return con.execute(sql).fetchone()[0]

    return {
        "calles_total": q(
            "SELECT COUNT(*) FROM aristas"
        ),
        "calles_observadas": q(
            "SELECT COUNT(DISTINCT edge_id) FROM observaciones"
        ),
        "recorridos": q(
            "SELECT COUNT(*) FROM recorridos"
        ),
        "recorridos_simulados": q(
            "SELECT COUNT(*) FROM recorridos WHERE simulado=1"
        ),
        "pendientes": q(
            "SELECT COUNT(*) FROM recorridos WHERE procesado=0"
        ),
        "puntos": q(
            "SELECT COUNT(*) FROM puntos"
        ),
        "observaciones": q(
            "SELECT COUNT(*) FROM observaciones"
        ),
        "velocidad_promedio": q(
            "SELECT ROUND(AVG(velocidad_kmh),1) FROM observaciones"
        ),
        "anomalias": q(
            "SELECT COUNT(*) FROM anomalias"
        )
    }


# ==========================================================
# CONSULTA DE RECORRIDOS
# ==========================================================

@app.get("/api/recorridos")
def listar_recorridos(con=Depends(con_db)):

    return [
        dict(r)
        for r in con.execute(
            "SELECT id, dispositivo, inicio, fin, n_puntos, "
            "simulado, procesado, recibido_en "
            "FROM recorridos ORDER BY inicio DESC"
        )
    ]


@app.get("/api/recorridos/{rec_id}/geojson")
def recorrido_geojson(rec_id: str, con=Depends(con_db)):

    pts = con.execute(
        "SELECT lon, lat FROM puntos "
        "WHERE recorrido_id=? AND valido=1 "
        "ORDER BY timestamp",
        (rec_id,)
    ).fetchall()

    if not pts:
        raise HTTPException(
            status_code=404,
            detail="Recorrido sin puntos validos"
        )

    if len(pts) < 2:
        raise HTTPException(
            status_code=422,
            detail="Se necesitan dos puntos para representar una linea"
        )

    return {
        "type": "Feature",
        "properties": {
            "id": rec_id
        },
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [p["lon"], p["lat"]]
                for p in pts
            ]
        }
    }


# ==========================================================
# CONSULTA DE CALLES
# ==========================================================

@app.get("/api/calles")
def calles(
    dia: Optional[int] = None,
    hora: Optional[int] = None,
    con=Depends(con_db)
):

    if find_spec("puno.exportar") is None:
        raise HTTPException(
            status_code=503,
            detail="Modulo exportar aun no implementado"
        )

    from . import exportar

    return exportar.geojson_calles(
        con,
        dia=dia,
        hora=hora
    )


@app.get("/api/calles/{edge_id}")
def calle(edge_id: str, con=Depends(con_db)):

    a = con.execute(
        "SELECT edge_id, nombre, tipo, longitud_m "
        "FROM aristas WHERE edge_id=?",
        (edge_id,)
    ).fetchone()

    if not a:
        raise HTTPException(
            status_code=404,
            detail="Calle no encontrada"
        )

    ref = con.execute(
        "SELECT vel_ref, n, metodo "
        "FROM referencias WHERE edge_id=?",
        (edge_id,)
    ).fetchone()

    perfil = [
        dict(r)
        for r in con.execute(
            "SELECT dia_semana, hora, n, "
            "ROUND(vel_media,1) vel_media, "
            "ROUND(vel_desv,1) vel_desv, "
            "ROUND(tiempo_medio_s) tiempo_medio_s "
            "FROM perfiles WHERE edge_id=? "
            "ORDER BY dia_semana, hora",
            (edge_id,)
        )
    ]

    anom = [
        dict(r)
        for r in con.execute(
            "SELECT t, vel_obs, vel_hist, "
            "variacion_pct, z, simulado "
            "FROM anomalias WHERE edge_id=? "
            "ORDER BY t DESC",
            (edge_id,)
        )
    ]

    return {
        **dict(a),
        "referencia": dict(ref) if ref else None,
        "perfil": perfil,
        "anomalias": anom
    }


# ==========================================================
# CONSULTA DE ANOMALÍAS
# ==========================================================

@app.get("/api/anomalias")
def listar_anomalias(con=Depends(con_db)):

    return [
        dict(r)
        for r in con.execute(
            "SELECT an.*, a.nombre "
            "FROM anomalias an "
            "JOIN aristas a USING(edge_id) "
            "ORDER BY t DESC"
        )
    ]


# ==========================================================
# EXPORTACIÓN DE DATASETS
# ==========================================================

@app.get("/api/exportar/{nombre}")
def descargar(nombre: str, con=Depends(con_db)):

    if find_spec("puno.exportar") is None:
        raise HTTPException(
            status_code=503,
            detail="Modulo exportar aun no implementado"
        )

    from . import exportar

    disponibles = exportar.exportar(con)

    if nombre not in disponibles:
        raise HTTPException(
            status_code=404,
            detail=f"Disponibles: {disponibles}"
        )

    return FileResponse(
        config.EXPORTES / nombre,
        filename=nombre
    )


# ==========================================================
# VISUALIZADOR WEB
# ==========================================================

@app.get("/")
def inicio():

    if config.VISUALIZADOR.exists():
        return RedirectResponse("/panel/")

    return RedirectResponse("/docs")


if config.VISUALIZADOR.exists():

    app.mount(
        "/panel",
        StaticFiles(
            directory=config.VISUALIZADOR,
            html=True
        ),
        name="panel"
    )