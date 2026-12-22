"""Nodos e intersecciones, estadísticas del grafo, BFS, Dijkstra y
secuencias de crecimiento para el generador visual de grafos."""

import heapq
import math
from collections import Counter, defaultdict, deque
from typing import Optional

from shapely import wkt

from . import config

# ==========================================================
# NODOS
# ==========================================================


def derivar_nodos(con) -> int:
    """Reconstruye la tabla de nodos desde los extremos de las aristas.

    En las aristas de OSMnx la geometría va de ``u`` a ``v``; en grafos no
    dirigidos puede venir invertida, por eso cada nodo toma la coordenada que
    más se repite entre todas sus aristas.
    """
    votos: dict = defaultdict(Counter)
    grado: Counter = Counter()
    for a in con.execute("SELECT u, v, geometria FROM aristas"):
        c = list(wkt.loads(a["geometria"]).coords)
        p0 = (round(c[0][1], 7), round(c[0][0], 7))
        p1 = (round(c[-1][1], 7), round(c[-1][0], 7))
        votos[a["u"]][p0] += 1
        votos[a["u"]][p1] += 1
        votos[a["v"]][p1] += 1
        votos[a["v"]][p0] += 1
        grado[a["u"]] += 1
        grado[a["v"]] += 1
    filas = []
    for n, cnt in votos.items():
        (lat, lon), _ = cnt.most_common(1)[0]
        g = grado[n]
        filas.append((int(n), lat, lon, g, int(g >= 3)))
    with con:
        con.execute("DELETE FROM nodos")
        con.executemany("INSERT INTO nodos VALUES (?,?,?,?,?)", filas)
    return len(filas)


def asegurar_nodos(con) -> None:
    hay_aristas = con.execute("SELECT 1 FROM aristas LIMIT 1").fetchone()
    hay_nodos = con.execute("SELECT 1 FROM nodos LIMIT 1").fetchone()
    if hay_aristas and not hay_nodos:
        derivar_nodos(con)


def nodos_geojson(con, bbox: Optional[tuple] = None, solo_intersecciones: bool = False, limite: int = 20000):
    """Nodos como puntos GeoJSON con su estado de observación."""
    asegurar_nodos(con)
    observadas = {r[0] for r in con.execute("SELECT DISTINCT edge_id FROM observaciones")}
    calles = defaultdict(set)
    aristas_obs = Counter()
    for a in con.execute("SELECT edge_id, u, v, nombre FROM aristas"):
        for n in (a["u"], a["v"]):
            if a["nombre"]:
                calles[n].add(a["nombre"])
            if a["edge_id"] in observadas:
                aristas_obs[n] += 1
    sql = "SELECT node_id, lat, lon, grado, interseccion FROM nodos WHERE 1=1"
    args: list = []
    if bbox:
        sql += " AND lon BETWEEN ? AND ? AND lat BETWEEN ? AND ?"
        args += [bbox[0], bbox[2], bbox[1], bbox[3]]
    if solo_intersecciones:
        sql += " AND interseccion=1"
    sql += " LIMIT ?"
    args.append(limite)
    feats = []
    for n in con.execute(sql, args):
        feats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [n["lon"], n["lat"]]},
            "properties": {
                "node_id": n["node_id"],
                "grado": n["grado"],
                "interseccion": bool(n["interseccion"]),
                "calles": sorted(calles.get(n["node_id"], ()))[:8],
                "aristas_observadas": aristas_obs.get(n["node_id"], 0),
                "observado": aristas_obs.get(n["node_id"], 0) > 0,
            },
        })
    return {"type": "FeatureCollection", "features": feats}


def detalle_nodo(con, node_id: int):
    n = con.execute("SELECT * FROM nodos WHERE node_id=?", (node_id,)).fetchone()
    if not n:
        return None
    aristas = []
    for a in con.execute(
        "SELECT a.edge_id, a.nombre, a.tipo, a.longitud_m, a.u, a.v, "
        "(SELECT COUNT(*) FROM observaciones o WHERE o.edge_id=a.edge_id) n_obs, "
        "(SELECT ROUND(AVG(velocidad_kmh),1) FROM observaciones o WHERE o.edge_id=a.edge_id) vel "
        "FROM aristas a WHERE u=? OR v=?",
        (node_id, node_id),
    ):
        d = dict(a)
        d["vecino"] = a["v"] if a["u"] == node_id else a["u"]
        aristas.append(d)
    return {**dict(n), "aristas": aristas}


# ==========================================================
# ESTRUCTURA DEL GRAFO (listas de adyacencia)
# ==========================================================


def _cargar(con):
    ady = defaultdict(list)
    aristas = {}
    for a in con.execute("SELECT edge_id, u, v, nombre, tipo, longitud_m FROM aristas"):
        aristas[a["edge_id"]] = dict(a)
        ady[a["u"]].append(a["edge_id"])
        ady[a["v"]].append(a["edge_id"])
    return ady, aristas


