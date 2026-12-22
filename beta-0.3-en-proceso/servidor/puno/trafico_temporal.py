"""Dataset común de tráfico por fecha/hora (America/Lima).

La simulación se guarda como un dataset independiente y reproducible.
Los datos reales se leen de observaciones, nunca de la simulación.
"""
import base64
import csv
import io
import json
import math
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from array import array

from . import candelaria, config

ARCHIVO = Path(__file__).resolve().parent.parent / "datasets_temporales" / "candelaria_2026.json"
SIN_DATOS, INSUFICIENTE = 255, 254


def b64(buf):
    return base64.b64encode(buf).decode("ascii")


def fechas(desde, hasta):
    if hasta < desde or (hasta - desde).days > 6:
        raise ValueError("El intervalo debe ser de 1 a 7 días.")
    return [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]


@lru_cache(maxsize=1)
def escenario():
    with ARCHIVO.open(encoding="utf-8") as f:
        return json.load(f)


def simulado(desde, hasta):
    d = escenario()
    inicio = date.fromisoformat(d["inicio"])
    fs = fechas(desde, hasta)
    if desde < inicio or hasta >= inicio + timedelta(days=7):
        raise ValueError("Candelaria: selecciona fechas del 5 al 11 de febrero de 2026.")
    a, b = (desde - inicio).days, (hasta - inicio).days + 1
    n = len(d["aristas"])
    matriz = base64.b64decode(d["matriz_b64"])
    return {**d, "fuente": "candelaria", "inicio": desde.isoformat(),
            "horas": len(fs)*24, "dias": d["dias"][a:b],
            "matriz_b64": b64(matriz[a*24*n:b*24*n])}


def red_vial(con):
    filas = con.execute("SELECT edge_id,u,v,nombre,tipo,longitud_m,geometria FROM aristas").fetchall()
    aristas, descartadas = candelaria.preparar_aristas(filas)
    referencias = dict(con.execute("SELECT edge_id,vel_ref FROM referencias").fetchall())
    red = [{"id": e["id"], "nombre": e["nombre"], "tipo": e["tipo"],
            "longitud_m": round(e["longitud"], 2), "coords": e["coords"],
            "vel_libre": referencias.get(e["id"]) or e["libre"]} for e in aristas]
    return red, descartadas


def real(con, desde, hasta):
    fs = fechas(desde, hasta)
    red, descartadas = red_vial(con)
    n = len(red)
    h = len(fs)*24
    ids = {e["id"]: i for i,e in enumerate(red)}
    ratios = bytearray([SIN_DATOS]) * (n*h)
    velocidades = array("H", [0]) * (n*h)
    muestras = array("H", [0]) * (n*h)
    inicio = int(datetime.combine(desde, datetime.min.time(), config.ZONA_HORARIA).timestamp()*1000)
    fin = inicio + h*3600000
    sql = """SELECT edge_id, CAST((t_inicio-?)/3600000 AS INTEGER) AS franja,
                    AVG(velocidad_kmh) v, COUNT(*) n
             FROM observaciones
             WHERE simulado=0 AND t_inicio>=? AND t_inicio<? AND velocidad_kmh>=0
             GROUP BY edge_id,franja"""
    for ident, franja, vel, obs in con.execute(sql, (inicio,inicio,fin)):
        if ident not in ids or not math.isfinite(vel):
            continue
        i = ids[ident]
        k = franja*n+i
        velocidades[k] = min(65535, round(vel*10))
        muestras[k] = min(65535, obs)
        ratios[k] = INSUFICIENTE if obs < config.MIN_OBS_FRANJA else max(1,min(100,round(vel/red[i]["vel_libre"]*100)))
    # Formato little endian explícito para los navegadores.
    import sys
    if sys.byteorder != "little":
        velocidades.byteswap(); muestras.byteswap()
    return {"fuente":"real", "modelo":"observaciones-reales", "inicio":desde.isoformat(),
            "zona_horaria":"America/Lima", "horas":h, "aristas":red,
            "dias":[{"fecha":f.isoformat(),"evento":"Observaciones GPS reales"} for f in fs],
            "matriz_b64":b64(ratios), "vel_b64":b64(velocidades), "muestras_b64":b64(muestras),
            "aristas_descartadas":descartadas,
            "aviso":"Datos agregados por fecha y hora. Gris: sin observaciones o menos de 3 muestras; no se infieren cierres."}


def obtener(con, fuente, desde, hasta):
    return simulado(desde,hasta) if fuente == "candelaria" else real(con,desde,hasta)


def estado(q):
    if q == SIN_DATOS: return "sin_datos"
    if q == INSUFICIENTE: return "insuficiente"
    return candelaria.estado(q)


def columnas_csv(d):
    """CSV de exactamente los mismos valores que usa el mapa y el video."""
    matriz = base64.b64decode(d["matriz_b64"])
    vel = base64.b64decode(d.get("vel_b64",""))
    obs = base64.b64decode(d.get("muestras_b64",""))
    n = len(d["aristas"])
    buf = io.StringIO()
    w = csv.writer(buf,lineterminator="\n")
    w.writerow(["fecha","hora_local","edge_id","calle","velocidad_kmh","referencia_kmh","estado","muestras","simulado"])
    yield "\ufeff"+buf.getvalue(); buf.seek(0); buf.truncate(0)
    for t in range(d["horas"]):
        fecha = d["dias"][t//24]["fecha"]
        for i,e in enumerate(d["aristas"]):
            k=t*n+i; q=matriz[k]
            m=int.from_bytes(obs[k*2:k*2+2],"little") if obs else ""
            v=round(int.from_bytes(vel[k*2:k*2+2],"little")/10,1) if vel and (m or q<=100) else (round(q*e["vel_libre"]/100,2) if not vel and q<=100 else "")
            if m==0 and q<=100: m=""
            sim = 1 if d["fuente"]=="candelaria" or d.get("origen")=="simulado" else (0 if d["fuente"]=="real" or d.get("origen")=="real" else "")
            w.writerow([fecha,f"{t%24:02}:00",e["id"],e["nombre"],v,e["vel_libre"],estado(q),m,sim])
            if buf.tell()>=65536:
                yield buf.getvalue(); buf.seek(0); buf.truncate(0)
    if buf.tell(): yield buf.getvalue()
