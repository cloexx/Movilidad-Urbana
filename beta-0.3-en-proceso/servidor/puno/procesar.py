"""Limpieza GPS, map-matching y observaciones de velocidad."""

from datetime import datetime
from statistics import median

import numpy as np
import shapely

from pyproj import Transformer
from shapely import STRtree, wkt
from shapely.geometry import Point

from . import config, db


# ==========================================================
# TRANSFORMACIÓN DE COORDENADAS
# ==========================================================

_a_metros = Transformer.from_crs(
    "EPSG:4326",
    config.CRS_METRICO,
    always_xy=True
)


def a_metros(lon, lat):
    return _a_metros.transform(lon, lat)


def geom_a_metros(geom):
    return shapely.transform(
        geom,
        lambda x, y: _a_metros.transform(x, y),
        interleaved=False
    )


# ==========================================================
# ÍNDICE ESPACIAL DE CALLES
# ==========================================================

class IndiceCalles:

    def __init__(self, con):

        filas = con.execute(
            "SELECT edge_id, geometria FROM aristas"
        ).fetchall()

        if not filas:
            raise RuntimeError(
                "No hay aristas. Ejecuta primero: python -m puno.grafo"
            )

        self.ids = [f["edge_id"] for f in filas]

        self.geoms = [
            geom_a_metros(wkt.loads(f["geometria"]))
            for f in filas
        ]

        self.arbol = STRtree(self.geoms)


    def emparejar(self, xs, ys):

        pts = [
            Point(x, y)
            for x, y in zip(xs, ys)
        ]

        resultado = [None] * len(pts)

        if not pts:
            return resultado

        (i_pts, i_geoms), _dist = self.arbol.query_nearest(
            pts,
            max_distance=config.DIST_MAX_ARISTA_M,
            return_distance=True,
            all_matches=False
        )

        for ip, ig in zip(i_pts, i_geoms):
            resultado[int(ip)] = self.ids[int(ig)]

        return resultado


# ==========================================================
# LIMPIEZA DE PUNTOS GPS
# ==========================================================

def limpiar(puntos):

    puntos = sorted(
        puntos,
        key=lambda p: p["timestamp"]
    )

    buenos = []
    ultimo = None

    for p in puntos:

        # Descartar puntos con mala precisión
        if (
            p["precision_gps"] is not None
            and p["precision_gps"] > config.PRECISION_MAX_M
        ):
            continue

        if ultimo is not None:

            dt = (
                p["timestamp"] - ultimo["timestamp"]
            ) / 1000

            # Descartar tiempos duplicados
            if dt <= 0:
                continue

            x1, y1 = a_metros(
                ultimo["lon"],
                ultimo["lat"]
            )

            x2, y2 = a_metros(
                p["lon"],
                p["lat"]
            )

            distancia = np.hypot(x2 - x1, y2 - y1)

            velocidad = distancia / dt * 3.6

            # Descartar saltos GPS imposibles
            if velocidad > config.VEL_MAX_KMH:
                continue

        buenos.append(p)
        ultimo = p

    return buenos


# ==========================================================
# SUAVIZADO DEL MAP-MATCHING
# ==========================================================

def suavizar(etiquetas):

    e = list(etiquetas)

    for i in range(1, len(e) - 1):

        if (
            e[i - 1] is not None
            and e[i - 1] == e[i + 1]
            and e[i] != e[i - 1]
        ):
            e[i] = e[i - 1]

    return e


# ==========================================================
# AGRUPACIÓN DE PUNTOS POR ARISTA
# ==========================================================

def tramos(puntos, etiquetas):

    grupo = []
    actual = None

    for p, e in zip(puntos, etiquetas):

        if e != actual and grupo:
            yield actual, grupo
            grupo = []

        actual = e
        grupo.append(p)

    if grupo:
        yield actual, grupo


# ==========================================================
# CÁLCULO DE VELOCIDAD
# ==========================================================

