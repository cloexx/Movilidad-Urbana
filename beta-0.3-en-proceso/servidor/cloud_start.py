"""Entrypoint for the Railway pilot, independent of Windows and GitHub."""
import json
import os
from pathlib import Path


def configure():
    os.environ["PUNO_HOST"] = "0.0.0.0"
    os.environ["PUNO_PUERTO"] = os.getenv("PORT", "8001")
    os.environ["PUNO_PANEL_SOLO_LOCAL"] = "0"
    os.environ["PUNO_TUNEL"] = "no"
    os.environ["PUNO_PERMITIR_SIMULADOS"] = "0"
    volume = os.getenv("RAILWAY_VOLUME_MOUNT_PATH")
    if os.getenv("RAILWAY_ENVIRONMENT_ID") and not volume:
        raise RuntimeError("Railway requires a persistent volume before startup")
    if volume:
        os.environ["PUNO_DATOS"] = volume
    if not os.getenv("PUNO_DATOS"):
        raise RuntimeError("PUNO_DATOS must identify persistent data storage")
    if os.getenv("RAILWAY_PUBLIC_DOMAIN"):
        os.environ["PUNO_URL_PUBLICA"] = "https://" + os.environ["RAILWAY_PUBLIC_DOMAIN"]
    for name in ("PUNO_API_KEY", "PUNO_SECRETO"):
        if len(os.getenv(name, "")) < 32:
            raise RuntimeError(f"Configure a strong secret for {name}")
    if not os.getenv("PUNO_ADMIN_CLAVE_HASH", "").startswith("pbkdf2$"):
        raise RuntimeError("Configure PUNO_ADMIN_CLAVE_HASH before exposing the service")


def seed_graph():
    from puno import db, grafo
    con = db.conectar()
    try:
        if not con.execute("SELECT 1 FROM aristas LIMIT 1").fetchone():
            graph = json.loads(Path(__file__).with_name("grafo_osm.json").read_text(encoding="utf-8"))
            grafo.guardar_aristas(con, graph["aristas"], graph["nodos"])
        return con.execute("SELECT COUNT(*) FROM aristas").fetchone()[0]
    finally:
        con.close()


def main():
    configure()
    seed_graph()
    from puno.servidor import main as start
    start()


if __name__ == "__main__":
    main()
