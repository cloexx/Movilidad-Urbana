"""Ejecuta todo el procesamiento de movilidad urbana."""

import sys

from . import anomalias, db, exportar, perfiles, procesar


def ejecutar(con, todo=False):

    # Procesar los recorridos GPS
    recs = procesar.procesar_pendientes(
        con,
        todos=todo
    )

    return {
        "recorridos_procesados": len(recs),

        "observaciones_nuevas": sum(
            r["observaciones"] for r in recs
        ),

        "perfiles": perfiles.recalcular_perfiles(con),

        "referencias": perfiles.recalcular_referencias(con),

        "anomalias": anomalias.detectar(con),

        "exportados": exportar.exportar(con)
    }


if __name__ == "__main__":

    con = db.conectar()

    try:

        resultado = ejecutar(
            con,
            todo="--todo" in sys.argv
        )

        for clave, valor in resultado.items():
            print(f"{clave}: {valor}")

    finally:
        con.close()