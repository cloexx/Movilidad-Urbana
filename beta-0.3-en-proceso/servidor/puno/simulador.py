"""Generador de recorridos GPS simulados para pruebas."""

import argparse
import random
import uuid

from datetime import datetime, timedelta

import numpy as np

from pyproj import Transformer
from shapely import wkt
from shapely.geometry import LineString

from . import config, db
from .procesar import geom_a_metros
from .grafo import guardar_aristas


_a_m = Transformer.from_crs(
    "EPSG:4326",
    config.CRS_METRICO,
    always_xy=True
)

_a_g = Transformer.from_crs(
    config.CRS_METRICO,
    "EPSG:4326",
    always_xy=True
)


# ==========================================================
# CREAR UNA RED VIAL FICTICIA
# ==========================================================

def crear_grilla(con, filas=6, columnas=6, paso_m=110):

    # Evitar reemplazar un grafo existente
    for tabla in ("aristas", "recorridos"):
        if con.execute(f"SELECT 1 FROM {tabla} LIMIT 1").fetchone():
            raise RuntimeError(
                "La grilla requiere una base de datos vacia"
            )

    cx, cy = _a_m.transform(
        config.CENTRO[1],
        config.CENTRO[0]
    )

    x0 = cx - paso_m * (columnas - 1) / 2
    y0 = cy - paso_m * (filas - 1) / 2

    def nodo(f, c):
        return f * columnas + c

    pos = {
        nodo(f, c): (
            x0 + c * paso_m,
            y0 + f * paso_m
        )
        for f in range(filas)
        for c in range(columnas)
    }

    aristas = []

    for f in range(filas):
        for c in range(columnas):

            vecinos = []

            if c + 1 < columnas:
                vecinos.append((
                    nodo(f, c + 1),
                    f"Calle F{f}",
                    "primary" if f == 1 else "residential"
                ))

            if f + 1 < filas:
                vecinos.append((
                    nodo(f + 1, c),
                    f"Jiron C{c}",
                    "tertiary" if c == 2 else "residential"
                ))

            for v, nombre, tipo in vecinos:

                u = nodo(f, c)

                linea = LineString([
                    _a_g.transform(*pos[u]),
                    _a_g.transform(*pos[v])
                ])

                aristas.append((
                    f"{u}-{v}-0",
                    u,
                    v,
                    nombre + " (simulada)",
                    tipo,
                    float(paso_m),
                    linea.wkt
                ))

    guardar_aristas(con, aristas)

    return len(aristas)


# ==========================================================
# SIMULAR VARIACIONES DEL TRÁFICO
# ==========================================================

def factor_hora(tipo, hora, dia):

    lento = tipo in ("primary", "tertiary")

    if lento and hora in (7, 8, 13, 18, 19):

        if dia == 4 and hora in (18, 19):
            return 0.35

        return 0.5

    return 1.0


# ==========================================================
# GENERAR PUNTOS GPS SOBRE UNA ARISTA
# ==========================================================

def _puntos_en(geom, vel_kmh, ts):

    vel_ms = vel_kmh / 3.6

    puntos = []

    for d in np.arange(0, geom.length, vel_ms * 2):

        p = geom.interpolate(d)

        # Agregar ruido para imitar errores del GPS
        lon, lat = _a_g.transform(
            p.x + np.random.normal(0, 4),
            p.y + np.random.normal(0, 4)
        )

        puntos.append({
            "lat": lat,
            "lon": lon,
            "altitud": 3830.0,
            "velocidad": vel_ms,
            "precision_gps": float(np.random.uniform(4, 12)),
            "rumbo": None,
            "timestamp": ts
        })

        # Una lectura cada dos segundos
        ts += 2000

    return puntos, ts


# ==========================================================
# GUARDAR RECORRIDOS SIMULADOS
# ==========================================================

def _guardar(con, puntos):

    return db.guardar_recorrido(
        con,
        {
            "id": "sim-" + uuid.uuid4().hex[:12],
            "dispositivo": "simulador",
            "inicio": puntos[0]["timestamp"],
            "fin": puntos[-1]["timestamp"],
            "simulado": True,
            "puntos": puntos
        }
    )


