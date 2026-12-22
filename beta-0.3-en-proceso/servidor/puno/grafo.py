"""Descarga el grafo vial desde OpenStreetMap y lo guarda en SQLite."""

import argparse

from . import config, db


def _ox():
    # Importación diferida: osmnx solo se necesita para descargar el grafo.
    import osmnx as ox
    ox.settings.cache_folder = str(config.SERVIDOR / "cache")
    ox.settings.use_cache = True
    return ox


# Convertir atributos de OpenStreetMap a texto
def _texto(valor):

    if isinstance(valor, list):
        return " / ".join(str(v) for v in valor)

    if valor is None or (isinstance(valor, float) and valor != valor):
        return None

    return str(valor)


# Descargar el grafo vial
def descargar(lat, lon, radio):

    ox = _ox()
    G = ox.graph_from_point(
        (lat, lon),
        dist=radio,
        network_type="drive"
    )

    return aristas_desde_grafo(G), nodos_desde_grafo(G)


# Extraer los nodos (intersecciones y extremos de vía)
def nodos_desde_grafo(G):
    ox = _ox()
    Gu = ox.convert.to_undirected(G)
    filas = []
    for n, d in Gu.nodes(data=True):
        grado = int(d.get("street_count") or Gu.degree(n))
        filas.append((int(n), float(d["y"]), float(d["x"]), grado, int(grado >= 3)))
    return filas


# Extraer las aristas del grafo
def aristas_desde_grafo(G):

    ox = _ox()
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
def guardar_aristas(con, filas, nodos=None):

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

        con.execute("DELETE FROM nodos")
        if nodos:
            con.executemany("INSERT INTO nodos VALUES (?,?,?,?,?)", nodos)

    if not nodos:
        from . import nodos as modulo_nodos
        modulo_nodos.derivar_nodos(con)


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

    filas, nodos = descargar(a.lat, a.lon, a.radio)

    con = db.conectar()

    try:
        guardar_aristas(con, filas, nodos)
    finally:
        con.close()

    total_km = sum(f[5] for f in filas) / 1000

    print(
        f"Grafo guardado: {len(filas)} aristas, "
        f"{len(nodos)} nodos, {total_km:.1f} km de calles."
    )


if __name__ == "__main__":
    main()