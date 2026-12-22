"""Recepción idempotente y confirmación verificable de recorridos."""

import logging

from . import config, db

log = logging.getLogger("puno.sync")


def recibir(con, rec: dict, dispositivo: str, ip: str = "", origen: str = "app", fuente_id: str = None) -> tuple[int, dict]:
    """Guarda un recorrido y devuelve (código HTTP, confirmación).

    La confirmación solo es positiva si el servidor tiene exactamente los
    mismos puntos que el teléfono (misma cantidad y mismo SHA-256).
    """
    rec = dict(rec)
    rec["dispositivo"] = dispositivo
    puntos = rec["puntos"]

    if rec.get("n_puntos") is not None and rec["n_puntos"] != len(puntos):
        _anotar(con, dispositivo, rec["id"], "rechazado", len(puntos), "n_puntos no coincide", ip)
        return 422, {"ok": False, "id": rec["id"], "estado": "rechazado",
                     "detalle": f"Se declararon {rec['n_puntos']} puntos y llegaron {len(puntos)}"}

    if rec.get("simulado") and not config.PERMITIR_SIMULADOS:
        _anotar(con, dispositivo, rec["id"], "rechazado", len(puntos), "simulado en base real", ip)
        return 422, {"ok": False, "id": rec["id"], "estado": "rechazado",
                     "detalle": "La base real no acepta recorridos simulados"}

    cs_cliente = (rec.get("checksum") or "").lower()
    cs_recibido = db.checksum_puntos(puntos)
    if cs_cliente and cs_cliente != cs_recibido:
        _anotar(con, dispositivo, rec["id"], "rechazado", len(puntos), "checksum de transporte", ip)
        return 422, {"ok": False, "id": rec["id"], "estado": "rechazado", "checksum_servidor": cs_recibido,
                     "detalle": "La suma de verificación no coincide: los datos se alteraron en el envío"}

    nuevo = db.guardar_recorrido(con, rec, origen=origen, fuente_id=fuente_id)
    guardado = db.checksum_guardado(con, rec["id"])
    n_guardados = con.execute("SELECT COUNT(*) FROM puntos WHERE recorrido_id=?", (rec["id"],)).fetchone()[0]
    fila = con.execute("SELECT dispositivo, recibido_en FROM recorridos WHERE id=?", (rec["id"],)).fetchone()

    if not nuevo and (guardado != cs_recibido or (fila["dispositivo"] or dispositivo) != dispositivo):
        _anotar(con, dispositivo, rec["id"], "conflicto", len(puntos), "id existente con otros datos", ip)
        return 409, {"ok": False, "id": rec["id"], "estado": "conflicto",
                     "detalle": "Ya existe un recorrido con ese identificador y datos distintos"}

    coincide = guardado == cs_recibido and n_guardados == len(puntos)
    con.execute("UPDATE dispositivos SET ultimo_envio=? WHERE id=?", (db.ahora_iso(), dispositivo))
    con.commit()
    _anotar(con, dispositivo, rec["id"], "nuevo" if nuevo else "duplicado", len(puntos), None, ip)
    log.info("Recorrido %s de %s: %s (%d puntos)", rec["id"], dispositivo, "nuevo" if nuevo else "duplicado", len(puntos))
    return 200, {
        "ok": True,
        "id": rec["id"],
        "estado": "nuevo" if nuevo else "duplicado",
        "duplicado": not nuevo,
        "puntos": len(puntos),
        "puntos_recibidos": len(puntos),
        "puntos_guardados": n_guardados,
        "checksum_servidor": guardado,
        "checksum_coincide": coincide,
        "confirmado": coincide,
        "recibido_en": fila["recibido_en"],
    }


def verificacion(con, rec_id: str, dispositivo: str) -> dict:
    fila = con.execute("SELECT dispositivo, n_puntos, recibido_en FROM recorridos WHERE id=?", (rec_id,)).fetchone()
    if not fila or (fila["dispositivo"] and fila["dispositivo"] != dispositivo):
        return {"id": rec_id, "existe": False}
    n = con.execute("SELECT COUNT(*) FROM puntos WHERE recorrido_id=?", (rec_id,)).fetchone()[0]
    return {"id": rec_id, "existe": True, "puntos_guardados": n,
            "checksum_servidor": db.checksum_guardado(con, rec_id), "recibido_en": fila["recibido_en"]}


def _anotar(con, dispositivo, rec_id, resultado, n, detalle, ip):
    con.execute(
        "INSERT INTO envios(t, dispositivo_id, recorrido_id, resultado, n_puntos, detalle, ip) VALUES (?,?,?,?,?,?,?)",
        (db.ahora_iso(), dispositivo, rec_id, resultado, n, detalle, ip),
    )
    con.commit()
