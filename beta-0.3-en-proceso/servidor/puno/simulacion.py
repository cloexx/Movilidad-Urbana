"""SIMULADOR de escenarios de recolección (meses o un año).

Todo lo que produce este módulo es SINTÉTICO y se guarda en una base de
datos separada (``datos/simulacion.db``). Solo reutiliza la topología del
grafo vial de OpenStreetMap; nunca lee ni escribe recorridos, puntos u
observaciones reales.

Modelo (deliberadamente simple y explicable):

* recorridos/día = base × adopción(t) × factor de día × demanda de eventos
* cada recorrido es una caminata aleatoria sin retroceso inmediato
* velocidad de una arista = libre(tipo) × congestión(hora, tipo) × evento × ruido
"""

import json
import math
import random
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import numpy as np

from . import config

AVISO = "SIMULACIÓN — datos sintéticos generados por el modelo; no son observaciones reales de Puno."

ESQUEMA = """
CREATE TABLE IF NOT EXISTS escenarios(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    parametros TEXT NOT NULL,
    creado TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'guardado',
    resumen TEXT
);
CREATE TABLE IF NOT EXISTS sim_obs(
    escenario_id INTEGER NOT NULL,
    dia INTEGER NOT NULL,
    edge_id TEXT NOT NULL,
    hora INTEGER NOT NULL,
    dia_semana INTEGER NOT NULL,
    vel REAL NOT NULL,
    evento TEXT
);
CREATE INDEX IF NOT EXISTS ix_simobs ON sim_obs(escenario_id, dia);
CREATE TABLE IF NOT EXISTS sim_diario(
    escenario_id INTEGER NOT NULL,
    dia INTEGER NOT NULL,
    fecha TEXT NOT NULL,
    recorridos INTEGER, observaciones INTEGER,
    aristas_nuevas INTEGER, aristas_acumuladas INTEGER,
    km_acumulados REAL, cobertura_pct REAL,
    vel_media REAL, perfiles_validos INTEGER,
    obs_acumuladas INTEGER, eventos TEXT,
    PRIMARY KEY(escenario_id, dia)
);
"""

VEL_LIBRE = {"primary": 45, "secondary": 40, "tertiary": 35, "residential": 30,
             "unclassified": 30, "living_street": 18, "service": 18, "trunk": 50}

# Plantillas configurables. Fechas y zonas son SUGERENCIAS editables, no
# registros históricos: verificar el calendario oficial de cada año.
PLANTILLAS_EVENTOS = [
    {"tipo": "candelaria", "nombre": "Festividad Virgen de la Candelaria", "mes_dia": "02-01", "dias": 14,
     "hora_inicio": 8, "hora_fin": 22, "zona": {"lat": -15.8405, "lon": -70.0281, "radio_m": 900},
     "intensidad": 0.45, "demanda": 1.4, "cierre": False, "calles": []},
    {"tipo": "aniversario", "nombre": "Aniversario de Puno (desfiles)", "mes_dia": "11-04", "dias": 2,
     "hora_inicio": 8, "hora_fin": 14, "zona": {"lat": -15.8405, "lon": -70.0281, "radio_m": 700},
     "intensidad": 0.4, "demanda": 1.2, "cierre": False, "calles": []},
    {"tipo": "universitaria", "nombre": "Inicio de semestre universitario", "mes_dia": "04-01", "dias": 10,
     "hora_inicio": 6, "hora_fin": 9, "zona": {"lat": -15.8240, "lon": -70.0160, "radio_m": 800},
     "intensidad": 0.7, "demanda": 1.25, "cierre": False, "calles": []},
    {"tipo": "paradero", "nombre": "Paradas universitarias (horas punta)", "mes_dia": "04-01", "dias": 90,
     "hora_inicio": 7, "hora_fin": 8, "zona": {"lat": -15.8240, "lon": -70.0160, "radio_m": 400},
     "intensidad": 0.75, "demanda": 1.0, "cierre": False, "calles": []},
    {"tipo": "cultural", "nombre": "Evento cultural en el centro", "mes_dia": "06-24", "dias": 1,
     "hora_inicio": 16, "hora_fin": 23, "zona": {"lat": -15.8405, "lon": -70.0281, "radio_m": 500},
     "intensidad": 0.6, "demanda": 1.1, "cierre": False, "calles": []},
    {"tipo": "desfile", "nombre": "Desfile cívico", "mes_dia": "07-28", "dias": 1,
     "hora_inicio": 8, "hora_fin": 13, "zona": {"lat": -15.8405, "lon": -70.0281, "radio_m": 500},
     "intensidad": 0.3, "demanda": 1.0, "cierre": True, "calles": []},
    {"tipo": "turismo", "nombre": "Temporada turística alta", "mes_dia": "07-01", "dias": 60,
     "hora_inicio": 9, "hora_fin": 19, "zona": {"lat": -15.8402, "lon": -70.0219, "radio_m": 2500},
     "intensidad": 0.9, "demanda": 1.15, "cierre": False, "calles": []},
    {"tipo": "cierre", "nombre": "Cierre temporal por obra", "mes_dia": "09-01", "dias": 20,
     "hora_inicio": 0, "hora_fin": 23, "zona": {"lat": -15.8402, "lon": -70.0219, "radio_m": 150},
     "intensidad": 0.0, "demanda": 1.0, "cierre": True, "calles": []},
    {"tipo": "desvio", "nombre": "Cambio de ruta / desvío", "mes_dia": "09-01", "dias": 20,
     "hora_inicio": 0, "hora_fin": 23, "zona": {"lat": -15.8402, "lon": -70.0219, "radio_m": 450},
     "intensidad": 0.65, "demanda": 1.0, "cierre": False, "calles": []},
]

