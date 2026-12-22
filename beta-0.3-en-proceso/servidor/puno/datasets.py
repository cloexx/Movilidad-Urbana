"""Consulta, filtrado y exportación de datasets (CSV, XLSX, JSON, GeoJSON).

Los datasets se organizan por fechas en ``datos/exportes/AAAA/MM`` y por
periodos en ``datos/exportes/periodos``. Las exportaciones anonimizadas
eliminan identificadores, redondean coordenadas y recortan los extremos de
cada recorrido para no revelar domicilios.
"""

import hashlib
import io
import json
import math
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
from shapely import wkt
from shapely.geometry import mapping

from . import config

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
TZ = "'-5 hours'"

# ----------------------------------------------------------
# Definición de cada dataset: SQL base, columnas, filtros
# ----------------------------------------------------------

DATASETS = {
    "observaciones": {
        "titulo": "Observaciones de velocidad por arista",
        "sql": (
            "SELECT o.id AS id_observacion, o.recorrido_id AS id_recorrido, r.dispositivo AS id_dispositivo, "
            "o.edge_id AS id_arista, a.nombre AS nombre_calle, a.tipo AS tipo_via, "
            f"datetime(o.t_inicio/1000,'unixepoch',{TZ}) AS fecha_hora_local, "
            f"date(o.t_inicio/1000,'unixepoch',{TZ}) AS fecha, o.dia_semana, o.hora, "
            "ROUND(o.velocidad_kmh,2) AS velocidad_kmh, o.n_puntos AS puntos_gps, "
            "ROUND((o.t_fin-o.t_inicio)/1000.0,1) AS duracion_s, ROUND(a.longitud_m,1) AS longitud_arista_m, o.simulado, r.recibido_en "
            "FROM observaciones o JOIN aristas a USING(edge_id) LEFT JOIN recorridos r ON r.id=o.recorrido_id"
        ),
        "t": "o.t_inicio", "recorrido": "o.recorrido_id", "dispositivo": "r.dispositivo",
        "calle": ("a.nombre", "o.edge_id"), "vel": "o.velocidad_kmh", "hora": "o.hora", "dia": "o.dia_semana",
        "orden": "o.t_inicio", "privado": ["id_recorrido", "id_dispositivo"], "geo": "arista",
    },
    "puntos": {
        "titulo": "Puntos GPS crudos (sensible)",
        "sql": (
            "SELECT p.id AS id_punto, p.recorrido_id AS id_recorrido, r.dispositivo AS id_dispositivo, "
            f"datetime(p.timestamp/1000,'unixepoch',{TZ}) AS fecha_hora_local, p.timestamp AS timestamp_ms, "
            "p.lat AS latitud, p.lon AS longitud, p.altitud AS altitud_m, "
            "ROUND(p.velocidad*3.6,2) AS velocidad_kmh, p.precision_gps AS precision_m, p.rumbo AS rumbo_grados, "
            "p.valido, r.simulado, r.recibido_en FROM puntos p JOIN recorridos r ON r.id=p.recorrido_id"
        ),
        "t": "p.timestamp", "recorrido": "p.recorrido_id", "dispositivo": "r.dispositivo",
        "vel": "p.velocidad*3.6", "orden": "p.recorrido_id, p.timestamp",
        "privado": ["id_recorrido", "id_dispositivo"], "geo": "punto", "sensible": True,
    },
    "recorridos": {
        "titulo": "Recorridos recibidos",
        "sql": (
            "SELECT r.id AS id_recorrido, r.dispositivo AS id_dispositivo, "
            f"datetime(r.inicio/1000,'unixepoch',{TZ}) AS inicio_local, "
            f"datetime(r.fin/1000,'unixepoch',{TZ}) AS fin_local, r.n_puntos AS puntos_gps, "
            "ROUND(r.distancia_m,1) AS distancia_m, ROUND(r.duracion_s,1) AS duracion_s, r.modo AS modo_transporte, "
            "r.simulado, r.procesado, r.origen, r.recibido_en, r.checksum "
            "FROM recorridos r"
        ),
        "t": "r.inicio", "recorrido": "r.id", "dispositivo": "r.dispositivo", "orden": "r.inicio",
        "privado": ["id_recorrido", "id_dispositivo", "checksum"], "geo": "recorrido",
    },
    "perfiles": {
        "titulo": "Perfiles temporales por arista, día y hora",
        "sql": (
            "SELECT p.edge_id AS id_arista, a.nombre AS nombre_calle, a.tipo AS tipo_via, p.dia_semana, p.hora, "
            "p.n AS observaciones, ROUND(p.vel_media,2) AS velocidad_media_kmh, ROUND(p.vel_desv,2) AS desviacion_kmh, "
            "ROUND(p.tiempo_medio_s,1) AS tiempo_medio_s, "
            f"datetime(p.ultima_obs/1000,'unixepoch',{TZ}) AS ultima_observacion "
            "FROM perfiles p JOIN aristas a USING(edge_id)"
        ),
        "calle": ("a.nombre", "p.edge_id"), "hora": "p.hora", "dia": "p.dia_semana", "vel": "p.vel_media",
        "orden": "p.edge_id, p.dia_semana, p.hora", "geo": "arista",
    },
    "velocidades_calle": {
        "titulo": "Resumen agregado de velocidad por arista (anónimo)",
        "sql": (
            "SELECT o.edge_id AS id_arista, a.nombre AS nombre_calle, a.tipo AS tipo_via, ROUND(a.longitud_m,1) AS longitud_m, "
            "COUNT(*) AS observaciones, ROUND(AVG(o.velocidad_kmh),2) AS velocidad_media_kmh, "
            "ROUND(MIN(o.velocidad_kmh),2) AS velocidad_min_kmh, ROUND(MAX(o.velocidad_kmh),2) AS velocidad_max_kmh, "
            "ROUND(r.vel_ref,2) AS velocidad_referencia_kmh, r.metodo AS metodo_referencia, "
            f"MIN(date(o.t_inicio/1000,'unixepoch',{TZ})) AS primera_fecha, MAX(date(o.t_inicio/1000,'unixepoch',{TZ})) AS ultima_fecha "
            "FROM observaciones o JOIN aristas a USING(edge_id) LEFT JOIN referencias r USING(edge_id)"
        ),
        "t": "o.t_inicio", "calle": ("a.nombre", "o.edge_id"), "vel": "o.velocidad_kmh", "hora": "o.hora",
        "dia": "o.dia_semana", "agrupar": "o.edge_id", "orden": "observaciones DESC", "geo": "arista",
    },
    "anomalias": {
        "titulo": "Posibles anomalías (requieren verificación)",
        "sql": (
            "SELECT an.id AS id_anomalia, an.edge_id AS id_arista, a.nombre AS nombre_calle, "
            f"datetime(an.t/1000,'unixepoch',{TZ}) AS fecha_hora_local, an.vel_obs AS velocidad_observada_kmh, "
            "an.vel_hist AS velocidad_historica_kmh, an.desv_hist AS desviacion_historica_kmh, an.n_hist AS observaciones_historial, "
            "an.variacion_pct, an.z AS puntaje_z, COALESCE(rv.estado, an.estado) AS estado, rv.nota, an.simulado "
            "FROM anomalias an JOIN aristas a USING(edge_id) LEFT JOIN revision_anomalias rv ON rv.observacion_id=an.observacion_id"
        ),
        "t": "an.t", "calle": ("a.nombre", "an.edge_id"), "vel": "an.vel_obs", "orden": "an.t DESC", "geo": "arista",
    },
    "aristas": {
        "titulo": "Aristas (tramos de calle) de OpenStreetMap",
        "sql": "SELECT edge_id AS id_arista, u AS nodo_u, v AS nodo_v, nombre AS nombre_calle, tipo AS tipo_via, ROUND(longitud_m,2) AS longitud_m FROM aristas a",
        "calle": ("a.nombre", "a.edge_id"), "orden": "edge_id", "geo": "arista",
    },
    "nodos": {
        "titulo": "Nodos e intersecciones",
        "sql": "SELECT node_id AS id_nodo, lat AS latitud, lon AS longitud, grado, interseccion FROM nodos",
        "orden": "node_id", "geo": "punto_nodo",
    },
}



