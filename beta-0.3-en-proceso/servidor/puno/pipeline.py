"""Ejecuta todo el procesamiento de movilidad urbana."""

import sys
import threading
import time

from . import anomalias, db, exportar, perfiles, procesar

CANDADO = threading.Lock()


def ejecutar(con, todo=False):
    """Procesa los recorridos pendientes (uno a la vez en todo el servidor)."""
    with CANDADO:
        t0 = time.time()
        res = _ejecutar(con, todo)
        res["segundos"] = round(time.time() - t0, 2)
        db.registrar(con, "proceso", f"Pipeline: {res['recorridos_procesados']} recorridos, "
                     f"{res['observaciones_nuevas']} observaciones, {res['anomalias']} anomalías")
        return res


def _ejecutar(con, todo=False):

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