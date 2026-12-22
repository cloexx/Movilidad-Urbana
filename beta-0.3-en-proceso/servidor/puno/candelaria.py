"""Escenario reproducible de Candelaria, independiente de las observaciones GPS.

La geometría y longitud proceden exclusivamente de la tabla OSM ``aristas``.
Los cierres, velocidades y saturación son hipótesis sintéticas, no datos históricos.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import heapq
import io
import math
import re
import unicodedata
from collections import defaultdict
from datetime import date, timedelta

INICIO = date(2026, 2, 5)
DIAS = [
    ("Festival y concierto", .53),
    ("Misa de Octava y recepción de bandas", .76),
    ("Albas y preparativos", .70),
    ("Concurso de Trajes de Luces", .93),
    ("Parada y veneración · día 1", 1.0),
    ("Parada y veneración · día 2", .98),
    ("Dispersión posterior", .37),
]
CENTRO = (-70.0281, -15.8405)
ZONA_UNIVERSITARIA = (-70.0160, -15.8240)
HORAS = [.10,.07,.06,.06,.09,.20,.39,.69,.89,.96,.94,.92,.99,1,.92,.90,.88,.97,1,.96,.84,.68,.43,.23]
LIBRES = {"trunk":50, "primary":45, "secondary":40, "tertiary":35, "residential":30,
          "unclassified":30, "living_street":18, "service":18, "track":20}
# Corredores alternativos bajo presión en el escenario (no son desvíos autorizados).
ALTERNAS = {"el sol", "costanera", "la torre", "floral", "sesquicentenario", "lampa",
             "jorge basadre", "titicaca", "carabaya", "el puerto", "tupac amaru", "los incas"}
CENTRALES = {"lima", "deza", "puno", "arequipa", "tarapaca", "libertad", "candelaria"}
AVISO = "ESCENARIO SIMULADO. No representa cierres oficiales ni tráfico en tiempo real."
FUENTES = [
    {"titulo":"Ministerio de Cultura: concurso y apertura de la parada, 9 de febrero de 2026",
     "url":"https://www.gob.pe/institucion/cultura/noticias/1350741-ministerio-de-cultura-participo-en-actividades-oficiales-por-la-festividad-de-la-virgen-maria-de-la-candelaria-en-puno"},
    {"titulo":"Radio Onda Azul: trabajos de preparación en Av. Simón Bolívar, de Candelaria a Carabaya",
     "url":"https://radioondaazul.com/ultiman-coordinaciones-para-garantizar-el-orden-publico-en-el-concurso-de-trajes-de-luces-y-la-parada-de-la-candelaria/"},
    {"titulo":"Cámara de Comercio de Puno: cronograma e impacto económico de Candelaria 2026",
     "url":"https://camarapuno.org/archivos/estudios_economicos/Impacto%20Econ%C3%B3mico%20Candelaria%202026.pdf"},
]


def nombres(valor):
    result=set()
    for item in re.split(r"\s+/\s+|;", valor or ""):
        s=unicodedata.normalize("NFKD", item.lower())
        s="".join(c for c in s if not unicodedata.combining(c))
        s=re.sub(r"[^a-z0-9 ]", " ", s)
        s=re.sub(r"^(?:(?:avenida|av|jiron|jr|calle|cl|pasaje|psje|prolongacion|prol)\s+)+", "", s.strip())
        result.add(" ".join(s.split()))
    return result-{""}


def coincide(edge, nombre):
    return nombre in edge["names"]


def coords_wkt(geom):
    # OSMnx entregó LineString en el grafo. No se inventan geometrías alternativas.
    if not isinstance(geom,str) or not re.match(r"^\s*LINESTRING\s*(?:Z\s*)?\(", geom, re.I):
        return []
    if ")" not in geom: return []
    interior=geom[geom.index("(")+1:geom.rindex(")")]
    out=[]
    for p in interior.split(","):
        values=p.split()
        if len(values)<2: return []
        try: lon,lat=float(values[0]),float(values[1])
        except ValueError: return []
        if not (math.isfinite(lon) and math.isfinite(lat) and -180<=lon<=180 and -90<=lat<=90): return []
        out.append((lon,lat))
    return out if len(out)>=2 else []


def distancia(a,b):
    return math.hypot((a[0]-b[0])*107_000,(a[1]-b[1])*111_200)


def punto_segmento(p,a,b):
    dx=(b[0]-a[0])*107_000; dy=(b[1]-a[1])*111_200
    px=(p[0]-a[0])*107_000; py=(p[1]-a[1])*111_200
    t=max(0,min(1,(px*dx+py*dy)/(dx*dx+dy*dy))) if dx*dx+dy*dy else 0
    return math.hypot(px-t*dx,py-t*dy)


def preparar_aristas(filas):
    result=[]; descartadas=0
    for row in filas:
        ident,u,v,nombre,tipo,longitud,geom=row
        cs=coords_wkt(geom)
        try: longitud=float(longitud)
        except (ValueError, TypeError): longitud=0
        if not cs or not math.isfinite(longitud) or longitud<=0:
            descartadas+=1; continue
        typ=(tipo or "unclassified").split(" / ")[0].split(";")[0].strip()
        p=cs[len(cs)//2] if len(cs)>2 else ((cs[0][0]+cs[-1][0])/2,(cs[0][1]+cs[-1][1])/2)
        # La semilla por arista no depende del orden de SQLite o el proceso de Python.
        seed=int.from_bytes(hashlib.blake2s(str(ident).encode(),digest_size=4).digest(),"big")
        result.append({"id":str(ident),"u":int(u),"v":int(v),"nombre":nombre or "Sin nombre OSM",
                       "names":nombres(nombre),"tipo":typ,"longitud":longitud,"libre":LIBRES.get(typ,28),
                       "coords":cs,"mid":p,"seed":seed})
    result.sort(key=lambda e:e["id"])
    return result,descartadas


def corredor(aristas):
    """Busca un tramo conectado de Simón Bolívar entre cruces documentados.

    Solo cierra el camino encontrado, nunca toda la avenida por coincidencia de nombre.
    Si OSM no permite acotar el tramo se conserva como zona de congestión sin inventar cierres.
    """
    avenida=[e for e in aristas if coincide(e,"simon bolivar")]
    if not avenida: return set(), "OSM no contiene una arista identificable como Simón Bolívar."
    adj=defaultdict(list); posiciones={}
    for e in avenida:
        adj[e["u"]].append((e["v"], e["longitud"], e["id"]))
        adj[e["v"]].append((e["u"], e["longitud"], e["id"]))
        posiciones[e["u"]]=e["coords"][0]; posiciones[e["v"]]=e["coords"][-1]
    def anclas(nombre):
        calles=[e for e in aristas if coincide(e,nombre)]
        directas={n for e in calles for n in (e["u"],e["v"]) if n in adj}
        if directas: return directas
        # Algunas intersecciones tienen nodos separados en OSM: tolerancia conservadora.
        candidatos=[]
        for n,p in posiciones.items():
            d=min((punto_segmento(p,a,b) for e in calles for a,b in zip(e["coords"],e["coords"][1:])),default=99999)
            if d<=90: candidatos.append((d,n))
        return {min(candidatos)[1]} if candidatos else set()
    for a,b in [("candelaria","carabaya"),("titicaca","los incas"),("el puerto","carabaya")]:
        origen,destino=anclas(a),anclas(b)
        if not origen or not destino or origen & destino: continue
        heap=[(0,n) for n in origen]; heapq.heapify(heap)
        dist={n:0 for n in origen}; previo={}; fin=None
        while heap:
            d,n=heapq.heappop(heap)
            if d!=dist[n]: continue
            if n in destino: fin=n; break
            for m,peso,ident in adj[n]:
                nuevo=d+peso
                if nuevo<dist.get(m,float("inf")):
                    dist[m]=nuevo; previo[m]=(n,ident); heapq.heappush(heap,(nuevo,m))
        if fin is None or dist[fin]>4000: continue
        ids=set()
        while fin in previo:
            fin,ident=previo[fin]; ids.add(ident)
        if ids: return ids,f"Simón Bolívar: tramo conectado entre {a.title()} y {b.title()} (cierre hipotético)."
    return set(), "No se pudieron localizar los cruces de Simón Bolívar en este grafo. No se inventan cierres."


def estado(ratio):
    if ratio==0: return "cerrada"
    if ratio<50: return "saturada"
    if ratio<75: return "normal"
    return "rapida"


def preparar(filas):
    aristas,descartadas=preparar_aristas(filas)
    ids,nota=corredor(aristas)
    ref=[e for e in aristas if e["id"] in ids] or [e for e in aristas if coincide(e,"simon bolivar")]
    tramos=[(a,b) for e in ref for a,b in zip(e["coords"],e["coords"][1:])]
    for e in aristas:
        dc=distancia(e["mid"],CENTRO); du=distancia(e["mid"],ZONA_UNIVERSITARIA)
        dr=min((punto_segmento(e["mid"],a,b) for a,b in tramos),default=5000)
        e["centro"]=math.exp(-dc/850)
        e["universidad"]=math.exp(-du/650)
        e["parada"]=math.exp(-dr/370)
        e["alternativa"]=bool(e["names"] & ALTERNAS)
        e["central"]=bool(e["names"] & CENTRALES)
        e["cierre"]=e["id"] in ids
        e["arterial"]=e["tipo"] in {"trunk","primary","secondary","tertiary"}
    return aristas,nota,descartadas


def ratio_hora(e,d,h):
    if d in (4,5) and 7<=h<23 and e["cierre"]:
        return 0
    intensidad=DIAS[d][1]; actividad=HORAS[h]
    # Las albas del sábado adelantan la demanda; las bandas alargan la tarde del viernes.
    if d==2 and 4<=h<=7: actividad=max(actividad,.77)
    if d==1 and 17<=h<=22: actividad=max(actividad,.89)
    if d in (4,5) and 6<=h<23: actividad=max(actividad,.86)
    centro=e["centro"]; universidad=e["universidad"]; parada=e["parada"]
    if d in (4,5):
        zona=max(centro*.78,parada)
        # Afectación por desvíos alrededor del corredor, especialmente en vías colectoras.
        desvio=(.21+.15*float(e["alternativa"])) * max(parada,centro*.65)
    elif d==3:
        zona=max(centro*.58,universidad); desvio=.15*float(e["alternativa"])*max(universidad,centro)
    else:
        zona=max(centro,universidad*.35); desvio=.10*float(e["alternativa"])*zona
    # Diferencias persistentes entre tramos, más oscilación suave por hora.
    variacion=(e["seed"]%101/100-.5)*.10 + math.sin((h+d*24)*.37+(e["seed"]%77)/10)*.035
    presion=.11 + .10*e["arterial"] + intensidad*(.54*zona+desvio+.11*e["central"]*centro)
    valor=(.98+variacion-actividad*presion)*100
    return int(round(max(8,min(100,valor))))


def construir(filas):
    aristas,nota,descartadas=preparar(filas)
    matriz=bytearray()
    for d in range(7):
        for h in range(24):
            matriz.extend(ratio_hora(e,d,h) for e in aristas)
    return aristas,matriz,nota,descartadas


def razon(e,d,h,ratio):
    if ratio==0: return "Cierre hipotético por parada y veneración"
    if d in (4,5) and h>=6 and h<23 and e["parada"]>.30: return "Presión por parada y desvíos"
    if d==3 and e["universidad"]>.35 and 6<=h<23: return "Afluencia a zona universitaria"
    if h<5 or h>=23: return "Madrugada / baja demanda"
    if e["alternativa"] and ratio<75: return "Demanda desplazada hacia vía alterna"
    if e["centro"]>.40 and ratio<75: return "Actividad festiva en zona céntrica"
    return "Circulación estimada según hora y tipo de vía"


def modelo_publico(con):
    filas=con.execute("SELECT edge_id,u,v,nombre,tipo,longitud_m,geometria FROM aristas").fetchall()
    aristas,matriz,nota,descartadas=construir(filas)
    return {"aviso":AVISO,"inicio":INICIO.isoformat(),"zona_horaria":"America/Lima","horas":168,
            "dias":[{"fecha":(INICIO+timedelta(days=i)).isoformat(),"evento":d[0]} for i,d in enumerate(DIAS)],
            "modelo":"candelaria-2026-v1", "corredor":nota,"fuentes":FUENTES,"aristas_descartadas":descartadas,
            "matriz_b64":base64.b64encode(matriz).decode("ascii"),
            "aristas":[{"id":e["id"],"nombre":e["nombre"],"tipo":e["tipo"],"longitud_m":round(e["longitud"],2),
                        "vel_libre":e["libre"],"coords":[[round(x,6),round(y,6)] for x,y in e["coords"]],
                        "corredor":e["cierre"],"alternativa":e["alternativa"]} for e in aristas]}


def filas_csv(aristas,matriz,desde=0,hasta=168):
    """Exportación incremental. Una fila por tramo y hora; jamás puntos GPS."""
    buf=io.StringIO(); writer=csv.writer(buf,lineterminator="\n")
    writer.writerow(["modelo","simulado","fecha","hora_local","edge_id","calle","tipo_via","longitud_m",
                     "vel_libre_kmh","vel_simulada_kmh","ratio_velocidad_pct","estado","motivo","evento"])
    yield "\ufeff"+buf.getvalue(); buf.seek(0); buf.truncate(0)
    n=len(aristas)
    for t in range(desde,hasta):
        d,h=divmod(t,24); fecha=(INICIO+timedelta(days=d)).isoformat()
        for i,e in enumerate(aristas):
            q=matriz[t*n+i]
            writer.writerow(["candelaria-2026-v1",1,fecha,f"{h:02}:00",e["id"],e["nombre"],e["tipo"],round(e["longitud"],2),
                             e["libre"],round(e["libre"]*q/100,2),q,estado(q),razon(e,d,h,q),DIAS[d][0]])
            if buf.tell()>=65536:
                yield buf.getvalue(); buf.seek(0); buf.truncate(0)
    if buf.tell(): yield buf.getvalue()