def _ms(fecha: str, fin: bool = False) -> int:
    d = datetime.fromisoformat(fecha).replace(tzinfo=config.ZONA_HORARIA)
    if fin and len(fecha) <= 10:
        d += timedelta(days=1)
    return int(d.timestamp() * 1000)


def construir(tipo: str, f: dict, incluir_simulados: bool = True):
    if tipo not in DATASETS:
        raise ValueError(f"Dataset desconocido: {tipo}")
    d = DATASETS[tipo]
    where, args = [], []
    if f.get("base_fecha")=="recepcion":
        if tipo in ("observaciones","puntos","recorridos"):
            col="substr(r.recibido_en,1,10)"
        elif tipo=="velocidades_calle":
            col="(SELECT substr(r.recibido_en,1,10) FROM recorridos r WHERE r.id=o.recorrido_id)"
        else:
            raise ValueError("Este dataset no tiene fecha de recepción.")
        for clave,op in (("desde",">="),("hasta","<=")):
            if f.get(clave):
                valor=datetime.fromisoformat(f[clave]).date().isoformat()
                where.append(f"{col} {op} ?");args.append(valor)
    elif f.get("desde") and d.get("t"):
        where.append(f"{d['t']} >= ?"); args.append(_ms(f["desde"]))
    if f.get("base_fecha")!="recepcion" and f.get("hasta") and d.get("t"):
        where.append(f"{d['t']} < ?"); args.append(_ms(f["hasta"], fin=True))
    if f.get("recorrido") and d.get("recorrido"):
        where.append(f"{d['recorrido']} = ?"); args.append(f["recorrido"])
    if f.get("dispositivo") and d.get("dispositivo"):
        where.append(f"{d['dispositivo']} = ?"); args.append(f["dispositivo"])
    if f.get("calle") and d.get("calle"):
        col_nombre, col_id = d["calle"]
        where.append(f"({col_nombre} LIKE ? OR {col_id} = ?)"); args += [f"%{f['calle']}%", f["calle"]]
    if f.get("vel_min") not in (None, "") and d.get("vel"):
        where.append(f"{d['vel']} >= ?"); args.append(float(f["vel_min"]))
    if f.get("vel_max") not in (None, "") and d.get("vel"):
        where.append(f"{d['vel']} <= ?"); args.append(float(f["vel_max"]))
    if f.get("hora") not in (None, "") and d.get("hora"):
        where.append(f"{d['hora']} = ?"); args.append(int(f["hora"]))
    if f.get("dia") not in (None, "") and d.get("dia"):
        where.append(f"{d['dia']} = ?"); args.append(int(f["dia"]))
    if not incluir_simulados and "simulado" in d["sql"] and tipo not in ("aristas", "nodos"):
        alias = {"observaciones": "o", "puntos": "r", "recorridos": "r", "anomalias": "an", "velocidades_calle": "o"}.get(tipo)
        if alias:
            where.append(f"{alias}.simulado = 0")
    sql = d["sql"]
    if where:
        sql += " WHERE " + " AND ".join(where)
    if d.get("agrupar"):
        sql += f" GROUP BY {d['agrupar']}"
    return sql, args


