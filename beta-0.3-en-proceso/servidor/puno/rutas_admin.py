"""Endpoints del panel administrativo (requieren sesión de administrador)."""

import json
import secrets
import threading
from datetime import date
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, StreamingResponse

from . import (config, datasets, db, estadisticas, exportar, nodos, pipeline,
               respaldos, seguridad, simulacion)
from .modelos import DispositivoUpd, FuenteIn, LoginIn, RevisionIn
from .seguridad import con_db, exigir_admin

publico = APIRouter(prefix="/api/admin", tags=["panel: sesión"])
router = APIRouter(prefix="/api/admin", tags=["panel"], dependencies=[Depends(exigir_admin)])

MEDIA = {
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
    "geojson": "application/geo+json",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "zip": "application/zip",
}

# ==========================================================
# SESIÓN
# ==========================================================


@publico.post("/login")
def login(datos: LoginIn, request: Request, response: Response, con=Depends(con_db)):
    if config.PANEL_SOLO_LOCAL and not seguridad.es_local(request):
        raise HTTPException(403, "El panel solo está disponible desde la laptop del servidor.")
    if not seguridad.admin_configurado():
        raise HTTPException(503, "Falta configurar la clave de administrador (configurar.bat).")
    ip = seguridad.ip_cliente(request)
    seguridad.verificar_bloqueo(ip)
    if not seguridad.credenciales_admin_validas(datos.usuario, datos.clave):
        seguridad.anotar_fallo(ip)
        db.registrar(con, "seguridad", f"Inicio de sesión fallido para '{datos.usuario[:30]}'")
        raise HTTPException(401, "Usuario o clave incorrectos")
    seguridad.limpiar_fallos(ip)
    token = seguridad.crear_sesion(con, datos.usuario)
    https = request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https"
    response.set_cookie(seguridad.COOKIE, token, httponly=True, samesite="strict", secure=https,
                        max_age=config.SESION_HORAS * 3600, path="/")
    db.registrar(con, "seguridad", f"Sesión iniciada por {datos.usuario}")
    return {"ok": True, "usuario": datos.usuario}


@publico.post("/logout")
def logout(request: Request, response: Response, con=Depends(con_db)):
    token = request.cookies.get(seguridad.COOKIE)
    if token:
        seguridad.cerrar_sesion(con, token)
    response.delete_cookie(seguridad.COOKIE, path="/")
    return {"ok": True}


@router.get("/sesion")
def sesion(usuario: str = Depends(exigir_admin)):
    return {"usuario": usuario, "version": config.VERSION}


# ==========================================================
# DASHBOARD Y ESTADÍSTICAS
# ==========================================================


@router.get("/dashboard")
def dashboard(con=Depends(con_db)):
    return {**estadisticas.dashboard(con), "series": estadisticas.series(con)}


@router.get("/estadisticas")
def ver_estadisticas(con=Depends(con_db)):
    return estadisticas.estadisticas(con)


# ==========================================================
# DISPOSITIVOS
# ==========================================================


@router.get("/dispositivos")
def dispositivos(con=Depends(con_db)):
    activo = estadisticas._iso_hace(horas=config.ACTIVO_HORAS)
    filas = con.execute(
        "SELECT d.id, d.tipo_vehiculo, d.modelo, d.version_app, d.android_sdk, d.registrado_en, d.ultimo_heartbeat, "
        "d.ultimo_envio, d.en_recorrido, d.pendientes_reportados, d.bateria, d.habilitado, d.origen, "
        "p.alias, p.codigo, (SELECT COUNT(*) FROM recorridos r WHERE r.dispositivo=d.id) recorridos, "
        "(SELECT COALESCE(SUM(n_puntos),0) FROM recorridos r WHERE r.dispositivo=d.id) puntos "
        "FROM dispositivos d LEFT JOIN participantes p ON p.dispositivo_id=d.id ORDER BY d.ultimo_heartbeat DESC"
    ).fetchall()
    out = []
    for f in filas:
        d = dict(f)
        d["estado"] = "deshabilitado" if not f["habilitado"] else (
            "activo" if f["ultimo_heartbeat"] and f["ultimo_heartbeat"] >= activo else "inactivo")
        out.append(d)
    # Dispositivos de la versión 1 (sin registro): aparecen por sus recorridos.
    antiguos = con.execute(
        "SELECT dispositivo id, COUNT(*) recorridos, SUM(n_puntos) puntos, MAX(recibido_en) ultimo_envio "
        "FROM recorridos WHERE dispositivo IS NOT NULL AND dispositivo NOT IN (SELECT id FROM dispositivos) "
        "AND simulado=0 GROUP BY dispositivo").fetchall()
    for a in antiguos:
        out.append({**dict(a), "estado": "sin_registro", "origen": "app_v1", "habilitado": 1})
    return out