def velocidad_tramo(grupo):

    vels = [
        p["velocidad"] * 3.6
        for p in grupo
        if p["velocidad"] is not None
    ]

    # Utilizar la mediana de las velocidades GPS
    if vels:
        return median(vels)

    # Si no existe velocidad, calcular distancia / tiempo
    dist = 0.0

    for a, b in zip(grupo, grupo[1:]):

        x1, y1 = a_metros(a["lon"], a["lat"])
        x2, y2 = a_metros(b["lon"], b["lat"])

        dist += np.hypot(x2 - x1, y2 - y1)

    dt = (
        grupo[-1]["timestamp"] - grupo[0]["timestamp"]
    ) / 1000

    return dist / dt * 3.6 if dt > 0 else None


# ==========================================================
# PROCESAMIENTO DE UN RECORRIDO
# ==========================================================

def procesar_recorrido(con, indice, rec_id):

    rec = con.execute(
        "SELECT simulado FROM recorridos WHERE id=?",
        (rec_id,)
    ).fetchone()

    puntos = [
        dict(p)
        for p in con.execute(
            "SELECT id, lat, lon, velocidad, precision_gps, timestamp "
            "FROM puntos WHERE recorrido_id=?",
            (rec_id,)
        )
    ]

    # Limpiar los puntos GPS
    buenos = limpiar(puntos)

    ids_buenos = {p["id"] for p in buenos}

    # Actualizar los indicadores de validez
    con.executemany(
        "UPDATE puntos SET valido=? WHERE id=?",
        [
            (int(p["id"] in ids_buenos), p["id"])
            for p in puntos
        ]
    )

    # Transformar las coordenadas a metros
    if buenos:
        xs, ys = zip(*(
            a_metros(p["lon"], p["lat"])
            for p in buenos
        ))
    else:
        xs, ys = (), ()

    # Relacionar los puntos con las aristas
    etiquetas = suavizar(
        indice.emparejar(xs, ys)
    )

    # Eliminar observaciones anteriores del mismo recorrido
    con.execute(
        "DELETE FROM observaciones WHERE recorrido_id=?",
        (rec_id,)
    )

    creadas = 0

    for edge_id, grupo in tramos(buenos, etiquetas):

        if (
            edge_id is None
            or len(grupo) < config.MIN_PUNTOS_TRAMO
        ):
            continue

        vel = velocidad_tramo(grupo)

        dur = (
            grupo[-1]["timestamp"] - grupo[0]["timestamp"]
        ) / 1000

        if vel is None:
            continue

        # Descartar posibles estacionamientos
        if (
            vel < config.VEL_ESTACIONADO_KMH
            and dur > config.DURACION_ESTACIONADO_S
        ):
            continue

        t0 = grupo[0]["timestamp"]

        local = datetime.fromtimestamp(
            t0 / 1000,
            tz=config.ZONA_HORARIA
        )

        # Guardar la observación de velocidad
        con.execute(
            "INSERT INTO observaciones"
            "(recorrido_id, edge_id, t_inicio, t_fin, n_puntos, "
            "velocidad_kmh, dia_semana, hora, simulado) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                rec_id,
                edge_id,
                t0,
                grupo[-1]["timestamp"],
                len(grupo),
                round(vel, 2),
                local.weekday(),
                local.hour,
                rec["simulado"]
            )
        )

        creadas += 1

    # Marcar el recorrido como procesado
    con.execute(
        "UPDATE recorridos SET procesado=1 WHERE id=?",
        (rec_id,)
    )

    con.commit()

    return {
        "recorrido": rec_id,
        "puntos": len(puntos),
        "validos": len(buenos),
        "con_calle": sum(e is not None for e in etiquetas),
        "observaciones": creadas
    }


# ==========================================================
# PROCESAR RECORRIDOS PENDIENTES
# ==========================================================

def procesar_pendientes(con, todos=False):

    indice = IndiceCalles(con)

    filtro = " WHERE excluido=0" + ("" if todos else " AND procesado=0")

    ids = [
        r["id"]
        for r in con.execute(
            "SELECT id FROM recorridos" + filtro
        )
    ]

    return [
        procesar_recorrido(con, indice, i)
        for i in ids
    ]


# ==========================================================
# EJECUCIÓN PRINCIPAL
# ==========================================================

if __name__ == "__main__":

    con = db.conectar()

    try:
        for resultado in procesar_pendientes(con):
            print(resultado)
    finally:
        con.close()