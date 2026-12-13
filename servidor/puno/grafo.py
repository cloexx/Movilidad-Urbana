"""Descarga el grafo vial desde OpenStreetMap y lo guarda en SQLite."""

import argparse

import osmnx as ox

from . import config, db


# Convertir atributos de OpenStreetMap a texto
def _texto(valor):

    if isinstance(valor, list):
        return " / ".join(str(v) for v in valor)

    if valor is None or (isinstance(valor, float) and valor != valor):
        return None

    return str(valor)


# Descargar el grafo vial
def descargar(lat, lon, radio):

    G = ox.graph_from_point(
        (lat, lon),
        dist=radio,
        network_type="drive"
    )

    return aristas_desde_grafo(G)


# Extraer las aristas del grafo
def aristas_desde_grafo(G):

    # Convertir el grafo dirigido en no dirigido
    G = ox.convert.to_undirected(G)

    aristas = ox.graph_to_gdfs(
        G,
        nodes=False,
        fill_edge_geometry=True
    )

    filas = []

    for (u, v, k), a in aristas.iterrows():

        filas.append((
            f"{u}-{v}-{k}",
            int(u),
            int(v),
            _texto(a.get("name")),
            _texto(a.get("highway")),
            float(a["length"]),
            a["geometry"].wkt
        ))

    return filas


# Guardar las aristas en SQLite
def guardar_aristas(con, filas):

    if not filas:
        raise ValueError("El grafo no contiene aristas")

    with con:

        for tabla in ("observaciones", "perfiles", "referencias", "anomalias"):
            if con.execute(f"SELECT 1 FROM {tabla} LIMIT 1").fetchone():
                raise RuntimeError(
                    "Ya existen datos procesados. "
                    "No se puede reemplazar el grafo directamente."
                )

        con.execute("DELETE FROM aristas")

        con.executemany(
            "INSERT INTO aristas VALUES (?,?,?,?,?,?,?)",
            filas
        )


# Función principal
def main():

    ap = argparse.ArgumentParser(
        description="Descarga el grafo de la zona piloto"
    )

    ap.add_argument(
        "--lat",
        type=float,
        default=config.CENTRO[0]
    )

    ap.add_argument(
        "--lon",
        type=float,
        default=config.CENTRO[1]
    )

    ap.add_argument(
        "--radio",
        type=int,
        default=config.RADIO_M
    )

    a = ap.parse_args()

    print("Descargando grafo desde OpenStreetMap...")
    print(f"Centro: ({a.lat}, {a.lon})")
    print(f"Radio: {a.radio} metros")

    filas = descargar(a.lat, a.lon, a.radio)

    con = db.conectar()

    try:
        guardar_aristas(con, filas)
    finally:
        con.close()

    total_km = sum(f[5] for f in filas) / 1000

    print(
        f"Grafo guardado: {len(filas)} aristas, "
        f"{total_km:.1f} km de calles."
    )


if __name__ == "__main__":
    main()