HORARIOS = {
    "laboral": {0:.20,1:.12,2:.08,3:.08,4:.15,5:.4,6:1,7:4,8:4,9:2,10:2,11:2,12:3,13:4,14:2,15:2,16:2,17:3,18:4,19:4,20:2,21:1,22:.65,23:.35},
    "uniforme": {h: 1 for h in range(24)},
    "nocturno": {h: (3 if h >= 18 or h <= 1 else 1) for h in range(24)},
}

PARAMETROS_DEFECTO = {
    "nombre": "Escenario anual de recolección",
    "fecha_inicio": None, "fecha_fin": None,
    "recorridos_por_dia": 12, "vehiculos": 10,
    "adopcion": "logistica",           # lineal | logistica | constante
    "horario": "laboral", "horas": None,
    "velocidades": {},                  # sobrescribe VEL_LIBRE por tipo
    "intensidad": 1.0,                  # 0 = sin congestión, 2 = muy congestionado
    "variacion": 0.15,                  # desviación relativa aleatoria
    "factor_fin_semana": 0.6,
    "longitud_min": 6, "longitud_max": 35,
    "calles": [],                       # restringir inicio a calles con estos nombres
    "semilla": 2026,
    "eventos": [],
}


def conectar(ruta: Optional[Path] = None) -> sqlite3.Connection:
    ruta = Path(ruta or config.SIM_DB_PATH)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, check_same_thread=False, timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    return con


def _dist_m(lat1, lon1, lat2, lon2):
    dy = (lat2 - lat1) * 111320
    dx = (lon2 - lon1) * 111320 * math.cos(math.radians(lat1))
    return math.hypot(dx, dy)


def normalizar(p: dict) -> dict:
    out = {**PARAMETROS_DEFECTO, **(p or {})}
    hoy = date.today()
    out["fecha_inicio"] = out["fecha_inicio"] or hoy.isoformat()
    out["fecha_fin"] = out["fecha_fin"] or (date.fromisoformat(out["fecha_inicio"]) + timedelta(days=364)).isoformat()
    d0, d1 = date.fromisoformat(out["fecha_inicio"]), date.fromisoformat(out["fecha_fin"])
    if d1 < d0:
        raise ValueError("La fecha final es anterior a la inicial")
    if (d1 - d0).days > 730:
        raise ValueError("El simulador admite como máximo dos años")
    for k, lo, hi in (("recorridos_por_dia", 1, 2000), ("vehiculos", 1, 5000), ("intensidad", 0, 3), ("variacion", 0, 1)):
        out[k] = max(lo, min(hi, float(out[k]) if k in ("intensidad", "variacion") else int(out[k])))
    out["longitud_min"] = max(1, int(out["longitud_min"]))
    out["longitud_max"] = max(out["longitud_min"], int(out["longitud_max"]))
    return out


def _congestion(hora: int, tipo: str, intensidad: float) -> float:
    """Fracción de la velocidad libre según la hora (horas punta de Puno supuestas)."""
    punta = {7: 0.35, 8: 0.35, 13: 0.3, 18: 0.4, 19: 0.35, 12: 0.15, 17: 0.2}.get(hora, 0.0)
    peso = {"primary": 1.0, "secondary": 0.9, "tertiary": 0.8, "trunk": 1.0}.get(tipo, 0.45)
    return max(0.15, 1 - punta * peso * intensidad)