def consultar(con, tipo: str, f: dict, limite: int = 100, pagina: int = 1,
              orden: Optional[str] = None, desc: bool = False) -> dict:
    sql, args = construir(tipo, f)
    total = con.execute(f"SELECT COUNT(*) FROM ({sql})", args).fetchone()[0]
    cur = con.execute(f"SELECT * FROM ({sql}) LIMIT 0", args)
    columnas = [c[0] for c in cur.description]
    if orden and orden in columnas:
        sql_o = f"SELECT * FROM ({sql}) ORDER BY \"{orden}\" {'DESC' if desc else 'ASC'}"
    else:
        sql_o = f"{sql} ORDER BY {DATASETS[tipo]['orden']}"
    limite = max(1, min(int(limite), 1000))
    filas = con.execute(f"{sql_o} LIMIT ? OFFSET ?", args + [limite, (max(1, pagina) - 1) * limite]).fetchall()
    return {
        "tipo": tipo, "titulo": DATASETS[tipo]["titulo"], "total": total, "pagina": pagina,
        "limite": limite, "columnas": columnas, "filas": [list(r) for r in filas],
    }


# ----------------------------------------------------------
# ANONIMIZACIÓN
# ----------------------------------------------------------


def _hash_corto(valor) -> Optional[str]:
    if valor is None:
        return None
    return hashlib.sha256((config.API_KEY + str(valor)).encode()).hexdigest()[:12]


