"""Generación de datasets CSV y GeoJSON."""

import json

import pandas as pd

from shapely import wkt
from shapely.geometry import mapping

from . import config, db
from .perfiles import clasificar


# ==========================================================
# GENERAR GEOJSON DE LAS CALLES
# ==========================================================

def geojson_calles(con, dia=None, hora=None):

    # Cantidad de observaciones por arista
    total = {
        r["edge_id"]: r["n"]
        for r in con.execute(
            "SELECT edge_id, COUNT(*) n "
            "FROM observaciones GROUP BY edge_id"
        )
    }

    # Velocidades de referencia
    refs = {
        r["edge_id"]: r["vel_ref"]
        for r in con.execute(
            "SELECT edge_id, vel_ref FROM referencias"
        )
    }

    franja = {}

    # Consultar perfiles según la hora
    if hora is not None:

        sql = (
            "SELECT edge_id, SUM(n) n, "
            "SUM(n*vel_media)/SUM(n) vel "
            "FROM perfiles WHERE hora=?"
        )

        args = [hora]

        # Filtrar también por día de la semana
        if dia is not None:
            sql += " AND dia_semana=?"
            args.append(dia)

        franja = {
            r["edge_id"]: (r["n"], r["vel"])
            for r in con.execute(
                sql + " GROUP BY edge_id",
                args
            )
        }

    feats = []

    # Construir las propiedades de cada arista
    for a in con.execute(
        "SELECT edge_id, nombre, tipo, longitud_m, geometria "
        "FROM aristas"
    ):

        props = {
            "edge_id": a["edge_id"],
            "nombre": a["nombre"],
            "tipo": a["tipo"],
            "longitud_m": round(a["longitud_m"], 1),
            "n_obs": total.get(a["edge_id"], 0),
            "vel_ref": refs.get(a["edge_id"])
        }

        # Agregar información del tráfico
        if hora is not None:

            n, vel = franja.get(
                a["edge_id"],
                (0, None)
            )

            props.update(
                n_franja=n,
                vel_media=None if vel is None else round(vel, 1),
                estado=clasificar(
                    vel,
                    props["vel_ref"],
                    n
                )
            )

        # Crear una entidad geográfica
        feats.append({
            "type": "Feature",
            "geometry": mapping(
                wkt.loads(a["geometria"])
            ),
            "properties": props
        })

    return {
        "type": "FeatureCollection",
        "features": feats
    }


# ==========================================================
# EXPORTAR DATASETS
# ==========================================================

def exportar(con):

    config.EXPORTES.mkdir(
        parents=True,
        exist_ok=True
    )

    archivos = {}

    # Dataset de observaciones
    archivos["observaciones.csv"] = pd.read_sql_query(
        "SELECT edge_id, "
        "date(t_inicio/1000, 'unixepoch', '-5 hours') AS fecha, "
        "dia_semana, hora, velocidad_kmh, n_puntos, simulado "
        "FROM observaciones ORDER BY t_inicio",
        con
    )

    # Dataset de aristas
    archivos["aristas.csv"] = pd.read_sql_query(
        "SELECT edge_id, u, v, nombre, tipo, longitud_m "
        "FROM aristas",
        con
    )

    # Dataset de perfiles temporales
    archivos["perfiles.csv"] = pd.read_sql_query(
        "SELECT * FROM perfiles",
        con
    )

    # Dataset de anomalías
    archivos["anomalias.csv"] = pd.read_sql_query(
        "SELECT edge_id, "
        "datetime(t/1000, 'unixepoch', '-5 hours') AS fecha_hora, "
        "vel_obs, vel_hist, variacion_pct, z, "
        "n_hist, simulado, estado "
        "FROM anomalias",
        con
    )

    # Guardar todos los archivos CSV
    for nombre, df in archivos.items():

        df.to_csv(
            config.EXPORTES / nombre,
            index=False,
            encoding="utf-8"
        )

    # Guardar el grafo en formato GeoJSON
    with open(
        config.EXPORTES / "grafo.geojson",
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            geojson_calles(con),
            f,
            ensure_ascii=False
        )

    return sorted(
        list(archivos) + ["grafo.geojson"]
    )


# ==========================================================
# EJECUCIÓN PRINCIPAL
# ==========================================================

if __name__ == "__main__":

    con = db.conectar()

    try:
        print("Archivos exportados:", exportar(con))
    finally:
        con.close()