def _adopcion(modo: str, i: int, n: int) -> float:
    if modo == "constante" or n <= 1:
        return 1.0
    x = i / (n - 1)
    if modo == "lineal":
        return 0.1 + 0.9 * x
    return 0.08 + 0.92 / (1 + math.exp(-10 * (x - 0.35)))


def _eventos_activos(eventos, fecha: date, hora: int):
    act = []
    for e in eventos:
        ini = date.fromisoformat(e["fecha_inicio"]) if e.get("fecha_inicio") else None
        if not ini:
            continue
        fin = ini + timedelta(days=int(e.get("dias", 1)) - 1)
        if ini <= fecha <= fin and int(e.get("hora_inicio", 0)) <= hora <= int(e.get("hora_fin", 23)):
            act.append(e)
    return act


def _eventos_dia(eventos, fecha: date):
    return [e for e in eventos if e.get("fecha_inicio") and
            date.fromisoformat(e["fecha_inicio"]) <= fecha <= date.fromisoformat(e["fecha_inicio"]) + timedelta(days=int(e.get("dias", 1)) - 1)]


def cargar_grafo(con_real) -> dict:
    """Lee solo la TOPOLOGÍA del grafo OSM (sin datos de recorridos)."""
    from . import nodos
    nodos.asegurar_nodos(con_real)
    pos = {r["node_id"]: (r["lat"], r["lon"]) for r in con_real.execute("SELECT node_id, lat, lon FROM nodos")}
    aristas = {}
    ady = defaultdict(list)
    for a in con_real.execute("SELECT edge_id, u, v, nombre, tipo, longitud_m FROM aristas"):
        tipo = (a["tipo"] or "residential").split(" / ")[0]
        pu, pv = pos.get(a["u"]), pos.get(a["v"])
        medio = ((pu[0] + pv[0]) / 2, (pu[1] + pv[1]) / 2) if pu and pv else config.CENTRO
        aristas[a["edge_id"]] = {"u": a["u"], "v": a["v"], "nombre": a["nombre"] or "", "tipo": tipo,
                                 "len": a["longitud_m"], "medio": medio}
        ady[a["u"]].append(a["edge_id"])
        ady[a["v"]].append(a["edge_id"])
    return {"aristas": aristas, "ady": dict(ady)}


def _arista_en_evento(e, a) -> bool:
    if e.get("calles"):
        return any(c.lower() in a["nombre"].lower() for c in e["calles"] if c)
    z = e.get("zona")
    if z:
        return _dist_m(z["lat"], z["lon"], *a["medio"]) <= float(z.get("radio_m", 300))
    return False