def _recortar_extremos(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina los primeros y últimos RECORTE_EXTREMOS_M de cada recorrido."""
    if df.empty or config.RECORTE_EXTREMOS_M <= 0:
        return df
    partes = []
    for _, g in df.sort_values(["id_recorrido", "timestamp_ms"]).groupby("id_recorrido", sort=False):
        lat = g["latitud"].to_numpy(); lon = g["longitud"].to_numpy()
        d = [0.0]
        for i in range(1, len(g)):
            dy = (lat[i] - lat[i - 1]) * 111320
            dx = (lon[i] - lon[i - 1]) * 111320 * math.cos(math.radians(lat[i]))
            d.append(d[-1] + math.hypot(dx, dy))
        tot = d[-1]
        mask = [(x >= config.RECORTE_EXTREMOS_M) and (x <= tot - config.RECORTE_EXTREMOS_M) for x in d]
        partes.append(g[mask])
    return pd.concat(partes) if partes else df.iloc[0:0]


def anonimizar(tipo: str, df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if tipo == "puntos":
        df = _recortar_extremos(df)
        df["latitud"] = df["latitud"].round(config.DECIMALES_ANONIMO)
        df["longitud"] = df["longitud"].round(config.DECIMALES_ANONIMO)
        df = df.drop(columns=["timestamp_ms", "id_punto"], errors="ignore")
        # Hora redondeada al cuarto de hora.
        if "fecha_hora_local" in df:
            df["fecha_hora_local"] = pd.to_datetime(df["fecha_hora_local"]).dt.floor("15min").astype(str)
    for col in DATASETS[tipo].get("privado", []):
        if col in df:
            if col == "id_recorrido":
                df[col] = df[col].map(_hash_corto)
            else:
                df = df.drop(columns=[col])
    return df


# ----------------------------------------------------------
# EXPORTACIÓN
# ----------------------------------------------------------


def dataframe(con, tipo: str, f: dict, anonimo: bool = False) -> pd.DataFrame:
    sql, args = construir(tipo, f, incluir_simulados=f.get("simulados", "1") != "0")
    df = pd.read_sql_query(f"{sql} ORDER BY {DATASETS[tipo]['orden']}", con, params=args)
    if "dia_semana" in df:
        df.insert(df.columns.get_loc("dia_semana") + 1, "nombre_dia", df["dia_semana"].map(lambda i: DIAS[int(i)] if pd.notna(i) else None))
    if anonimo:
        df = anonimizar(tipo, df)
    return df


def _geojson(con, tipo: str, df: pd.DataFrame) -> dict:
    geo = DATASETS[tipo].get("geo")
    feats = []
    if geo in ("arista",):
        col = "id_arista"
        geoms = {r["edge_id"]: r["geometria"] for r in con.execute("SELECT edge_id, geometria FROM aristas")}
        for rec in df.to_dict("records"):
            g = geoms.get(rec.get(col))
            if g:
                feats.append({"type": "Feature", "geometry": mapping(wkt.loads(g)), "properties": _limpio(rec)})
    elif geo in ("punto", "punto_nodo"):
        for rec in df.to_dict("records"):
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [rec["longitud"], rec["latitud"]]},
                          "properties": _limpio(rec)})
    elif geo == "recorrido":
        for rec in df.to_dict("records"):
            pts = con.execute("SELECT lon, lat FROM puntos WHERE recorrido_id=? AND valido=1 ORDER BY timestamp",
                              (rec["id_recorrido"],)).fetchall()
            if len(pts) >= 2:
                feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[p[0], p[1]] for p in pts]},
                              "properties": _limpio(rec)})
    else:
        raise ValueError("Este dataset no tiene geometría")
    return {"type": "FeatureCollection", "name": tipo, "features": feats}


def _limpio(rec: dict) -> dict:
    out = {}
    for k, v in rec.items():
        if isinstance(v, float) and math.isnan(v):
            v = None
        elif hasattr(v, "item"):
            v = v.item()
        out[k] = v
    return out


def serializar(con, tipo: str, df: pd.DataFrame, formato: str, filtros: dict, anonimo: bool) -> bytes:
    if formato == "csv":
        return df.to_csv(index=False).encode("utf-8-sig")
    if formato == "json":
        return json.dumps({
            "dataset": tipo, "titulo": DATASETS[tipo]["titulo"], "generado": datetime.now(config.ZONA_HORARIA).isoformat(timespec="seconds"),
            "filtros": filtros, "anonimizado": anonimo, "registros": len(df),
            "datos": [_limpio(r) for r in df.to_dict("records")],
        }, ensure_ascii=False, indent=1).encode("utf-8")
    if formato == "geojson":
        return json.dumps(_geojson(con, tipo, df), ensure_ascii=False).encode("utf-8")
    if formato == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            df.to_excel(xw, sheet_name=tipo[:31], index=False)
            pd.DataFrame({
                "campo": ["dataset", "descripción", "generado", "filtros", "anonimizado", "registros", "zona horaria"],
                "valor": [tipo, DATASETS[tipo]["titulo"], datetime.now(config.ZONA_HORARIA).isoformat(timespec="seconds"),
                          json.dumps(filtros, ensure_ascii=False), "sí" if anonimo else "no", len(df), "America/Lima (UTC-5)"],
            }).to_excel(xw, sheet_name="metadatos", index=False)
            ws = xw.sheets[tipo[:31]]
            for i, col in enumerate(df.columns, start=1):
                ancho = min(40, max(10, len(str(col)) + 2))
                ws.column_dimensions[ws.cell(1, i).column_letter].width = ancho
            ws.freeze_panes = "A2"
        return buf.getvalue()
    raise ValueError("Formato no soportado: usa csv, xlsx, json o geojson")


def exportar(con, tipo: str, formato: str, filtros: dict, anonimo: bool = False):
    """Genera el archivo, lo guarda organizado por fecha y devuelve (ruta, bytes)."""
    df = dataframe(con, tipo, filtros, anonimo)
    datos = serializar(con, tipo, df, formato, filtros, anonimo)
    ahora = datetime.now(config.ZONA_HORARIA)
    carpeta = config.EXPORTES / f"{ahora:%Y}" / f"{ahora:%m}"
    carpeta.mkdir(parents=True, exist_ok=True)
    rango = f"{filtros.get('desde') or 'inicio'}_{filtros.get('hasta') or 'hoy'}"
    nombre = f"{tipo}{'_anonimo' if anonimo else ''}_{rango}_{ahora:%Y%m%d_%H%M%S}.{formato}"
    ruta = carpeta / nombre
    ruta.write_bytes(datos)
    return ruta, datos, len(df)


DICCIONARIO = """# Diccionario de datos – Puno en movimiento

Zona horaria de fechas y horas: America/Lima (UTC-5). Velocidades en km/h.
dia_semana: 0 = lunes … 6 = domingo. simulado: 1 = dato sintético (no usar como real).

* observaciones.csv: una fila por tramo de calle recorrido (map-matching por vía más cercana ≤ 20 m).
* velocidades_calle.csv: agregados por arista (sin identificadores personales).
* perfiles.csv: velocidad media por arista, día de la semana y hora.
* anomalias.csv: posibles anomalías (caída ≥ 50 % y z ≤ −2), requieren verificación.
* aristas.csv / nodos.csv: red vial de OpenStreetMap (© OpenStreetMap contributors, ODbL).
* puntos_anonimo.csv: puntos GPS con coordenadas redondeadas, hora al cuarto de hora,
  identificador de recorrido cifrado y extremos de cada recorrido recortados.
"""


def paquete_periodo(con, desde: str, hasta: str, incluir_puntos_anonimos: bool = True) -> Path:
    """ZIP con los datasets agregados/anonimizados de un periodo + manifiesto SHA-256."""
    filtros = {"desde": desde, "hasta": hasta}
    carpeta = config.EXPORTES / "periodos"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"puno_movilidad_{desde}_{hasta}.zip"
    manifiesto = []
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        tipos = [("observaciones", True), ("velocidades_calle", False), ("perfiles", False),
                 ("anomalias", False), ("aristas", False), ("nodos", False)]
        if incluir_puntos_anonimos:
            tipos.append(("puntos", True))
        for tipo, anon in tipos:
            f = filtros if DATASETS[tipo].get("t") else {}
            df = dataframe(con, tipo, f, anonimo=anon)
            nombre = f"{tipo}{'_anonimo' if anon else ''}.csv"
            datos = df.to_csv(index=False).encode("utf-8-sig")
            z.writestr(nombre, datos)
            manifiesto.append(f"{hashlib.sha256(datos).hexdigest()}  {nombre}  ({len(df)} filas)")
        z.writestr("LEEME_diccionario.md", DICCIONARIO)
        z.writestr("MANIFIESTO_SHA256.txt", "\n".join(manifiesto) + "\n")
    return ruta


def listar_exportes() -> list:
    if not config.EXPORTES.exists():
        return []
    out = []
    for p in sorted(config.EXPORTES.rglob("*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if p.is_file():
            out.append({"ruta": str(p.relative_to(config.EXPORTES)).replace("\\", "/"), "bytes": p.stat().st_size,
                        "modificado": datetime.fromtimestamp(p.stat().st_mtime, config.ZONA_HORARIA).isoformat(timespec="seconds")})
    return out[:500]
