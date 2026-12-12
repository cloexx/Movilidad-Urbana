"""Base de datos SQLite: conexión, tablas y guardado de recorridos."""

import sqlite3
from datetime import datetime

from . import config
ESQUEMA = """
CREATE TABLE IF NOT EXISTS recorridos(
    id TEXT PRIMARY KEY,
    dispositivo TEXT,
    inicio INTEGER NOT NULL,
    fin INTEGER,
    n_puntos INTEGER,
    simulado INTEGER NOT NULL DEFAULT 0,
    procesado INTEGER NOT NULL DEFAULT 0,
    recibido_en TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS puntos(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorrido_id TEXT NOT NULL REFERENCES recorridos(id) ON DELETE CASCADE,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    altitud REAL,
    velocidad REAL,
    precision_gps REAL,
    rumbo REAL,
    timestamp INTEGER NOT NULL,
    valido INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS ix_puntos_rec
ON puntos(recorrido_id, timestamp);
CREATE TABLE IF NOT EXISTS aristas(
    edge_id TEXT PRIMARY KEY,
    u INTEGER NOT NULL,
    v INTEGER NOT NULL,
    nombre TEXT,
    tipo TEXT,
    longitud_m REAL NOT NULL,
    geometria TEXT NOT NULL
);
"""
def conectar() -> sqlite3.Connection:
    config.DATOS.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(
        config.DB_PATH,
        check_same_thread=False
    )

    con.row_factory = sqlite3.Row

    con.execute("PRAGMA foreign_keys = ON")

    con.executescript(ESQUEMA)

    return con