def ejecutar(con_sim, con_real, escenario_id: int, progreso=None) -> dict:
    fila = con_sim.execute("SELECT parametros FROM escenarios WHERE id=?", (escenario_id,)).fetchone()
    if not fila:
        raise ValueError("Escenario no encontrado")
    p = normalizar(json.loads(fila["parametros"]))
    g = cargar_grafo(con_real)
    A, ady = g["aristas"], g["ady"]
    if not A:
        raise RuntimeError("No hay grafo vial cargado")
    rnd = random.Random(int(p["semilla"]))
    nrnd = np.random.default_rng(int(p["semilla"]))
    vel_libre = {**VEL_LIBRE, **{k: float(v) for k, v in (p["velocidades"] or {}).items()}}
    horas_peso = {int(k): float(v) for k, v in (p["horas"] or HORARIOS.get(p["horario"], HORARIOS["laboral"])).items()}
    horas, pesos = list(horas_peso), list(horas_peso.values())

    eventos = p["eventos"] or []
    ev_aristas = {i: aristas_evento(e,A) for i,e in enumerate(eventos)}
    for i, e in enumerate(eventos):
        e["_i"] = i

    nodos_inicio = list(ady)
    if p["calles"]:
        filtro = [c.lower() for c in p["calles"] if c]
        sel = {a[k] for a in A.values() for k in ("u", "v") if any(c in a["nombre"].lower() for c in filtro)}
        nodos_inicio = [n for n in nodos_inicio if n in sel] or nodos_inicio

    d0, d1 = date.fromisoformat(p["fecha_inicio"]), date.fromisoformat(p["fecha_fin"])
    n_dias = (d1 - d0).days + 1
    km_total = sum(a["len"] for a in A.values()) / 1000

    con_sim.execute("DELETE FROM sim_obs WHERE escenario_id=?", (escenario_id,))
    con_sim.execute("DELETE FROM sim_diario WHERE escenario_id=?", (escenario_id,))
    con_sim.execute("UPDATE escenarios SET estado='ejecutando' WHERE id=?", (escenario_id,))
    con_sim.commit()

    vistas = set()
    km_vistos = 0.0
    combos = defaultdict(int)
    validos = 0
    obs_acum = 0
    vehiculos_activos_max = int(p["vehiculos"])

    for i in range(n_dias):
        fecha = d0 + timedelta(days=i)
        dow = fecha.weekday()
        ev_hoy = _eventos_dia(eventos, fecha)
        demanda = 1.0
        for e in ev_hoy:
            demanda = max(demanda, float(e.get("demanda", 1.0)))
        factor_dia = p["factor_fin_semana"] if dow >= 5 else 1.0
        adop = _adopcion(p["adopcion"], i, n_dias)
        esperado = p["recorridos_por_dia"] * adop * factor_dia * demanda
        # Limitado por los vehículos disponibles (máx. 4 recorridos por vehículo/día).
        esperado = min(esperado, max(1, round(vehiculos_activos_max * adop)) * 4)
        n_rec = int(nrnd.poisson(max(0.0, esperado)))
        filas = []
        nuevas = 0
        for _ in range(n_rec):
            hora = rnd.choices(horas, pesos)[0]
            act = _eventos_activos(eventos, fecha, hora)
            cerradas = set().union(*[ev_aristas[e["_i"]] for e in act if e.get("cierre")]) if act else set()
            nodo = rnd.choice(nodos_inicio)
            previa = None
            largo = rnd.randint(p["longitud_min"], p["longitud_max"])
            for _paso in range(largo):
                opciones = [e for e in ady.get(nodo, []) if e != previa and e not in cerradas]
                if not opciones:
                    opciones = [e for e in ady.get(nodo, []) if e not in cerradas]
                if not opciones:
                    break
                eid = rnd.choice(opciones)
                a = A[eid]
                vel = vel_libre.get(a["tipo"], 30) * _congestion(hora, a["tipo"], p["intensidad"])
                ev_nombre = None
                for e in act:
                    if not e.get("cierre") and eid in ev_aristas[e["_i"]]:
                        vel *= float(e.get("intensidad", 1.0))
                        ev_nombre = e.get("nombre")
                vel *= float(nrnd.lognormal(0, p["variacion"])) if p["variacion"] > 0 else 1.0
                vel = round(max(1.0, min(vel, 80.0)), 2)
                filas.append((escenario_id, i, eid, hora, dow, vel, ev_nombre))
                if eid not in vistas:
                    vistas.add(eid)
                    km_vistos += a["len"] / 1000
                    nuevas += 1
                k = (eid, dow, hora)
                combos[k] += 1
                if combos[k] == config.MIN_OBS_FRANJA:
                    validos += 1
                previa = eid
                nodo = a["v"] if a["u"] == nodo else a["u"]
        con_sim.executemany("INSERT INTO sim_obs VALUES (?,?,?,?,?,?,?)", filas)
        obs_acum += len(filas)
        vel_media = round(sum(f[5] for f in filas) / len(filas), 2) if filas else None
        con_sim.execute(
            "INSERT INTO sim_diario VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (escenario_id, i, fecha.isoformat(), n_rec, len(filas), nuevas, len(vistas),
             round(km_vistos, 2), round(100 * km_vistos / km_total, 2) if km_total else 0,
             vel_media, validos, obs_acum, json.dumps([e.get("nombre") for e in ev_hoy], ensure_ascii=False)),
        )
        if progreso and i % 30 == 0:
            progreso(i, n_dias)
    resumen = {
        "dias": n_dias, "observaciones": obs_acum, "aristas_observadas": len(vistas),
        "aristas_total": len(A), "cobertura_pct": round(100 * km_vistos / km_total, 2) if km_total else 0,
        "perfiles_validos": validos, "aviso": AVISO,
    }
    con_sim.execute("UPDATE escenarios SET estado='ejecutado', resumen=? WHERE id=?",
                    (json.dumps(resumen, ensure_ascii=False), escenario_id))
    con_sim.commit()
    return resumen


def aristas_evento(evento, aristas):
    """Un cierre de tramo explícito no se extiende a toda una avenida o radio."""
    if "aristas" in evento:
        return {str(eid) for eid in evento["aristas"] if str(eid) in aristas}
    return {eid for eid,a in aristas.items() if _arista_en_evento(evento,a)}


def guardar(con_sim, parametros: dict, escenario_id: Optional[int] = None) -> int:
    p = normalizar(parametros)
    for e in p["eventos"]:
        e.pop("_i", None)
    texto = json.dumps(p, ensure_ascii=False)
    if escenario_id:
        con_sim.execute("UPDATE escenarios SET nombre=?, parametros=?, estado='guardado' WHERE id=?",
                        (p["nombre"], texto, escenario_id))
        con_sim.commit()
        return escenario_id
    cur = con_sim.execute("INSERT INTO escenarios(nombre, parametros, creado) VALUES (?,?,?)",
                          (p["nombre"], texto, datetime.now(config.ZONA_HORARIA).isoformat(timespec="seconds")))
    con_sim.commit()
    return cur.lastrowid


