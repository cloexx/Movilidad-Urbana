"""Dataset temporal para todos los visualizadores; requiere sesión de administrador."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from pathlib import Path
import tempfile
import csv as csv_lib
import zipfile
from . import trafico_temporal as t
from . import archivos_trafico as archivos
from . import simulacion, simulacion_video
from .seguridad import con_db, exigir_admin

router = APIRouter(prefix="/api/admin/trafico", tags=["Tráfico por fecha y hora"],
                   dependencies=[Depends(exigir_admin)])


def cargar(con, fuente, desde, hasta):
    try:
        d = t.obtener(con, fuente, desde, hasta)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except FileNotFoundError:
        raise HTTPException(503, "Falta el dataset Candelaria incluido con la Beta 0.3.")
    if not d["aristas"]:
        raise HTTPException(409, "No hay red vial. Carga primero el grafo OSM.")
    return d


@router.get("/dataset")
def dataset(fuente: Literal["real","candelaria"], desde: date, hasta: date, con=Depends(con_db)):
    return cargar(con, fuente, desde, hasta)


@router.get("/dataset.csv")
def csv(fuente: Literal["real","candelaria"], desde: date, hasta: date, con=Depends(con_db)):
    d = cargar(con, fuente, desde, hasta)
    return StreamingResponse(t.columnas_csv(d), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":f'attachment; filename="trafico_{fuente}_{desde}_{hasta}.csv"'})


@router.get("/dataset.json")
def json_dataset(fuente: Literal["real","candelaria"], desde: date, hasta: date, con=Depends(con_db)):
    d=cargar(con,fuente,desde,hasta)
    return JSONResponse(d,headers={"Content-Disposition":f'attachment; filename="trafico_{fuente}_{desde}_{hasta}.json"'})


@router.get("/archivos")
def listar():
    return archivos.catalogo()


@router.get("/fechas")
def fechas_recibidas(con=Depends(con_db)):
    recibido=con.execute("""SELECT substr(recibido_en,1,10) fecha,COUNT(*) total
        FROM recorridos WHERE simulado=0 GROUP BY fecha ORDER BY fecha DESC LIMIT 366""").fetchall()
    actividad=con.execute("""SELECT date(inicio/1000,'unixepoch','-5 hours') fecha,COUNT(*) total
        FROM recorridos WHERE simulado=0 GROUP BY fecha ORDER BY fecha DESC LIMIT 366""").fetchall()
    return {"recepcion":[dict(r) for r in recibido],"actividad":[dict(r) for r in actividad]}


@router.post("/guardar")
def guardar(fuente: Literal["real","candelaria"], desde: date, hasta: date, con=Depends(con_db)):
    return archivos.guardar(cargar(con,fuente,desde,hasta),f"trafico_{fuente}_{desde}_{hasta}.json",verificado=True)


@router.post("/escenario/{esc_id}/guardar")
def guardar_escenario(esc_id: int, desde: date, hasta: date, con=Depends(con_db)):
    cs=simulacion.conectar()
    try:
        d=simulacion_video.construir(cs,con,esc_id,desde,hasta)
        return archivos.guardar(d,f"simulacion_{esc_id}_{desde}_{hasta}.json",verificado=True)
    except ValueError as e:
        raise HTTPException(422,str(e)) from None
    finally:
        cs.close()


def _error(e):
    if isinstance(e,FileNotFoundError): return HTTPException(404,"Dataset no encontrado.")
    return HTTPException(422,str(e)[:500] or "Archivo inválido.")


@router.get("/archivo")
def archivo(id: str, desde: date | None = None, hasta: date | None = None, con=Depends(con_db)):
    try:
        p=archivos.resolver(id)
        if id.startswith("exporte:"):
            d=archivos.importar(p,con,desde,hasta)
            return {**d,"nombre_dataset":p.name,"archivo_id":id}
        import json
        d=json.loads(p.read_text(encoding="utf-8"))
        return archivos.recortar(d,desde,hasta)
    except (ValueError, KeyError, TypeError, OverflowError, FileNotFoundError, csv_lib.Error, zipfile.BadZipFile) as e:
        raise _error(e) from None


@router.get("/archivo/descargar")
def descargar_archivo(id: str, formato: Literal["csv","json"]="json",
                       desde: date | None = None,hasta: date | None = None,con=Depends(con_db)):
    d=archivo(id,desde,hasta,con)
    nombre="dataset_video_"+d["dias"][0]["fecha"]+"_"+d["dias"][-1]["fecha"]
    headers={"Content-Disposition":f'attachment; filename="{nombre}.{formato}"'}
    if formato=="csv": return StreamingResponse(t.columnas_csv(d),media_type="text/csv; charset=utf-8",headers=headers)
    return JSONResponse(d,headers=headers)


@router.post("/importar")
async def importar(request: Request, nombre: str, desde: date | None = None, hasta: date | None = None, con=Depends(con_db)):
    nombre=archivos.titulo(nombre)
    sufijo=Path(nombre).suffix.lower()
    if sufijo not in (".csv",".json",".xlsx"): raise HTTPException(422,"Sube un archivo de observaciones CSV, JSON o Excel XLSX.")
    temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=archivos.carpeta(),suffix=sufijo,delete=False) as f:
            temp=Path(f.name); total=0
            async for chunk in request.stream():
                total+=len(chunk)
                if total>archivos.MAX_BYTES: raise HTTPException(413,"El archivo supera 100 MB.")
                f.write(chunk)
        d=await run_in_threadpool(archivos.importar,temp,con,desde,hasta)
        meta=await run_in_threadpool(archivos.guardar,d,nombre)
        return meta
    except (ValueError,KeyError,TypeError,OverflowError,FileNotFoundError,UnicodeError,csv_lib.Error,zipfile.BadZipFile) as e:
        raise _error(e) from None
    finally:
        if temp: temp.unlink(missing_ok=True)
