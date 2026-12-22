"""Indicadores del Dashboard, estadísticas y estado del servidor.

Todas las cifras se calculan con consultas a la base real en el momento de
la petición. No hay valores de relleno: si no existen datos, se devuelve
cero o ``None`` y el panel lo muestra como tal.
"""

import os
import platform
import shutil
import sys
import time
from datetime import datetime, timedelta

from . import config, respaldos

INICIO_PROCESO = time.time()


def _iso_hace(horas: float = 0, minutos: float = 0) -> str:
    return (datetime.now(config.ZONA_HORARIA) - timedelta(hours=horas, minutes=minutos)).isoformat(timespec="seconds")


def _q(con, sql, args=()):
    return con.execute(sql, args).fetchone()[0]


def _tam(ruta) -> int:
    try:
        return ruta.stat().st_size
    except OSError:
        return 0


def dashboard(con) -> dict:
    activo_desde = _iso_hace(horas=config.ACTIVO_HORAS)
    recorrido_desde = _iso_hace(minutos=config.EN_RECORRIDO_MIN)
    envio_desde = _iso_hace(horas=24 * 7)
    db_bytes = sum(_tam(config.DB_PATH.with_name(config.DB_PATH.name + suf)) for suf in ("", "-wal", "-shm"))
    ultimo = con.execute(
        "SELECT recibido_en, dispositivo, n_puntos FROM recorridos WHERE simulado=0 ORDER BY recibido_en DESC LIMIT 1"
    ).fetchone()
    return {
        "generado": datetime.now(config.ZONA_HORARIA).isoformat(timespec="seconds"),
        "dispositivos_registrados": _q(con, "SELECT COUNT(*) FROM dispositivos"),
        "dispositivos_activos": _q(con, "SELECT COUNT(*) FROM dispositivos WHERE ultimo_heartbeat >= ?", (activo_desde,)),
        "dispositivos_inactivos": _q(con, "SELECT COUNT(*) FROM dispositivos WHERE ultimo_heartbeat IS NULL OR ultimo_heartbeat < ?", (activo_desde,)),
        "dispositivos_en_recorrido": _q(con, "SELECT COUNT(*) FROM dispositivos WHERE en_recorrido=1 AND ultimo_heartbeat >= ?", (recorrido_desde,)),
        "dispositivos_enviando_7d": _q(con, "SELECT COUNT(DISTINCT dispositivo_id) FROM envios WHERE t >= ? AND resultado IN ('nuevo','duplicado')", (envio_desde,)),
        "ultimo_envio": dict(ultimo) if ultimo else None,
        "recorridos": _q(con, "SELECT COUNT(*) FROM recorridos WHERE simulado=0"),
        "recorridos_simulados_en_base": _q(con, "SELECT COUNT(*) FROM recorridos WHERE simulado=1"),
        "recorridos_pendientes_proceso": _q(con, "SELECT COUNT(*) FROM recorridos WHERE procesado=0"),
        "puntos": _q(con, "SELECT COUNT(*) FROM puntos p JOIN recorridos r ON r.id=p.recorrido_id WHERE r.simulado=0"),
        "puntos_validos": _q(con, "SELECT COUNT(*) FROM puntos p JOIN recorridos r ON r.id=p.recorrido_id WHERE r.simulado=0 AND p.valido=1"),
        "observaciones": _q(con, "SELECT COUNT(*) FROM observaciones WHERE simulado=0"),
        "calles_total": _q(con, "SELECT COUNT(*) FROM aristas"),
        "calles_observadas": _q(con, "SELECT COUNT(DISTINCT edge_id) FROM observaciones WHERE simulado=0"),
        "velocidad_promedio": _q(con, "SELECT ROUND(AVG(velocidad_kmh),1) FROM observaciones WHERE simulado=0"),
        "anomalias": _q(con, "SELECT COUNT(*) FROM anomalias WHERE simulado=0"),
        "espacio_db_bytes": db_bytes,
        "espacio_respaldos_bytes": sum(r["bytes"] for r in respaldos.listar()),
        "disco_libre_bytes": shutil.disk_usage(config.DATOS).free,
        "servidor": "en_linea",
        "uptime_s": int(time.time() - INICIO_PROCESO),
    }


def series(con, dias: int = 30) -> dict:
    desde_ms = int((datetime.now(config.ZONA_HORARIA) - timedelta(days=dias)).timestamp() * 1000)
    tz = "'-5 hours'"
    rec = [dict(r) for r in con.execute(
        f"SELECT date(inicio/1000,'unixepoch',{tz}) dia, COUNT(*) recorridos, SUM(n_puntos) puntos "
        "FROM recorridos WHERE simulado=0 AND inicio>=? GROUP BY dia ORDER BY dia", (desde_ms,))]
    por_hora = [dict(r) for r in con.execute(
        "SELECT hora, COUNT(*) n, ROUND(AVG(velocidad_kmh),1) vel FROM observaciones WHERE simulado=0 GROUP BY hora ORDER BY hora")]
    envios = [dict(r) for r in con.execute(
        "SELECT substr(t,1,10) dia, resultado, COUNT(*) n FROM envios WHERE t>=? GROUP BY dia, resultado ORDER BY dia",
        (_iso_hace(horas=24 * dias),))]
    return {"recorridos_por_dia": rec, "observaciones_por_hora": por_hora, "envios_por_dia": envios}


