"""Convierte las muestras de un escenario en un dataset horario de video."""
from array import array
from datetime import date, timedelta
import json
import sys

from . import config, simulacion as s, trafico_temporal as t


def construir(cs,cr,esc_id,desde,hasta):
    fs=t.fechas(desde,hasta)
    fila=cs.execute("SELECT * FROM escenarios WHERE id=?",(esc_id,)).fetchone()
    if not fila or fila["estado"]!="ejecutado": raise ValueError("Ejecuta primero el escenario.")
    p=json.loads(fila["parametros"])
    inicio,fin=date.fromisoformat(p["fecha_inicio"]),date.fromisoformat(p["fecha_fin"])
    if desde<inicio or hasta>fin: raise ValueError(f"El escenario cubre {inicio} a {fin}.")
    red,_=t.red_vial(cr)
    grafo=s.cargar_grafo(cr)["aristas"]
    n=len(red); h=len(fs)*24; ids={a["id"]:i for i,a in enumerate(red)}
    if not n: raise ValueError("No hay grafo vial.")
    referencias={**s.VEL_LIBRE,**{k:float(v) for k,v in (p.get("velocidades") or {}).items()}}
    for a in red: a["vel_libre"]=referencias.get(grafo.get(a["id"],{}).get("tipo"),30)
    ratio=bytearray([255])*(n*h); vel=array("H",[0])*(n*h); muestras=array("H",[0])*(n*h)
    d0=(desde-inicio).days; d1=(hasta-inicio).days
    for eid,dia,hora,v,c in cs.execute("""SELECT edge_id,dia,hora,AVG(vel),COUNT(*) FROM sim_obs
        WHERE escenario_id=? AND dia BETWEEN ? AND ? GROUP BY edge_id,dia,hora""",(esc_id,d0,d1)):
        if eid not in ids: continue
        i=ids[eid];k=((dia-d0)*24+hora)*n+i
        vel[k]=min(65535,round(v*10));muestras[k]=min(65535,c)
        ratio[k]=254 if c<config.MIN_OBS_FRANJA else max(1,min(100,round(100*v/red[i]["vel_libre"])))
    eventos=p.get("eventos",[])
    cierres=[(e,s.aristas_evento(e,grafo)) for e in eventos if e.get("cierre")]
    for di,fecha in enumerate(fs):
        for hora in range(24):
            for e,aristas in cierres:
                if not s._eventos_activos([e],fecha,hora): continue
                for eid in aristas:
                    if eid in ids:
                        k=(di*24+hora)*n+ids[eid]
                        ratio[k]=0;vel[k]=0;muestras[k]=0
    if sys.byteorder!="little": vel.byteswap();muestras.byteswap()
    return {"fuente":"archivo","origen":"simulado","modelo":"simulador-recorridos","inicio":desde.isoformat(),
        "zona_horaria":"America/Lima","horas":h,"aristas":red,
        "dias":[{"fecha":f.isoformat(),"evento":" · ".join(str(e.get("nombre","Evento")) for e in s._eventos_dia(eventos,f)) or "Simulación de recorridos"} for f in fs],
        "matriz_b64":t.b64(ratio),"vel_b64":t.b64(vel),"muestras_b64":t.b64(muestras),
        "aviso":"SIMULACIÓN de recorridos sobre calles de Puno. Gris: sin observaciones o menos de tres muestras. Cierres hipotéticos explícitos; no son datos reales."}