def componentes_conexas(ady, aristas) -> list:
    visit = set()
    tamanos = []
    for inicio in ady:
        if inicio in visit:
            continue
        cola = deque([inicio])
        visit.add(inicio)
        n = 0
        while cola:
            x = cola.popleft()
            n += 1
            for e in ady[x]:
                a = aristas[e]
                y = a["v"] if a["u"] == x else a["u"]
                if y not in visit:
                    visit.add(y)
                    cola.append(y)
        tamanos.append(n)
    return sorted(tamanos, reverse=True)


def estadisticas_grafo(con) -> dict:
    asegurar_nodos(con)
    ady, aristas = _cargar(con)
    if not aristas:
        return {"nodos": 0, "aristas": 0}
    grados = Counter(len(v) for v in ady.values())
    tipos = Counter((a["tipo"] or "sin_tipo").split(" / ")[0] for a in aristas.values())
    km_tipo = defaultdict(float)
    for a in aristas.values():
        km_tipo[(a["tipo"] or "sin_tipo").split(" / ")[0]] += a["longitud_m"] / 1000
    observadas = {r[0] for r in con.execute("SELECT DISTINCT edge_id FROM observaciones")}
    comp = componentes_conexas(ady, aristas)
    total_km = sum(a["longitud_m"] for a in aristas.values()) / 1000
    obs_km = sum(aristas[e]["longitud_m"] for e in observadas if e in aristas) / 1000
    return {
        "nodos": len(ady),
        "intersecciones": sum(c for g, c in grados.items() if g >= 3),
        "aristas": len(aristas),
        "km_total": round(total_km, 2),
        "aristas_observadas": len(observadas & set(aristas)),
        "km_observados": round(obs_km, 2),
        "cobertura_pct": round(100 * obs_km / total_km, 2) if total_km else 0,
        "componentes": len(comp),
        "componente_mayor": comp[0] if comp else 0,
        "grado_distribucion": {str(k): v for k, v in sorted(grados.items())},
        "grado_medio": round(2 * len(aristas) / len(ady), 3) if ady else 0,
        "tipos": dict(tipos.most_common()),
        "km_por_tipo": {k: round(v, 2) for k, v in sorted(km_tipo.items(), key=lambda kv: -kv[1])},
    }


# ==========================================================
# VELOCIDAD Y COSTO DE CADA ARISTA
# ==========================================================


def velocidades_aristas(con, dia: Optional[int] = None, hora: Optional[int] = None) -> dict:
    """Velocidad usada como peso, con su origen.

    Prioridad: perfil de la franja (>= MIN_OBS_FRANJA) → media observada de la
    arista → referencia supuesta por tipo de vía.
    """
    vel = {}
    for a in con.execute("SELECT edge_id, tipo FROM aristas"):
        tipo = (a["tipo"] or "").split(" / ")[0]
        vel[a["edge_id"]] = (float(config.REF_POR_TIPO.get(tipo, config.REF_DEFECTO)), "por_tipo")
    for r in con.execute("SELECT edge_id, AVG(velocidad_kmh) v FROM observaciones GROUP BY edge_id"):
        if r["v"] and r["v"] > 0:
            vel[r["edge_id"]] = (float(r["v"]), "media_observada")
    if hora is not None:
        sql = "SELECT edge_id, SUM(n) n, SUM(n*vel_media)/SUM(n) v FROM perfiles WHERE hora=?"
        args = [hora]
        if dia is not None:
            sql += " AND dia_semana=?"
            args.append(dia)
        for r in con.execute(sql + " GROUP BY edge_id", args):
            if r["n"] >= config.MIN_OBS_FRANJA and r["v"] and r["v"] > 0:
                vel[r["edge_id"]] = (float(r["v"]), "perfil_franja")
    return vel


def tiempo_arista_s(longitud_m: float, vel_kmh: float) -> float:
    """t = d / v, con v en m/s (v_kmh / 3,6). Velocidad mínima 1 km/h."""
    return longitud_m / (max(vel_kmh, 1.0) / 3.6)