def estadisticas(con) -> dict:
    mapa_calor = [dict(r) for r in con.execute(
        "SELECT dia_semana, hora, COUNT(*) n, ROUND(AVG(velocidad_kmh),1) vel FROM observaciones "
        "WHERE simulado=0 GROUP BY dia_semana, hora")]
    histo = [dict(r) for r in con.execute(
        "SELECT CAST(velocidad_kmh/5 AS INTEGER)*5 desde, COUNT(*) n FROM observaciones WHERE simulado=0 "
        "GROUP BY desde ORDER BY desde")]
    lentas = [dict(r) for r in con.execute(
        "SELECT o.edge_id, a.nombre, a.tipo, COUNT(*) n, ROUND(AVG(o.velocidad_kmh),1) vel, ROUND(r.vel_ref,1) vel_ref "
        "FROM observaciones o JOIN aristas a USING(edge_id) LEFT JOIN referencias r USING(edge_id) "
        "WHERE o.simulado=0 GROUP BY o.edge_id HAVING n >= ? ORDER BY vel ASC LIMIT 15", (config.MIN_OBS_FRANJA,))]
    tipos = [dict(r) for r in con.execute(
        "SELECT COALESCE(a.tipo,'sin_tipo') tipo, COUNT(*) aristas, ROUND(SUM(a.longitud_m)/1000,2) km, "
        "SUM(CASE WHEN o.edge_id IS NOT NULL THEN 1 ELSE 0 END) observadas, "
        "ROUND(SUM(CASE WHEN o.edge_id IS NOT NULL THEN a.longitud_m ELSE 0 END)/1000,2) km_observados "
        "FROM aristas a LEFT JOIN (SELECT DISTINCT edge_id FROM observaciones WHERE simulado=0) o USING(edge_id) "
        "GROUP BY tipo ORDER BY km DESC")]
    calidad = con.execute(
        "SELECT COUNT(*) total, SUM(p.valido) validos, ROUND(AVG(p.precision_gps),1) precision_media, "
        "SUM(CASE WHEN p.precision_gps > ? THEN 1 ELSE 0 END) mala_precision "
        "FROM puntos p JOIN recorridos r ON r.id=p.recorrido_id WHERE r.simulado=0", (config.PRECISION_MAX_M,)).fetchone()
    perfiles = con.execute(
        "SELECT COUNT(*) total, SUM(CASE WHEN n >= ? THEN 1 ELSE 0 END) suficientes FROM perfiles", (config.MIN_OBS_FRANJA,)).fetchone()
    refs = [dict(r) for r in con.execute("SELECT metodo, COUNT(*) n FROM referencias GROUP BY metodo")]
    return {"mapa_calor": mapa_calor, "histograma_velocidad": histo, "calles_mas_lentas": lentas,
            "cobertura_por_tipo": tipos, "calidad_gps": dict(calidad), "perfiles": dict(perfiles), "referencias": refs}


def estado_servidor(con) -> dict:
    uso = shutil.disk_usage(config.DATOS)
    url_tunel = None
    if config.ARCHIVO_URL_TUNEL.exists():
        url_tunel = config.ARCHIVO_URL_TUNEL.read_text(encoding="utf-8").strip() or None
    log = config.LOGS / "servidor.log"
    ultimas = []
    if log.exists():
        with open(log, "rb") as f:
            f.seek(max(0, log.stat().st_size - 12000))
            ultimas = f.read().decode("utf-8", "replace").splitlines()[-60:]
    integ = con.execute("PRAGMA quick_check").fetchone()[0]
    return {
        "version": config.VERSION,
        "python": sys.version.split()[0],
        "sistema": f"{platform.system()} {platform.release()}",
        "pid": os.getpid(),
        "uptime_s": int(time.time() - INICIO_PROCESO),
        "inicio": datetime.fromtimestamp(INICIO_PROCESO, config.ZONA_HORARIA).isoformat(timespec="seconds"),
        "host": config.HOST, "puerto": config.PUERTO,
        "url_publica": config.URL_PUBLICA or url_tunel,
        "url_origen": "variable PUNO_URL_PUBLICA" if config.URL_PUBLICA else ("túnel rápido (url_publica.txt)" if url_tunel else None),
        "panel_solo_local": config.PANEL_SOLO_LOCAL,
        "base_datos": str(config.DB_PATH), "base_bytes": _tam(config.DB_PATH),
        "base_simulacion": str(config.SIM_DB_PATH), "base_simulacion_bytes": _tam(config.SIM_DB_PATH),
        "integridad_rapida": integ,
        "disco_total": uso.total, "disco_libre": uso.free,
        "procesar_cada_min": config.PROCESAR_CADA_MIN, "respaldo_cada_h": config.RESPALDO_CADA_H,
        "respaldos": respaldos.listar()[:15],
        "bitacora": [dict(r) for r in con.execute("SELECT t, tipo, mensaje FROM bitacora ORDER BY id DESC LIMIT 40")],
        "log": ultimas,
    }
