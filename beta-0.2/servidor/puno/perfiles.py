"""Perfiles temporales y velocidades habituales de las calles."""

import numpy as np
import pandas as pd

from . import config, db


# ==========================================================
# CALCULAR PERFILES TEMPORALES
# ==========================================================

def recalcular_perfiles(con):

    obs = pd.read_sql_query(
        "SELECT o.edge_id, o.dia_semana, o.hora, "
        "o.velocidad_kmh, o.t_inicio, a.longitud_m "
        "FROM observaciones o JOIN aristas a USING(edge_id)",
        con
    )

    con.execute("DELETE FROM perfiles")

    if obs.empty:
        con.commit()
        return 0

    # Estimar tiempo de recorrido en segundos
    obs["tiempo_s"] = obs["longitud_m"] / (
        obs["velocidad_kmh"].clip(lower=1) / 3.6
    )

    # Agrupar observaciones por arista, día y hora
    g = obs.groupby(
        ["edge_id", "dia_semana", "hora"]
    ).agg(
        n=("velocidad_kmh", "size"),
        vel_media=("velocidad_kmh", "mean"),
        vel_desv=("velocidad_kmh", "std"),
        tiempo_medio_s=("tiempo_s", "mean"),
        ultima_obs=("t_inicio", "max")
    ).reset_index()

    # Convertir valores NaN en None para SQLite
    g = g.astype(object).where(pd.notna(g), None)

    # Guardar los perfiles calculados
    con.executemany(
        "INSERT INTO perfiles VALUES (?,?,?,?,?,?,?,?)",
        g[[
            "edge_id",
            "dia_semana",
            "hora",
            "n",
            "vel_media",
            "vel_desv",
            "tiempo_medio_s",
            "ultima_obs"
        ]].values.tolist()
    )

    con.commit()

    return len(g)


# ==========================================================
# CALCULAR VELOCIDADES DE REFERENCIA
# ==========================================================

def recalcular_referencias(con):

    con.execute("DELETE FROM referencias")

    filas = []

    aristas = con.execute(
        "SELECT edge_id, tipo FROM aristas"
    ).fetchall()

    for a in aristas:

        vels = [
            r[0]
            for r in con.execute(
                "SELECT velocidad_kmh FROM observaciones "
                "WHERE edge_id=?",
                (a["edge_id"],)
            )
        ]

        # Si existen suficientes observaciones
        if len(vels) >= config.MIN_OBS_REFERENCIA:

            referencia = float(
                np.percentile(vels, config.PERCENTIL_REF)
            )

            filas.append((
                a["edge_id"],
                referencia,
                len(vels),
                f"p{config.PERCENTIL_REF}"
            ))

        # Si todavía existen pocos datos
        else:

            tipo = (a["tipo"] or "").split(" / ")[0]

            referencia = config.REF_POR_TIPO.get(
                tipo,
                config.REF_DEFECTO
            )

            filas.append((
                a["edge_id"],
                referencia,
                len(vels),
                "por_tipo"
            ))

    con.executemany(
        "INSERT INTO referencias VALUES (?,?,?,?)",
        filas
    )

    con.commit()

    return len(filas)


# ==========================================================
# CLASIFICAR EL ESTADO DEL TRÁFICO
# ==========================================================

def clasificar(vel_media, vel_ref, n):

    if not n:
        return "sin_datos"

    if n < config.MIN_OBS_FRANJA or not vel_ref:
        return "insuficiente"

    r = vel_media / vel_ref

    if r >= config.UMBRAL_NORMAL:
        return "normal"

    if r >= config.UMBRAL_LENTA:
        return "lenta"

    return "muy_lenta"


# ==========================================================
# EJECUCIÓN PRINCIPAL
# ==========================================================

if __name__ == "__main__":

    con = db.conectar()

    try:
        print("Perfiles:", recalcular_perfiles(con))
        print("Referencias:", recalcular_referencias(con))
    finally:
        con.close()