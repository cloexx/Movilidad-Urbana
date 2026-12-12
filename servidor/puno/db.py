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
CREATE TABLE IF NOT EXISTS observaciones(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorrido_id TEXT NOT NULL REFERENCES recorridos(id) ON DELETE CASCADE,
    edge_id TEXT NOT NULL REFERENCES aristas(edge_id),
    t_inicio INTEGER NOT NULL,
    t_fin INTEGER NOT NULL,
    n_puntos INTEGER NOT NULL,
    velocidad_kmh REAL NOT NULL,
    dia_semana INTEGER NOT NULL,
    hora INTEGER NOT NULL,
    simulado INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_obs_edge
ON observaciones(edge_id, hora);

CREATE TABLE IF NOT EXISTS perfiles(
    edge_id TEXT NOT NULL,
    dia_semana INTEGER NOT NULL,
    hora INTEGER NOT NULL,
    n INTEGER NOT NULL,
    vel_media REAL,
    vel_desv REAL,
    tiempo_medio_s REAL,
    ultima_obs INTEGER,
    PRIMARY KEY(edge_id, dia_semana, hora)
);

CREATE TABLE IF NOT EXISTS referencias(
    edge_id TEXT PRIMARY KEY,
    vel_ref REAL NOT NULL,
    n INTEGER NOT NULL,
    metodo TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS anomalias(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    observacion_id INTEGER UNIQUE REFERENCES observaciones(id) ON DELETE CASCADE,
    edge_id TEXT NOT NULL,
    t INTEGER NOT NULL,
    vel_obs REAL,
    vel_hist REAL,
    desv_hist REAL,
    n_hist INTEGER,
    variacion_pct REAL,
    z REAL,
    simulado INTEGER NOT NULL DEFAULT 0,
    estado TEXT NOT NULL DEFAULT 'posible'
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