def linea_tiempo(con_sim, escenario_id: int) -> list:
    return [dict(r) for r in con_sim.execute(
        "SELECT * FROM sim_diario WHERE escenario_id=? ORDER BY dia", (escenario_id,))]


def estado_dia(con_sim, con_real, escenario_id: int, dia: int, hora: Optional[int] = None,
               ventana: int = 30) -> dict:
    """Estado de cada arista al día ``dia``.

    Cobertura: observaciones acumuladas hasta ese día. Tránsito: velocidad
    media de los últimos ``ventana`` días (opcionalmente en una hora) frente a
    la velocidad habitual (p85 acumulado o referencia por tipo de vía).
    """
    tipos = {r["edge_id"]: (r["tipo"] or "residential").split(" / ")[0]
             for r in con_real.execute("SELECT edge_id, tipo FROM aristas")}
    acum = defaultdict(list)
    for r in con_sim.execute("SELECT edge_id, vel FROM sim_obs WHERE escenario_id=? AND dia<=?", (escenario_id, dia)):
        acum[r[0]].append(r[1])
    sql = "SELECT edge_id, AVG(vel) v, COUNT(*) n FROM sim_obs WHERE escenario_id=? AND dia<=? AND dia>?"
    args = [escenario_id, dia, dia - max(1, int(ventana))]
    if hora is not None:
        sql += " AND hora=?"
        args.append(hora)
    hoy = {r["edge_id"]: (r["v"], r["n"]) for r in con_sim.execute(sql + " GROUP BY edge_id", args)}
    from .perfiles import clasificar
    fila = con_sim.execute("SELECT parametros FROM escenarios WHERE id=?", (escenario_id,)).fetchone()
    parametros = json.loads(fila[0]) if fila else {}
    libres = {**VEL_LIBRE, **{k:float(v) for k,v in (parametros.get("velocidades") or {}).items()}}
    out = {}
    for eid, vels in acum.items():
        ref = libres.get(tipos.get(eid,""), 30) if ventana == 1 else (
            float(np.percentile(vels, config.PERCENTIL_REF)) if len(vels) >= config.MIN_OBS_REFERENCIA
            else config.REF_POR_TIPO.get(tipos.get(eid, ""), config.REF_DEFECTO))
        v, n = hoy.get(eid, (None, 0))
        estado=clasificar(v,ref,n)
        if ventana==1 and n>=config.MIN_OBS_FRANJA:
            q=max(1,min(100,round(v/ref*100)))
            estado="normal" if q>=75 else "lenta" if q>=50 else "muy_lenta"
        out[eid] = [estado, None if v is None else round(v, 1), len(vels)]
    # Los cierres son configurados, no se deducen de una ausencia de muestras.
    if ventana==1 and hora is not None:
        fecha=con_sim.execute("SELECT fecha FROM sim_diario WHERE escenario_id=? AND dia=?",(escenario_id,dia)).fetchone()
        if fecha:
            activos=[e for e in _eventos_activos(parametros.get("eventos",[]),date.fromisoformat(fecha[0]),hora) if e.get("cierre")]
            if activos:
                grafo=cargar_grafo(con_real)["aristas"]
                for e in activos:
                    for eid in aristas_evento(e,grafo):
                        out[eid]=["cerrada",0,len(acum.get(eid,[]))]
    nuevas = [r[0] for r in con_sim.execute(
        "SELECT edge_id FROM sim_obs WHERE escenario_id=? GROUP BY edge_id HAVING MIN(dia)=?", (escenario_id, dia))]
    return {"dia": dia, "ventana_dias": ventana, "aviso": AVISO, "aristas": out, "nuevas": nuevas}


def exportar(con_sim, escenario_id: int) -> dict:
    esc = con_sim.execute("SELECT * FROM escenarios WHERE id=?", (escenario_id,)).fetchone()
    if not esc:
        raise ValueError("Escenario no encontrado")
    return {
        "aviso": AVISO, "tipo": "escenario_simulado", "id": esc["id"], "nombre": esc["nombre"],
        "creado": esc["creado"], "parametros": json.loads(esc["parametros"]),
        "resumen": json.loads(esc["resumen"]) if esc["resumen"] else None,
        "linea_tiempo": linea_tiempo(con_sim, escenario_id),
    }
