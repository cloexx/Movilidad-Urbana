"""Detección de posibles anomalías en el tráfico vehicular."""

import statistics

from . import config, db


def detectar(con):

    con.execute("DELETE FROM anomalias")

    obs = con.execute(
        "SELECT id, edge_id, t_inicio, hora, "
        "velocidad_kmh, simulado "
        "FROM observaciones ORDER BY t_inicio"
    ).fetchall()

    halladas = 0

    for o in obs:

        # Obtener las horas cercanas a la observación
        horas = [
            (o["hora"] + d) % 24
            for d in range(
                -config.VENTANA_HORAS,
                config.VENTANA_HORAS + 1
            )
        ]

        marcas = ",".join("?" * len(horas))

        # Consultar el historial de la misma arista
        hist = [
            r[0]
            for r in con.execute(
                f"SELECT velocidad_kmh FROM observaciones "
                f"WHERE edge_id=? AND t_inicio<? "
                f"AND hora IN ({marcas}) AND simulado=?",
                (
                    o["edge_id"],
                    o["t_inicio"],
                    *horas,
                    o["simulado"]
                )
            )
        ]

        # Comprobar que exista suficiente historial
        if len(hist) < config.MIN_OBS_HISTORIAL:
            continue

        media = statistics.fmean(hist)
        desv = statistics.stdev(hist)

        # Evitar división entre cero
        if media <= 0:
            continue

        # Calcular la variación de velocidad
        variacion = (
            o["velocidad_kmh"] - media
        ) / media

        # Calcular la puntuación Z
        z = (
            (o["velocidad_kmh"] - media) / desv
            if desv > 0
            else float("-inf")
        )

        # Comprobar los criterios de anomalía
        if (
            variacion <= -config.CAIDA_MIN
            and z <= -config.Z_MIN
        ):

            con.execute(
                "INSERT INTO anomalias"
                "(observacion_id, edge_id, t, vel_obs, "
                "vel_hist, desv_hist, n_hist, "
                "variacion_pct, z, simulado) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    o["id"],
                    o["edge_id"],
                    o["t_inicio"],
                    o["velocidad_kmh"],
                    round(media, 2),
                    round(desv, 2),
                    len(hist),
                    round(variacion * 100, 1),
                    None if desv == 0 else round(z, 2),
                    o["simulado"]
                )
            )

            halladas += 1

    con.commit()

    return halladas


if __name__ == "__main__":

    con = db.conectar()

    try:
        print("Posibles anomalias:", detectar(con))
    finally:
        con.close()