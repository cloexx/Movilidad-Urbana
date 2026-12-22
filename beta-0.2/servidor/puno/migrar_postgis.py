"""Prepara la migración futura a PostgreSQL/PostGIS sin instalar nada ahora.

    python -m puno.migrar_postgis --salida migracion_postgis

Genera CSV con geometrías WKT y un script ``cargar.sql`` (\\copy) para
``despliegue/postgis/esquema_postgis.sql``. SQLite sigue siendo la base
principal; esto solo deja lista la ruta de crecimiento.
"""

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

from . import db


def _iso(ms):
    return None if ms is None else datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def exportar(salida: Path) -> dict:
    salida.mkdir(parents=True, exist_ok=True)
    con = db.conectar()
    cuentas = {}
    tablas = {
        "recorridos": ("SELECT id, dispositivo, inicio, fin, n_puntos, simulado, procesado, recibido_en, checksum, origen, "
                       "fuente_id, version_app, distancia_m, duracion_s, excluido, modo FROM recorridos", None),
        "puntos": ("SELECT id, recorrido_id, lon, lat, altitud, velocidad, precision_gps, rumbo, timestamp, valido FROM puntos",
                   lambda r: [r[0], r[1], f"SRID=4326;POINT({r[2]} {r[3]})", r[4], r[5], r[6], r[7], _iso(r[8]), bool(r[9])]),
        "nodos": ("SELECT node_id, lon, lat, grado, interseccion FROM nodos",
                  lambda r: [r[0], f"SRID=4326;POINT({r[1]} {r[2]})", r[3], bool(r[4])]),
        "aristas": ("SELECT edge_id, u, v, nombre, tipo, longitud_m, geometria FROM aristas",
                    lambda r: [*r[:6], "SRID=4326;" + r[6]]),
        "observaciones": ("SELECT id, recorrido_id, edge_id, t_inicio, t_fin, n_puntos, velocidad_kmh, dia_semana, hora, simulado FROM observaciones",
                          lambda r: [r[0], r[1], r[2], _iso(r[3]), _iso(r[4]), *r[5:9], bool(r[9])]),
    }
    columnas = {
        "recorridos": "id, dispositivo, inicio, fin, n_puntos, simulado, procesado, recibido_en, checksum, origen, fuente_id, version_app, distancia_m, duracion_s, excluido, modo",
        "puntos": "id, recorrido_id, geom, altitud, velocidad, precision_gps, rumbo, ts, valido",
        "nodos": "node_id, geom, grado, interseccion",
        "aristas": "edge_id, u, v, nombre, tipo, longitud_m, geom",
        "observaciones": "id, recorrido_id, edge_id, t_inicio, t_fin, n_puntos, velocidad_kmh, dia_semana, hora, simulado",
    }
    for tabla, (sql, fn) in tablas.items():
        with open(salida / f"{tabla}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            n = 0
            for r in con.execute(sql):
                fila = list(r)
                if tabla == "recorridos":
                    fila[5], fila[6], fila[14] = bool(fila[5]), bool(fila[6]), bool(fila[14])
                w.writerow(fn(r) if fn else fila)
                n += 1
            cuentas[tabla] = n
    con.close()
    orden = ["recorridos", "nodos", "aristas", "puntos", "observaciones"]
    (salida / "cargar.sql").write_text(
        "\n".join(f"\\copy {t}({columnas[t]}) FROM '{t}.csv' WITH (FORMAT csv)" for t in orden) + "\n", encoding="utf-8")
    return cuentas


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="migracion_postgis")
    a = ap.parse_args()
    print(exportar(Path(a.salida)))