def dijkstra(con, origen: int, destino: int, criterio: str = "tiempo",
             dia: Optional[int] = None, hora: Optional[int] = None) -> Optional[dict]:
    ady, aristas = _cargar(con)
    if origen not in ady or destino not in ady:
        return None
    vel = velocidades_aristas(con, dia, hora)

    def costo(e):
        a = aristas[e]
        return a["longitud_m"] if criterio == "distancia" else tiempo_arista_s(a["longitud_m"], vel[e][0])

    dist = {origen: 0.0}
    previo = {}
    pq = [(0.0, origen)]
    while pq:
        d, x = heapq.heappop(pq)
        if d > dist.get(x, math.inf):
            continue
        if x == destino:
            break
        for e in ady[x]:
            a = aristas[e]
            y = a["v"] if a["u"] == x else a["u"]
            nd = d + costo(e)
            if nd < dist.get(y, math.inf):
                dist[y] = nd
                previo[y] = e
                heapq.heappush(pq, (nd, y))
    if destino not in dist:
        return None
    ruta, x = [], destino
    while x != origen:
        e = previo[x]
        ruta.append(e)
        a = aristas[e]
        x = a["v"] if a["u"] == x else a["u"]
    ruta.reverse()
    total_m = sum(aristas[e]["longitud_m"] for e in ruta)
    total_s = sum(tiempo_arista_s(aristas[e]["longitud_m"], vel[e][0]) for e in ruta)
    geoms = {r["edge_id"]: r["geometria"] for r in con.execute(
        f"SELECT edge_id, geometria FROM aristas WHERE edge_id IN ({','.join('?'*len(ruta))})", ruta)} if ruta else {}
    from shapely.geometry import mapping
    return {
        "criterio": criterio,
        "origen": origen,
        "destino": destino,
        "aristas": len(ruta),
        "distancia_m": round(total_m, 1),
        "tiempo_s": round(total_s, 1),
        "tramos": [
            {
                "edge_id": e,
                "nombre": aristas[e]["nombre"],
                "longitud_m": round(aristas[e]["longitud_m"], 1),
                "vel_kmh": round(vel[e][0], 1),
                "origen_velocidad": vel[e][1],
                "geometry": mapping(wkt.loads(geoms[e])),
            }
            for e in ruta
        ],
    }


# ==========================================================
# SECUENCIA DE CRECIMIENTO (GENERADOR VISUAL)
# ==========================================================


def _proyectar(con):
    """Coordenadas planas normalizadas (0..1) de los nodos, sin mapa."""
    asegurar_nodos(con)
    nodos = {r["node_id"]: (r["lon"], r["lat"]) for r in con.execute("SELECT node_id, lon, lat FROM nodos")}
    if not nodos:
        return {}
    lat0 = math.radians(sum(v[1] for v in nodos.values()) / len(nodos))
    xy = {k: (lon * math.cos(lat0), lat) for k, (lon, lat) in nodos.items()}
    xs = [p[0] for p in xy.values()]
    ys = [p[1] for p in xy.values()]
    ancho = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
    return {k: ((x - min(xs)) / ancho, 1 - (y - min(ys)) / ancho) for k, (x, y) in xy.items()}


def secuencia_crecimiento(con, modo: str = "bfs", inicio: Optional[int] = None,
                          limite: int = 6000) -> dict:
    """Orden en que aparecen nodos y aristas.

    * ``bfs``: expansión en anchura desde un nodo inicial sobre el grafo real.
    * ``observaciones``: orden cronológico en que cada arista recibió su
      primera observación real (crecimiento real del dataset).
    """
    pos = _proyectar(con)
    ady, aristas = _cargar(con)
    pasos = []
    if modo == "observaciones":
        vistos = set()
        for r in con.execute(
            "SELECT edge_id, MIN(t_inicio) t FROM observaciones GROUP BY edge_id ORDER BY t"
        ):
            a = aristas.get(r["edge_id"])
            if not a:
                continue
            pasos.append({"e": r["edge_id"], "u": a["u"], "v": a["v"], "t": r["t"]})
            vistos.add(r["edge_id"])
            if len(pasos) >= limite:
                break
    else:
        if not ady:
            return {"modo": modo, "nodos": {}, "pasos": []}
        if inicio not in ady:
            # Nodo más cercano al centro de la zona piloto.
            filas = con.execute("SELECT node_id, lat, lon FROM nodos").fetchall()
            inicio = min(filas, key=lambda r: (r["lat"] - config.CENTRO[0]) ** 2 + (r["lon"] - config.CENTRO[1]) ** 2)["node_id"]
        visit = {inicio}
        usadas = set()
        cola = deque([inicio])
        while cola and len(pasos) < limite:
            x = cola.popleft()
            for e in sorted(ady[x]):
                if e in usadas:
                    continue
                usadas.add(e)
                a = aristas[e]
                y = a["v"] if a["u"] == x else a["u"]
                pasos.append({"e": e, "u": x, "v": y})
                if y not in visit:
                    visit.add(y)
                    cola.append(y)
                if len(pasos) >= limite:
                    break
    usados = {p["u"] for p in pasos} | {p["v"] for p in pasos}
    return {
        "modo": modo,
        "inicio": inicio,
        "total_aristas_grafo": len(aristas),
        "nodos": {str(k): [round(v[0], 5), round(v[1], 5)] for k, v in pos.items() if k in usados},
        "pasos": pasos,
    }
