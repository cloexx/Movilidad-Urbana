"""Base de datos SQLite: conexión, esquema, migraciones y guardado de recorridos.

Principio del artículo: los puntos crudos nunca se modifican; todo lo
calculado (observaciones, perfiles, referencias, anomalías) puede borrarse
y regenerarse.
"""

import hashlib
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from . import config

ESQUEMA_VERSION = 2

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
CREATE INDEX IF NOT EXISTS ix_puntos_rec ON puntos(recorrido_id, timestamp);

CREATE TABLE IF NOT EXISTS aristas(
    edge_id TEXT PRIMARY KEY,
    u INTEGER NOT NULL,
    v INTEGER NOT NULL,
    nombre TEXT,
    tipo TEXT,
    longitud_m REAL NOT NULL,
    geometria TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS nodos(
    node_id INTEGER PRIMARY KEY,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    grado INTEGER NOT NULL DEFAULT 0,
    interseccion INTEGER NOT NULL DEFAULT 0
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
CREATE INDEX IF NOT EXISTS ix_obs_edge ON observaciones(edge_id, hora);
CREATE INDEX IF NOT EXISTS ix_obs_t ON observaciones(t_inicio);
CREATE INDEX IF NOT EXISTS ix_obs_rec ON observaciones(recorrido_id);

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

-- Revisión manual de anomalías (sobrevive al recálculo).
CREATE TABLE IF NOT EXISTS revision_anomalias(
    observacion_id INTEGER PRIMARY KEY,
    estado TEXT NOT NULL,
    nota TEXT,
    revisado_en TEXT NOT NULL
);

-- Dispositivos seudónimos (nunca IMEI ni número telefónico).
CREATE TABLE IF NOT EXISTS dispositivos(
    id TEXT PRIMARY KEY,
    token_hash TEXT,
    tipo_vehiculo TEXT,
    modelo TEXT,
    version_app TEXT,
    android_sdk INTEGER,
    consentimiento_version INTEGER,
    consentimiento_fecha INTEGER,
    registrado_en TEXT NOT NULL,
    ultimo_heartbeat TEXT,
    ultimo_envio TEXT,
    en_recorrido INTEGER NOT NULL DEFAULT 0,
    pendientes_reportados INTEGER,
    bateria INTEGER,
    habilitado INTEGER NOT NULL DEFAULT 1,
    origen TEXT NOT NULL DEFAULT 'app'
);

-- Datos personales separados del dataset (no se exportan nunca).
CREATE TABLE IF NOT EXISTS participantes(
    dispositivo_id TEXT PRIMARY KEY REFERENCES dispositivos(id) ON DELETE CASCADE,
    alias TEXT,
    codigo TEXT,
    contacto TEXT,
    nota TEXT
);

CREATE TABLE IF NOT EXISTS heartbeats(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dispositivo_id TEXT NOT NULL,
    t TEXT NOT NULL,
    en_recorrido INTEGER NOT NULL DEFAULT 0,
    pendientes INTEGER,
    bateria INTEGER,
    version_app TEXT
);
CREATE INDEX IF NOT EXISTS ix_hb_disp ON heartbeats(dispositivo_id, t);

-- Bitácora de cada intento de envío recibido.
CREATE TABLE IF NOT EXISTS envios(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    t TEXT NOT NULL,
    dispositivo_id TEXT,
    recorrido_id TEXT,
    resultado TEXT NOT NULL,
    n_puntos INTEGER,
    detalle TEXT,
    ip TEXT
);
CREATE INDEX IF NOT EXISTS ix_envios_t ON envios(t);

-- Fuentes externas (taxis, transporte, turismo, otros recolectores).
CREATE TABLE IF NOT EXISTS fuentes(
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    tipo TEXT NOT NULL,
    clave_hash TEXT NOT NULL,
    creada_en TEXT NOT NULL,
    activa INTEGER NOT NULL DEFAULT 1,
    descripcion TEXT
);

CREATE TABLE IF NOT EXISTS sesiones(
    token_hash TEXT PRIMARY KEY,
    usuario TEXT NOT NULL,
    expira INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS bitacora(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    t TEXT NOT NULL,
    tipo TEXT NOT NULL,
    mensaje TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta(
    clave TEXT PRIMARY KEY,
    valor TEXT
);
"""

# Columnas añadidas a tablas de la versión 1 (migración no destructiva).
COLUMNAS_NUEVAS = {
    "recorridos": [
        ("checksum", "TEXT"),
        ("origen", "TEXT NOT NULL DEFAULT 'app'"),
        ("fuente_id", "TEXT"),
        ("version_app", "TEXT"),
        ("distancia_m", "REAL"),
        ("duracion_s", "REAL"),
        ("excluido", "INTEGER NOT NULL DEFAULT 0"),
        ("modo", "TEXT"),
    ],
}

INDICES_POST = """
CREATE INDEX IF NOT EXISTS ix_rec_disp ON recorridos(dispositivo, inicio);
CREATE INDEX IF NOT EXISTS ix_rec_inicio ON recorridos(inicio);
"""


def ahora_iso() -> str:
    return datetime.now(timezone.utc).astimezone(config.ZONA_HORARIA).isoformat(timespec="seconds")


def migrar(con: sqlite3.Connection) -> None:
    con.executescript(ESQUEMA)
    for tabla, cols in COLUMNAS_NUEVAS.items():
        existentes = {r[1] for r in con.execute(f"PRAGMA table_info({tabla})")}
        for nombre, tipo in cols:
            if nombre not in existentes:
                con.execute(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}")
    con.executescript(INDICES_POST)
    con.execute(
        "INSERT INTO meta(clave, valor) VALUES('esquema', ?) "
        "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor",
        (str(ESQUEMA_VERSION),),
    )
    con.commit()


def conectar(ruta: Optional[Path] = None) -> sqlite3.Connection:
    ruta = Path(ruta or config.DB_PATH)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, check_same_thread=False, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA busy_timeout = 30000")
    migrar(con)
    return con


def registrar(con, tipo: str, mensaje: str) -> None:
    con.execute(
        "INSERT INTO bitacora(t, tipo, mensaje) VALUES (?,?,?)",
        (ahora_iso(), tipo, mensaje[:2000]),
    )
    con.commit()


# ==========================================================
# SUMA DE VERIFICACIÓN DE UN RECORRIDO
# ==========================================================

def _e7(valor: float) -> int:
    """Coordenada en enteros de 1e-7 grados, igual que Math.round en Kotlin."""
    return int(math.floor(float(valor) * 1e7 + 0.5))


def checksum_puntos(puntos) -> str:
    """SHA-256 de la secuencia canónica ``timestamp:lat_e7:lon_e7``.

    La app Android calcula exactamente la misma cadena antes de enviar,
    lo que permite confirmar que el servidor guardó todos los puntos.
    """
    h = hashlib.sha256()
    for i, p in enumerate(puntos):
        if i:
            h.update(b"\n")
        h.update(f"{int(p['timestamp'])}:{_e7(p['lat'])}:{_e7(p['lon'])}".encode())
    return h.hexdigest()


def checksum_guardado(con, rec_id: str) -> Optional[str]:
    fila = con.execute("SELECT checksum FROM recorridos WHERE id=?", (rec_id,)).fetchone()
    if not fila:
        return None
    if fila["checksum"]:
        return fila["checksum"]
    pts = con.execute(
        "SELECT lat, lon, timestamp FROM puntos WHERE recorrido_id=? ORDER BY id",
        (rec_id,),
    ).fetchall()
    cs = checksum_puntos([dict(p) for p in pts])
    con.execute("UPDATE recorridos SET checksum=? WHERE id=?", (cs, rec_id))
    con.commit()
    return cs


def _distancia_m(puntos) -> float:
    total = 0.0
    for a, b in zip(puntos, puntos[1:]):
        la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
        d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        total += 2 * 6371000 * math.asin(min(1.0, math.sqrt(d)))
    return total


# ==========================================================
# ALMACENAMIENTO DE RECORRIDOS GPS
# ==========================================================

def guardar_recorrido(con, rec: dict, origen: str = "app", fuente_id: Optional[str] = None) -> bool:
    """Guarda un recorrido y sus puntos GPS en una sola transacción.

    Devuelve False si el recorrido ya existe (idempotente: no duplica).
    """
    if con.execute("SELECT 1 FROM recorridos WHERE id=?", (rec["id"],)).fetchone():
        return False

    puntos = rec["puntos"]
    cs = checksum_puntos(puntos)
    ordenados = sorted(puntos, key=lambda p: p["timestamp"])
    duracion = (ordenados[-1]["timestamp"] - ordenados[0]["timestamp"]) / 1000 if puntos else 0

    con.commit()  # cerrar cualquier transacción previa
    try:
        con.execute(
            "INSERT INTO recorridos(id, dispositivo, inicio, fin, n_puntos, simulado, "
            "recibido_en, checksum, origen, fuente_id, version_app, distancia_m, duracion_s, modo)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                rec["id"],
                rec.get("dispositivo"),
                rec["inicio"],
                rec.get("fin"),
                len(puntos),
                int(bool(rec.get("simulado", False))),
                ahora_iso(),
                cs,
                origen,
                fuente_id,
                rec.get("version_app"),
                round(_distancia_m(ordenados), 1),
                duracion,
                rec.get("modo"),
            ),
        )
        con.executemany(
            "INSERT INTO puntos(recorrido_id, lat, lon, altitud, velocidad, "
            "precision_gps, rumbo, timestamp) VALUES (?,?,?,?,?,?,?,?)",
            [
                (
                    rec["id"], p["lat"], p["lon"], p.get("altitud"), p.get("velocidad"),
                    p.get("precision_gps"), p.get("rumbo"), p["timestamp"],
                )
                for p in puntos
            ],
        )
        guardados = con.execute(
            "SELECT COUNT(*) FROM puntos WHERE recorrido_id=?", (rec["id"],)
        ).fetchone()[0]
        if guardados != len(puntos):
            raise sqlite3.IntegrityError("Cantidad de puntos guardados no coincide")
        con.commit()
    except Exception:
        con.rollback()
        raise
    return True