@router.patch("/dispositivos/{disp_id}")
def actualizar_dispositivo(disp_id: str, datos: DispositivoUpd, con=Depends(con_db)):
    if not con.execute("SELECT 1 FROM dispositivos WHERE id=?", (disp_id,)).fetchone():
        raise HTTPException(404, "Dispositivo no encontrado")
    if datos.habilitado is not None:
        con.execute("UPDATE dispositivos SET habilitado=? WHERE id=?", (int(datos.habilitado), disp_id))
    if datos.alias is not None or datos.nota is not None:
        con.execute("INSERT INTO participantes(dispositivo_id, alias, nota) VALUES (?,?,?) ON CONFLICT(dispositivo_id) "
                    "DO UPDATE SET alias=COALESCE(excluded.alias, alias), nota=COALESCE(excluded.nota, nota)",
                    (disp_id, datos.alias, datos.nota))
    con.commit()
    db.registrar(con, "dispositivo", f"Dispositivo {disp_id} actualizado")
    return {"ok": True}


@router.get("/dispositivos/{disp_id}/heartbeats")
def heartbeats(disp_id: str, con=Depends(con_db)):
    return [dict(r) for r in con.execute(
        "SELECT t, en_recorrido, pendientes, bateria, version_app FROM heartbeats WHERE dispositivo_id=? "
        "ORDER BY id DESC LIMIT 200", (disp_id,))]


@router.get("/envios")
def envios(limite: int = 200, con=Depends(con_db)):
    return [dict(r) for r in con.execute(
        "SELECT t, dispositivo_id, recorrido_id, resultado, n_puntos, detalle FROM envios ORDER BY id DESC LIMIT ?",
        (min(limite, 2000),))]


# ==========================================================
# RECORRIDOS
# ==========================================================


@router.get("/recorridos")
def recorridos(dispositivo: Optional[str] = None, desde: Optional[str] = None, hasta: Optional[str] = None,
               pagina: int = 1, limite: int = 100, con=Depends(con_db)):
    f = {"dispositivo": dispositivo, "desde": desde, "hasta": hasta}
    res = datasets.consultar(con, "recorridos", f, limite=limite, pagina=pagina, orden="inicio_local", desc=True)
    # Observaciones generadas por cada recorrido.
    ids = [r[0] for r in res["filas"]]
    obs = {}
    if ids:
        obs = {r[0]: r[1] for r in con.execute(
            f"SELECT recorrido_id, COUNT(*) FROM observaciones WHERE recorrido_id IN ({','.join('?'*len(ids))}) GROUP BY 1", ids)}
    res["columnas"].append("observaciones")
    for r in res["filas"]:
        r.append(obs.get(r[0], 0))
    return res


