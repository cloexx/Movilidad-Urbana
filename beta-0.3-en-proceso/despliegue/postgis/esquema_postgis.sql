-- Esquema equivalente en PostgreSQL + PostGIS (migración futura, opcional).
-- Uso:  psql -d puno -f esquema_postgis.sql  y luego  psql -d puno -f cargar.sql
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS recorridos(
  id TEXT PRIMARY KEY, dispositivo TEXT, inicio BIGINT NOT NULL, fin BIGINT, n_puntos INTEGER,
  simulado BOOLEAN NOT NULL DEFAULT FALSE, procesado BOOLEAN NOT NULL DEFAULT FALSE, recibido_en TIMESTAMPTZ NOT NULL,
  checksum TEXT, origen TEXT, fuente_id TEXT, version_app TEXT, distancia_m DOUBLE PRECISION,
  duracion_s DOUBLE PRECISION, excluido BOOLEAN NOT NULL DEFAULT FALSE, modo TEXT);

CREATE TABLE IF NOT EXISTS puntos(
  id BIGINT PRIMARY KEY, recorrido_id TEXT NOT NULL REFERENCES recorridos(id) ON DELETE CASCADE,
  geom GEOMETRY(Point, 4326) NOT NULL, altitud DOUBLE PRECISION, velocidad DOUBLE PRECISION,
  precision_gps DOUBLE PRECISION, rumbo DOUBLE PRECISION, ts TIMESTAMPTZ NOT NULL, valido BOOLEAN NOT NULL);
CREATE INDEX IF NOT EXISTS ix_puntos_geom ON puntos USING GIST(geom);
CREATE INDEX IF NOT EXISTS ix_puntos_rec ON puntos(recorrido_id, ts);

CREATE TABLE IF NOT EXISTS nodos(node_id BIGINT PRIMARY KEY, geom GEOMETRY(Point, 4326) NOT NULL, grado INTEGER, interseccion BOOLEAN);
CREATE INDEX IF NOT EXISTS ix_nodos_geom ON nodos USING GIST(geom);

CREATE TABLE IF NOT EXISTS aristas(
  edge_id TEXT PRIMARY KEY, u BIGINT NOT NULL, v BIGINT NOT NULL, nombre TEXT, tipo TEXT,
  longitud_m DOUBLE PRECISION NOT NULL, geom GEOMETRY(LineString, 4326) NOT NULL);
CREATE INDEX IF NOT EXISTS ix_aristas_geom ON aristas USING GIST(geom);

CREATE TABLE IF NOT EXISTS observaciones(
  id BIGINT PRIMARY KEY, recorrido_id TEXT REFERENCES recorridos(id) ON DELETE CASCADE, edge_id TEXT REFERENCES aristas(edge_id),
  t_inicio TIMESTAMPTZ NOT NULL, t_fin TIMESTAMPTZ NOT NULL, n_puntos INTEGER, velocidad_kmh DOUBLE PRECISION,
  dia_semana SMALLINT, hora SMALLINT, simulado BOOLEAN);
CREATE INDEX IF NOT EXISTS ix_obs_edge ON observaciones(edge_id, hora);