# ==========================================================
# GENERAR RECORRIDOS
# ==========================================================

def simular(con, n_recorridos=60, semilla=7, dias=14):

    if con.execute(
        "SELECT 1 FROM recorridos WHERE simulado=0 LIMIT 1"
    ).fetchone():
        raise RuntimeError(
            "Existen recorridos reales. Usa una base de pruebas separada."
        )

    random.seed(semilla)
    np.random.seed(semilla)

    aristas = con.execute(
        "SELECT edge_id, u, v, tipo, geometria FROM aristas"
    ).fetchall()

    if not aristas:
        raise RuntimeError(
            "No hay aristas. Ejecuta primero python -m puno.grafo"
        )

    adyacencia = {}

    for a in aristas:

        geom_m = geom_a_metros(
            wkt.loads(a["geometria"])
        )

        adyacencia.setdefault(a["u"], []).append((
            a["v"],
            a,
            geom_m
        ))

        adyacencia.setdefault(a["v"], []).append((
            a["u"],
            a,
            LineString(list(geom_m.coords)[::-1])
        ))

    hoy = datetime.now(
        config.ZONA_HORARIA
    ).replace(
        minute=0,
        second=0,
        microsecond=0
    )

    # Generar recorridos aleatorios
    for _ in range(n_recorridos):

        t = (
            hoy - timedelta(days=random.randrange(1, dias))
        ).replace(
            hour=random.choice([7, 8, 10, 13, 15, 18, 19, 21]),
            minute=random.randrange(60)
        )

        nodo = random.choice(list(adyacencia))

        ts = int(t.timestamp() * 1000)

        puntos = []

        for _ in range(random.randint(6, 12)):

            v, a, geom = random.choice(adyacencia[nodo])

            tipo = (a["tipo"] or "").split(" / ")[0]

            ref = config.REF_POR_TIPO.get(
                tipo,
                config.REF_DEFECTO
            )

            vel = (
                ref
                * factor_hora(tipo, t.hour, t.weekday())
                * np.random.uniform(0.85, 1.1)
            )

            nuevos, ts = _puntos_en(
                geom,
                vel,
                ts
            )

            puntos += nuevos

            nodo = v

        _guardar(con, puntos)

    # ======================================================
    # GENERAR UNA ANOMALÍA PROGRAMADA
    # ======================================================

    avenida = next(
        (
            a for a in aristas
            if a["tipo"] == "primary"
            and geom_a_metros(
                wkt.loads(a["geometria"])
            ).length >= 60
        ),
        max(
            aristas,
            key=lambda a: geom_a_metros(
                wkt.loads(a["geometria"])
            ).length
        )
    )

    geom = geom_a_metros(
        wkt.loads(avenida["geometria"])
    )

    for d in range(7, 0, -1):

        t = (
            hoy - timedelta(days=d)
        ).replace(
            hour=10,
            minute=random.randrange(50)
        )

        # Seis recorridos normales y uno muy lento
        vel = (
            5.0 if d == 1
            else 40 * np.random.uniform(0.9, 1.05)
        )

        puntos, _ = _puntos_en(
            geom,
            vel,
            int(t.timestamp() * 1000)
        )

        _guardar(con, puntos)

    return n_recorridos + 7


# ==========================================================
# EJECUCIÓN PRINCIPAL
# ==========================================================

def main():

    ap = argparse.ArgumentParser(
        description="Generador de datos GPS simulados"
    )

    ap.add_argument(
        "--grilla",
        action="store_true"
    )

    ap.add_argument(
        "--recorridos",
        type=int,
        default=0
    )

    a = ap.parse_args()

    if a.recorridos < 0:
        ap.error("La cantidad de recorridos no puede ser negativa")

    con = db.conectar()

    try:

        if a.grilla:
            print("Aristas simuladas:", crear_grilla(con))

        if a.recorridos:
            print(
                "Recorridos simulados:",
                simular(con, a.recorridos)
            )

    finally:
        con.close()


if __name__ == "__main__":
    main()