@router.get("/recorridos/{rec_id}")
def recorrido(rec_id: str, con=Depends(con_db)):
    r = con.execute("SELECT * FROM recorridos WHERE id=?", (rec_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Recorrido no encontrado")
    pts = con.execute("SELECT lat, lon, velocidad, precision_gps, timestamp, valido FROM puntos WHERE recorrido_id=? "
                      "ORDER BY timestamp", (rec_id,)).fetchall()
    obs = [dict(o) for o in con.execute(
        "SELECT o.edge_id, a.nombre, o.velocidad_kmh, o.n_puntos, o.t_inicio FROM observaciones o JOIN aristas a USING(edge_id) "
        "WHERE recorrido_id=? ORDER BY t_inicio", (rec_id,))]
    return {"recorrido": dict(r), "puntos": [dict(p) for p in pts], "observaciones": obs}


@router.post("/recorridos/{rec_id}/excluir")
def excluir(rec_id: str, excluido: bool = True, con=Depends(con_db)):
    """Excluye (sin borrar) un recorrido del análisis; los puntos crudos se conservan."""
    if not con.execute("SELECT 1 FROM recorridos WHERE id=?", (rec_id,)).fetchone():
        raise HTTPException(404, "Recorrido no encontrado")
    con.execute("UPDATE recorridos SET excluido=?, procesado=0 WHERE id=?", (int(excluido), rec_id))
    if excluido:
        con.execute("DELETE FROM observaciones WHERE recorrido_id=?", (rec_id,))
    con.commit()
    db.registrar(con, "recorrido", f"Recorrido {rec_id} {'excluido' if excluido else 'reincorporado'}")
    return {"ok": True}


# ==========================================================
# MAPAS: CALLES, NODOS, GRAFO
# ==========================================================


@router.get("/calles")
def calles(dia: Optional[int] = Query(None, ge=0, le=6), hora: Optional[int] = Query(None, ge=0, le=23), con=Depends(con_db)):
    return exportar.geojson_calles(con, dia=dia, hora=hora)


@router.get("/calles/{edge_id}")
def calle(edge_id: str, con=Depends(con_db)):
    from .api import detalle_calle
    return detalle_calle(edge_id, con)


@router.get("/nodos")
def ver_nodos(bbox: Optional[str] = None, intersecciones: bool = False, con=Depends(con_db)):
    caja = tuple(float(x) for x in bbox.split(",")) if bbox else None
    if caja and len(caja) != 4:
        raise HTTPException(422, "bbox = oeste,sur,este,norte")
    return nodos.nodos_geojson(con, caja, intersecciones)


@router.get("/nodos/{node_id}")
def ver_nodo(node_id: int, con=Depends(con_db)):
    d = nodos.detalle_nodo(con, node_id)
    if not d:
        raise HTTPException(404, "Nodo no encontrado")
    return d


@router.get("/grafo/estadisticas")
def grafo_estadisticas(con=Depends(con_db)):
    return nodos.estadisticas_grafo(con)


@router.get("/grafo/aristas")
def grafo_aristas(con=Depends(con_db)):
    """Geometría compacta de todas las aristas (para el simulador y la ruta)."""
    from shapely import wkt
    out = {}
    for a in con.execute("SELECT edge_id, nombre, tipo, longitud_m, geometria FROM aristas"):
        coords = [[round(x, 6), round(y, 6)] for x, y in wkt.loads(a["geometria"]).coords]
        out[a["edge_id"]] = {"n": a["nombre"], "t": (a["tipo"] or "").split(" / ")[0], "l": round(a["longitud_m"], 1), "c": coords}
    return out


@router.get("/grafo/ruta")
def ruta(origen: int, destino: int, dia: Optional[int] = None, hora: Optional[int] = None, con=Depends(con_db)):
    rapida = nodos.dijkstra(con, origen, destino, "tiempo", dia, hora)
    corta = nodos.dijkstra(con, origen, destino, "distancia", dia, hora)
    if not rapida:
        raise HTTPException(404, "No existe ruta entre esos nodos")
    return {"menor_tiempo": rapida, "menor_distancia": corta}


@router.get("/grafo/crecimiento")
def crecimiento(modo: str = Query("bfs", pattern="^(bfs|observaciones)$"), inicio: Optional[int] = None,
                limite: int = Query(6000, ge=10, le=20000), con=Depends(con_db)):
    return nodos.secuencia_crecimiento(con, modo, inicio, limite)


@router.post("/grafo/derivar-nodos")
def derivar(con=Depends(con_db)):
    return {"nodos": nodos.derivar_nodos(con)}


# ==========================================================
# ANOMALÍAS
# ==========================================================


@router.get("/anomalias")
def anomalias(con=Depends(con_db)):
    return [dict(r) for r in con.execute(
        "SELECT an.*, a.nombre, a.tipo, COALESCE(rv.estado, an.estado) estado_revision, rv.nota "
        "FROM anomalias an JOIN aristas a USING(edge_id) LEFT JOIN revision_anomalias rv ON rv.observacion_id=an.observacion_id "
        "ORDER BY an.t DESC")]


@router.post("/anomalias/{obs_id}/revision")
def revisar(obs_id: int, datos: RevisionIn, con=Depends(con_db)):
    con.execute("INSERT INTO revision_anomalias VALUES (?,?,?,?) ON CONFLICT(observacion_id) DO UPDATE SET "
                "estado=excluded.estado, nota=excluded.nota, revisado_en=excluded.revisado_en",
                (obs_id, datos.estado, datos.nota, db.ahora_iso()))
    con.commit()
    return {"ok": True}


# ==========================================================
# PROCESAMIENTO
# ==========================================================


@router.post("/procesar")
def procesar(todo: bool = False, con=Depends(con_db)):
    if pipeline.CANDADO.locked():
        raise HTTPException(409, "Ya hay un procesamiento en curso")
    return pipeline.ejecutar(con, todo=todo)


# ==========================================================
# DATASETS
# ==========================================================


def _filtros(desde, hasta, recorrido, dispositivo, calle, vel_min, vel_max, hora, dia, simulados="1", base_fecha="actividad"):
    return {k: v for k, v in dict(desde=desde, hasta=hasta, recorrido=recorrido, dispositivo=dispositivo, calle=calle,
                                   vel_min=vel_min, vel_max=vel_max, hora=hora, dia=dia, simulados=simulados, base_fecha=base_fecha).items()
            if v not in (None, "")}


@router.get("/datasets")
def catalogo():
    return [{"tipo": k, "titulo": v["titulo"], "geojson": bool(v.get("geo")), "sensible": bool(v.get("sensible")),
               "filtros": [f for f in ("t", "recorrido", "dispositivo", "calle", "vel", "hora", "dia") if v.get(f)],
               "recepcion": k in ("observaciones","puntos","recorridos","velocidades_calle")}
            for k, v in datasets.DATASETS.items()]


@router.get("/datasets/{tipo}")
def consultar(tipo: str, desde: Optional[str] = None, hasta: Optional[str] = None, recorrido: Optional[str] = None,
              dispositivo: Optional[str] = None, calle: Optional[str] = None, vel_min: Optional[float] = None,
              vel_max: Optional[float] = None, hora: Optional[int] = None, dia: Optional[int] = None,
              pagina: int = 1, limite: int = 100, orden: Optional[str] = None, desc: bool = False, base_fecha: str = "actividad", con=Depends(con_db)):
    if tipo not in datasets.DATASETS:
        raise HTTPException(404, "Dataset desconocido")
    try:
        return datasets.consultar(con, tipo, _filtros(desde, hasta, recorrido, dispositivo, calle, vel_min, vel_max, hora, dia, base_fecha=base_fecha),
                                  limite, pagina, orden, desc)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("/exportar/{tipo}.{formato}")
def exportar_dataset(tipo: str, formato: str, desde: Optional[str] = None, hasta: Optional[str] = None,
                     recorrido: Optional[str] = None, dispositivo: Optional[str] = None, calle: Optional[str] = None,
                     vel_min: Optional[float] = None, vel_max: Optional[float] = None, hora: Optional[int] = None,
                     dia: Optional[int] = None, anonimo: bool = False, simulados: str = "1", base_fecha: str = "actividad", con=Depends(con_db)):
    if tipo not in datasets.DATASETS:
        raise HTTPException(404, "Dataset desconocido")
    if formato not in ("csv", "xlsx", "json", "geojson"):
        raise HTTPException(422, "Formato: csv, xlsx, json o geojson")
        f = _filtros(desde, hasta, recorrido, dispositivo, calle, vel_min, vel_max, hora, dia, simulados, base_fecha)
    try:
        ruta, datos, n = datasets.exportar(con, tipo, formato, f, anonimo)
    except ValueError as e:
        raise HTTPException(422, str(e))
    db.registrar(con, "exportacion", f"{ruta.name} ({n} registros)")
    return Response(datos, media_type=MEDIA[formato], headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(ruta.name)}", "X-Registros": str(n)})


@router.post("/paquete")
def paquete(desde: str, hasta: str, con=Depends(con_db)):
    try:
        date.fromisoformat(desde); date.fromisoformat(hasta)
    except ValueError:
        raise HTTPException(422, "Fechas en formato AAAA-MM-DD")
    ruta = datasets.paquete_periodo(con, desde, hasta)
    db.registrar(con, "exportacion", f"Paquete de periodo {ruta.name}")
    return {"ok": True, "archivo": "periodos/" + ruta.name, "bytes": ruta.stat().st_size}


@router.get("/exportes")
def exportes():
    return datasets.listar_exportes()


@router.get("/exportes/descargar")
def descargar_exporte(ruta: str):
    base = config.EXPORTES.resolve()
    p = (base / ruta).resolve()
    if base not in p.parents or not p.is_file():
        raise HTTPException(404, "Archivo no encontrado")
    return FileResponse(p, filename=p.name)


# ==========================================================
# SIMULADOR (base separada)
# ==========================================================

_sim_estado = {}


@router.get("/simulador/plantillas")
def plantillas():
    return {"eventos": simulacion.PLANTILLAS_EVENTOS, "parametros": simulacion.PARAMETROS_DEFECTO,
            "horarios": {k: v for k, v in simulacion.HORARIOS.items()}, "aviso": simulacion.AVISO}


@router.get("/simulador/escenarios")
def escenarios():
    con = simulacion.conectar()
    try:
        return [{**dict(r), "parametros": json.loads(r["parametros"]), "resumen": json.loads(r["resumen"]) if r["resumen"] else None,
                 "progreso": _sim_estado.get(r["id"])}
                for r in con.execute("SELECT * FROM escenarios ORDER BY id DESC")]
    finally:
        con.close()


@router.post("/simulador/escenarios")
def guardar_escenario(parametros: dict = Body(...), escenario_id: Optional[int] = None):
    con = simulacion.conectar()
    try:
        return {"id": simulacion.guardar(con, parametros, escenario_id)}
    except (ValueError, TypeError) as e:
        raise HTTPException(422, str(e))
    finally:
        con.close()


@router.delete("/simulador/escenarios/{esc_id}")
def borrar_escenario(esc_id: int):
    con = simulacion.conectar()
    try:
        for t in ("sim_obs", "sim_diario"):
            con.execute(f"DELETE FROM {t} WHERE escenario_id=?", (esc_id,))
        con.execute("DELETE FROM escenarios WHERE id=?", (esc_id,))
        con.commit()
        return {"ok": True}
    finally:
        con.close()


@router.post("/simulador/escenarios/{esc_id}/ejecutar")
def ejecutar_escenario(esc_id: int, esperar: bool = False):
    if _sim_estado.get(esc_id, {}).get("estado") == "ejecutando":
        raise HTTPException(409, "El escenario ya se está ejecutando")

    def tarea():
        cs, cr = simulacion.conectar(), db.conectar()
        _sim_estado[esc_id] = {"estado": "ejecutando", "dia": 0, "dias": None}
        try:
            res = simulacion.ejecutar(cs, cr, esc_id, lambda i, n: _sim_estado[esc_id].update(dia=i, dias=n))
            _sim_estado[esc_id] = {"estado": "ejecutado", "resumen": res}
        except Exception as e:  # noqa: BLE001 - se informa al panel
            _sim_estado[esc_id] = {"estado": "error", "error": str(e)}
        finally:
            cs.close(); cr.close()

    if esperar:
        tarea()
        return _sim_estado[esc_id]
    threading.Thread(target=tarea, daemon=True).start()
    return {"ok": True, "estado": "ejecutando"}


@router.get("/simulador/escenarios/{esc_id}/linea")
def linea(esc_id: int):
    con = simulacion.conectar()
    try:
        return {"aviso": simulacion.AVISO, "progreso": _sim_estado.get(esc_id), "dias": simulacion.linea_tiempo(con, esc_id)}
    finally:
        con.close()


@router.get("/simulador/escenarios/{esc_id}/dia/{dia}")
def dia_simulado(esc_id: int, dia: int, hora: Optional[int] = None, ventana: int = 30, con=Depends(con_db)):
    cs = simulacion.conectar()
    try:
        return simulacion.estado_dia(cs, con, esc_id, dia, hora, ventana)
    finally:
        cs.close()


@router.get("/simulador/escenarios/{esc_id}/crecimiento")
def crecimiento_simulado(esc_id: int, limite: int = Query(8000, ge=10, le=20000), con=Depends(con_db)):
    """Orden en que el escenario simulado cubre las aristas (para el generador)."""
    cs = simulacion.conectar()
    try:
        orden = cs.execute("SELECT edge_id, MIN(dia) d FROM sim_obs WHERE escenario_id=? GROUP BY edge_id ORDER BY d LIMIT ?",
                           (esc_id, limite)).fetchall()
    finally:
        cs.close()
    uv = {r["edge_id"]: (r["u"], r["v"]) for r in con.execute("SELECT edge_id, u, v FROM aristas")}
    pos = nodos._proyectar(con)
    pasos = [{"e": r["edge_id"], "u": uv[r["edge_id"]][0], "v": uv[r["edge_id"]][1], "dia": r["d"]} for r in orden if r["edge_id"] in uv]
    usados = {p["u"] for p in pasos} | {p["v"] for p in pasos}
    return {"modo": "simulacion", "aviso": simulacion.AVISO, "total_aristas_grafo": len(uv),
            "nodos": {str(k): [round(v[0], 5), round(v[1], 5)] for k, v in pos.items() if k in usados}, "pasos": pasos}


@router.get("/simulador/escenarios/{esc_id}/exportar")
def exportar_escenario(esc_id: int, formato: str = "json"):
    cs = simulacion.conectar()
    try:
        if formato == "csv":
            import pandas as pd
            df = pd.read_sql_query("SELECT o.dia, d.fecha, o.edge_id AS id_arista, o.hora, o.dia_semana, o.vel AS velocidad_kmh, "
                                   "o.evento, 1 AS simulado FROM sim_obs o JOIN sim_diario d ON d.escenario_id=o.escenario_id AND d.dia=o.dia "
                                   "WHERE o.escenario_id=? ORDER BY o.dia", cs, params=(esc_id,))
            datos = ("# " + simulacion.AVISO + "\n").encode("utf-8-sig") + df.to_csv(index=False).encode("utf-8")
            nombre = f"SIMULACION_escenario_{esc_id}_observaciones.csv"
            return Response(datos, media_type=MEDIA["csv"], headers={"Content-Disposition": f"attachment; filename={nombre}"})
        datos = json.dumps(simulacion.exportar(cs, esc_id), ensure_ascii=False, indent=1).encode()
        return Response(datos, media_type="application/json",
                        headers={"Content-Disposition": f"attachment; filename=SIMULACION_escenario_{esc_id}.json"})
    except ValueError as e:
        raise HTTPException(404, str(e))
    finally:
        cs.close()


# ==========================================================
# RESPALDOS Y ESTADO DEL SERVIDOR
# ==========================================================


@router.get("/respaldos")
def listar_respaldos():
    return respaldos.listar()


@router.post("/respaldos")
def crear_respaldo(con=Depends(con_db)):
    r = respaldos.crear(etiqueta="panel")
    db.registrar(con, "respaldo", f"Respaldo creado: {r['archivo']}")
    return r


@router.post("/respaldos/{archivo}/verificar")
def verificar_respaldo(archivo: str):
    p = (config.RESPALDOS / Path(archivo).name)
    if not p.exists():
        raise HTTPException(404, "Respaldo no encontrado")
    return respaldos.verificar(p)


@router.get("/respaldos/{archivo}")
def descargar_respaldo(archivo: str):
    p = (config.RESPALDOS / Path(archivo).name)
    if not p.exists() or not p.name.endswith(".db.gz"):
        raise HTTPException(404, "Respaldo no encontrado")
    return FileResponse(p, filename=p.name, media_type="application/gzip")


@router.get("/estado")
def estado(con=Depends(con_db)):
    return estadisticas.estado_servidor(con)


@router.get("/integridad")
def integridad(con=Depends(con_db)):
    res = con.execute("PRAGMA integrity_check").fetchone()[0]
    fk = [dict(r) for r in con.execute("PRAGMA foreign_key_check")][:20]
    sin_cs = con.execute("SELECT COUNT(*) FROM recorridos WHERE checksum IS NULL").fetchone()[0]
    desajuste = con.execute(
        "SELECT COUNT(*) FROM recorridos r WHERE n_puntos != (SELECT COUNT(*) FROM puntos p WHERE p.recorrido_id=r.id)").fetchone()[0]
    return {"integrity_check": res, "claves_foraneas_rotas": fk, "recorridos_sin_checksum": sin_cs,
            "recorridos_con_puntos_faltantes": desajuste}


# ==========================================================
# CONFIGURACIÓN, APP E INTEGRACIONES
# ==========================================================


def _url_publica() -> Optional[str]:
    if config.URL_PUBLICA:
        return config.URL_PUBLICA
    if config.ARCHIVO_URL_TUNEL.exists():
        return config.ARCHIVO_URL_TUNEL.read_text(encoding="utf-8").strip() or None
    return None


@router.get("/configuracion")
def configuracion():
    url = _url_publica()
    enlace = None
    if url:
        enlace = f"punomov://config?servidor={quote(url, safe='')}&clave={quote(config.API_KEY, safe='')}"
    return {
        "version": config.VERSION,
        "url_publica": url,
        "enlace_app": enlace,
        "advertencia_url": (None if url else "Configura PUNO_URL_PUBLICA o inicia el túnel para obtener la dirección pública."),
        "clave_api_configurada": config.API_KEY != "cambia-esta-clave",
        "panel_solo_local": config.PANEL_SOLO_LOCAL,
        "parametros": {
            "precision_max_m": config.PRECISION_MAX_M, "vel_max_kmh": config.VEL_MAX_KMH,
            "dist_max_arista_m": config.DIST_MAX_ARISTA_M, "min_puntos_tramo": config.MIN_PUNTOS_TRAMO,
            "min_obs_franja": config.MIN_OBS_FRANJA, "min_obs_referencia": config.MIN_OBS_REFERENCIA,
            "percentil_ref": config.PERCENTIL_REF, "umbral_normal": config.UMBRAL_NORMAL, "umbral_lenta": config.UMBRAL_LENTA,
            "min_obs_historial": config.MIN_OBS_HISTORIAL, "caida_min": config.CAIDA_MIN, "z_min": config.Z_MIN,
            "ref_por_tipo": config.REF_POR_TIPO,
        },
        "politica_app": {"sync_dias": config.SYNC_DIAS, "retencion_dias": config.RETENCION_DIAS,
                         "intervalo_gps_ms": config.INTERVALO_GPS_MS},
        "tareas": {"procesar_cada_min": config.PROCESAR_CADA_MIN, "respaldo_cada_h": config.RESPALDO_CADA_H,
                   "respaldos_conservar": config.RESPALDOS_CONSERVAR},
        "privacidad": {"recorte_extremos_m": config.RECORTE_EXTREMOS_M, "decimales_anonimo": config.DECIMALES_ANONIMO},
        "rutas": {"base": str(config.DB_PATH), "simulacion": str(config.SIM_DB_PATH), "respaldos": str(config.RESPALDOS),
                  "exportes": str(config.EXPORTES)},
    }


@router.get("/fuentes")
def fuentes(con=Depends(con_db)):
    return [dict(r) for r in con.execute("SELECT id, nombre, tipo, creada_en, activa, descripcion FROM fuentes ORDER BY creada_en DESC")]


@router.post("/fuentes")
def crear_fuente(datos: FuenteIn, con=Depends(con_db)):
    fid = f"{datos.tipo}-{secrets.token_hex(3)}"
    clave = secrets.token_urlsafe(24)
    con.execute("INSERT INTO fuentes VALUES (?,?,?,?,?,?,?)",
                (fid, datos.nombre, datos.tipo, seguridad.hash_token(clave), db.ahora_iso(), 1, datos.descripcion))
    con.commit()
    db.registrar(con, "integracion", f"Fuente externa creada: {fid}")
    return {"id": fid, "clave": clave, "aviso": "Guarda la clave ahora: no se volverá a mostrar."}


@router.post("/fuentes/{fid}/activa")
def activar_fuente(fid: str, activa: bool, con=Depends(con_db)):
    con.execute("UPDATE fuentes SET activa=? WHERE id=?", (int(activa), fid))
    con.commit()
    return {"ok": True}
