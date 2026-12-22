"""Pruebas de la versión 2: sincronización, seguridad, datasets, respaldos,
grafos, simulador, integraciones y Dashboard con datos reales."""

import gzip
import io
import json
import math
import shutil
import sqlite3
import subprocess
import time
import uuid
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from puno import api, config, db, nodos, respaldos, simulacion, simulador
from conftest import iniciar_sesion

AHORA = int(time.time() * 1000)


def e7(v):
    return int(math.floor(v * 1e7 + 0.5))


def checksum(pts):
    import hashlib
    return hashlib.sha256("\n".join(f"{p['timestamp']}:{e7(p['lat'])}:{e7(p['lon'])}" for p in pts).encode()).hexdigest()


def registrar(cli, disp="PM-TEST-0001"):
    r = cli.post("/api/v1/dispositivos/registro", headers={"X-API-Key": "clave-de-prueba"}, json={
        "dispositivo_id": disp, "tipo_vehiculo": "taxi", "version_app": "2.0.0",
        "consentimiento_version": 2, "consentimiento_fecha": AHORA})
    assert r.status_code == 200, r.text
    return {"X-API-Key": "clave-de-prueba", "X-Dispositivo": disp, "Authorization": f"Bearer {r.json()['token']}"}


def recorrido_sobre_calles(con, n_aristas=8, vel_ms=7.0, t0=None, ruido_m=3.0, precision=6.0, semilla=1):
    """Recorrido GPS que sigue la geometría real de aristas consecutivas."""
    from shapely import wkt
    from puno.procesar import a_metros
    from pyproj import Transformer
    a_geo = Transformer.from_crs(config.CRS_METRICO, "EPSG:4326", always_xy=True)
    ady = {}
    filas = con.execute("SELECT edge_id, u, v, geometria FROM aristas").fetchall()
    for a in filas:
        ady.setdefault(a["u"], []).append((a["v"], a, False))
        ady.setdefault(a["v"], []).append((a["u"], a, True))
    import random
    rnd = random.Random(semilla)
    nodo = filas[0]["u"] if semilla == 1 else rnd.choice(filas)["u"]
    t = t0 or (AHORA - 3600_000)
    pts, previo = [], None
    for _ in range(n_aristas):
        opciones = [o for o in ady[nodo] if o[1]["edge_id"] != previo] or ady[nodo]
        v, a, inv = rnd.choice(opciones)
        g = wkt.loads(a["geometria"])
        coords = [a_metros(x, y) for x, y in g.coords]
        if inv:
            coords = coords[::-1]
        from shapely.geometry import LineString
        lm = LineString(coords)
        d = 0.0
        while d < lm.length:
            p = lm.interpolate(d)
            lon, lat = a_geo.transform(p.x + rnd.gauss(0, ruido_m), p.y + rnd.gauss(0, ruido_m))
            pts.append({"lat": lat, "lon": lon, "altitud": 3830.0, "velocidad": vel_ms, "precision_gps": precision,
                        "rumbo": 90.0, "timestamp": t})
            t += 2000
            d += vel_ms * 2
        previo, nodo = a["edge_id"], v
    return pts


def subir(cli, cab, pts, rec_id=None):
    rec = {"id": rec_id or str(uuid.uuid4()), "inicio": pts[0]["timestamp"], "fin": pts[-1]["timestamp"],
           "n_puntos": len(pts), "checksum": checksum(pts), "version_app": "2.0.0", "modo": "auto", "puntos": pts}
    return rec, cli.post("/api/v1/recorridos", headers=cab, json=rec)


@pytest.fixture
def base(entorno):
    con = db.conectar()
    simulador.crear_grilla(con)  # red ficticia de 60 aristas (solo topología de prueba)
    con.close()
    return entorno


# ----------------------------------------------------------------------
def test_sincronizacion_confirmada_e_idempotente(base):
    with TestClient(api.app) as cli:
        cab = registrar(cli)
        con = db.conectar()
        pts = recorrido_sobre_calles(con)
        rec, r = subir(cli, cab, pts)
        assert r.status_code == 200
        j = r.json()
        assert j["estado"] == "nuevo" and j["confirmado"] and j["puntos_guardados"] == len(pts)
        assert j["checksum_servidor"] == checksum(pts)
        # Reenvío: no duplica y vuelve a confirmar.
        r2 = cli.post("/api/v1/recorridos", headers=cab, json=rec)
        assert r2.json()["estado"] == "duplicado" and r2.json()["confirmado"]
        assert con.execute("SELECT COUNT(*) FROM recorridos").fetchone()[0] == 1
        assert con.execute("SELECT COUNT(*) FROM puntos").fetchone()[0] == len(pts)
        # Mismo id con datos distintos: conflicto, no se sobrescribe.
        otro = dict(rec, puntos=pts[:-1], n_puntos=len(pts) - 1, checksum=checksum(pts[:-1]))
        assert cli.post("/api/v1/recorridos", headers=cab, json=otro).status_code == 409
        # Datos alterados en tránsito: rechazo explícito.
        alterado = dict(rec, id=str(uuid.uuid4()), checksum="0" * 64)
        assert cli.post("/api/v1/recorridos", headers=cab, json=alterado).status_code == 422
        # Cantidad declarada distinta.
        mal = dict(rec, id=str(uuid.uuid4()), n_puntos=len(pts) + 5)
        assert cli.post("/api/v1/recorridos", headers=cab, json=mal).status_code == 422
        # Verificación posterior (si se perdió la respuesta).
        v = cli.get(f"/api/v1/recorridos/{rec['id']}/verificacion", headers=cab).json()
        assert v["existe"] and v["puntos_guardados"] == len(pts) and v["checksum_servidor"] == checksum(pts)
        assert not cli.get(f"/api/v1/recorridos/{uuid.uuid4()}/verificacion", headers=cab).json()["existe"]
        con.close()


def test_autenticacion_y_politica(base):
    with TestClient(api.app) as cli:
        cab = registrar(cli)
        assert cli.post("/api/v1/heartbeat", json={"en_recorrido": True, "pendientes": 2, "bateria": 77}, headers=cab).status_code == 200
        malo = dict(cab, Authorization="Bearer x")
        assert cli.post("/api/v1/heartbeat", json={}, headers=malo).status_code == 401
        assert cli.post("/api/v1/heartbeat", json={}, headers=dict(cab, **{"X-API-Key": "otra"})).status_code == 401
        # Simulados rechazados en la base real.
        con = db.conectar()
        pts = recorrido_sobre_calles(con)
        rec = {"id": str(uuid.uuid4()), "inicio": pts[0]["timestamp"], "n_puntos": len(pts), "checksum": checksum(pts),
               "simulado": True, "puntos": pts}
        assert cli.post("/api/v1/recorridos", headers=cab, json=rec).status_code == 422
        # Deshabilitar el dispositivo.
        iniciar_sesion(cli)
        assert cli.patch("/api/admin/dispositivos/PM-TEST-0001", json={"habilitado": False}).status_code == 200
        _, r = subir(cli, cab, pts)
        assert r.status_code == 403
        con.close()


def test_panel_protegido_y_solo_local(base, monkeypatch):
    with TestClient(api.app) as cli:
        assert cli.get("/api/admin/dashboard").status_code == 401
        for _ in range(5):
            assert cli.post("/api/admin/login", json={"usuario": "admin", "clave": "mala"}).status_code == 401
        assert cli.post("/api/admin/login", json={"usuario": "admin", "clave": "clave-admin-prueba"}).status_code == 429
    from puno import seguridad
    seguridad._intentos.clear()
    with TestClient(api.app) as cli:
        iniciar_sesion(cli)
        assert cli.get("/api/admin/dashboard").status_code == 200
        # Petición que llega por el túnel (Cloudflare añade Cf-Connecting-Ip).
        tunel = {"Cf-Connecting-Ip": "190.1.2.3"}
        assert cli.get("/api/admin/dashboard", headers=tunel).status_code == 403
        assert cli.get("/panel/", headers=tunel).status_code == 403
        assert cli.get("/api/resumen", headers=tunel).status_code == 403
        assert cli.get("/api/v1/salud", headers=tunel).status_code == 200
        assert cli.get("/panel/").status_code == 200


def test_pipeline_dashboard_con_datos_reales(base):
    with TestClient(api.app) as cli:
        cab = registrar(cli)
        con = db.conectar()
        for h in range(6):
            pts = recorrido_sobre_calles(con, t0=AHORA - (h + 1) * 86400_000)
            assert subir(cli, cab, pts)[1].json()["confirmado"]
        # Un recorrido con mala precisión (interiores): no debe generar observaciones.
        malo = recorrido_sobre_calles(con, precision=120.0)
        subir(cli, cab, malo)
        iniciar_sesion(cli)
        r = cli.post("/api/admin/procesar").json()
        assert r["recorridos_procesados"] == 7 and r["observaciones_nuevas"] > 20
        d = cli.get("/api/admin/dashboard").json()
        q = lambda s: con.execute(s).fetchone()[0]
        assert d["recorridos"] == q("SELECT COUNT(*) FROM recorridos WHERE simulado=0") == 7
        assert d["puntos"] == q("SELECT COUNT(*) FROM puntos")
        assert d["observaciones"] == q("SELECT COUNT(*) FROM observaciones")
        assert d["calles_observadas"] == q("SELECT COUNT(DISTINCT edge_id) FROM observaciones")
        assert d["velocidad_promedio"] == q("SELECT ROUND(AVG(velocidad_kmh),1) FROM observaciones")
        assert d["dispositivos_registrados"] == 1 and d["dispositivos_activos"] == 1
        assert d["dispositivos_enviando_7d"] == 1
        # Velocidad medida ≈ 7 m/s = 25,2 km/h.
        assert abs(d["velocidad_promedio"] - 25.2) < 1.0
        assert q("SELECT COUNT(*) FROM observaciones o JOIN recorridos r ON r.id=o.recorrido_id WHERE r.id=(SELECT id FROM recorridos ORDER BY recibido_en DESC, rowid DESC LIMIT 1)") == 0
        # Mapas.
        assert len(cli.get("/api/admin/calles").json()["features"]) == 60
        assert len(cli.get("/api/admin/calles?hora=10").json()["features"]) == 60
        nod = cli.get("/api/admin/nodos").json()
        assert len(nod["features"]) == 36 and any(f["properties"]["observado"] for f in nod["features"])
        nid = nod["features"][7]["properties"]["node_id"]
        assert cli.get(f"/api/admin/nodos/{nid}").json()["aristas"]
        est = cli.get("/api/admin/estadisticas").json()
        assert est["mapa_calor"] and est["histograma_velocidad"]
        con.close()


def test_dijkstra_y_crecimiento(base):
    import networkx as nx
    con = db.conectar()
    vel = nodos.velocidades_aristas(con)
    G = nx.MultiGraph()
    for a in con.execute("SELECT edge_id, u, v, longitud_m FROM aristas"):
        G.add_edge(a["u"], a["v"], key=a["edge_id"], t=nodos.tiempo_arista_s(a["longitud_m"], vel[a["edge_id"]][0]), d=a["longitud_m"])
    r = nodos.dijkstra(con, 0, 35, "tiempo")
    assert abs(r["tiempo_s"] - nx.dijkstra_path_length(G, 0, 35, weight="t")) < 0.2
    rd = nodos.dijkstra(con, 0, 35, "distancia")
    assert abs(rd["distancia_m"] - nx.dijkstra_path_length(G, 0, 35, weight="d")) < 0.2
    # Tiempo = longitud / (vel/3.6): 110 m a 30 km/h = 13,2 s.
    assert abs(nodos.tiempo_arista_s(110, 30) - 13.2) < 1e-9
    e = nodos.estadisticas_grafo(con)
    assert e["nodos"] == 36 and e["aristas"] == 60 and e["componentes"] == 1
    s = nodos.secuencia_crecimiento(con, "bfs")
    assert len(s["pasos"]) == 60 and len(s["nodos"]) == 36
    con.close()


def test_exportaciones_cuatro_formatos(base):
    with TestClient(api.app) as cli:
        cab = registrar(cli)
        con = db.conectar()
        for i in range(3):
            subir(cli, cab, recorrido_sobre_calles(con, n_aristas=12, t0=AHORA - (i + 2) * 3600_000))
        iniciar_sesion(cli)
        cli.post("/api/admin/procesar")
        n_obs = con.execute("SELECT COUNT(*) FROM observaciones").fetchone()[0]
        r = cli.get("/api/admin/exportar/observaciones.csv")
        df = pd.read_csv(io.BytesIO(r.content))
        assert len(df) == n_obs and {"id_arista", "nombre_calle", "velocidad_kmh", "fecha_hora_local", "nombre_dia"} <= set(df.columns)
        wb = load_workbook(io.BytesIO(cli.get("/api/admin/exportar/observaciones.xlsx").content))
        assert wb.sheetnames == ["observaciones", "metadatos"] and wb["observaciones"].max_row == n_obs + 1
        j = cli.get("/api/admin/exportar/perfiles.json").json()
        assert j["dataset"] == "perfiles" and j["registros"] == len(j["datos"]) > 0
        g = cli.get("/api/admin/exportar/aristas.geojson").json()
        assert g["type"] == "FeatureCollection" and len(g["features"]) == 60
        gp = cli.get("/api/admin/exportar/puntos.geojson").json()
        assert gp["features"][0]["geometry"]["type"] == "Point"
        # Anonimizado: sin dispositivo, coordenadas redondeadas, extremos recortados.
        total = con.execute("SELECT COUNT(*) FROM puntos").fetchone()[0]
        an = pd.read_csv(io.BytesIO(cli.get("/api/admin/exportar/puntos.csv?anonimo=true").content))
        assert "id_dispositivo" not in an.columns and len(an) < total
        assert (an["latitud"].round(4) == an["latitud"]).all()
        # Filtros.
        calle = df["id_arista"].iloc[0]
        f = cli.get(f"/api/admin/datasets/observaciones?calle={calle}").json()
        assert f["total"] == (df["id_arista"] == calle).sum()
        assert cli.get("/api/admin/datasets/observaciones?dispositivo=PM-TEST-0001&limite=5").json()["total"] == n_obs
        assert cli.get("/api/admin/datasets/observaciones?dispositivo=OTRO").json()["total"] == 0
        # Archivos organizados por fecha.
        assert list((config.EXPORTES).glob("*/*/observaciones_*.csv"))
        # Paquete por periodo.
        hoy = time.strftime("%Y-%m-%d")
        p = cli.post(f"/api/admin/paquete?desde=2020-01-01&hasta={hoy}").json()
        z = zipfile.ZipFile(config.EXPORTES / p["archivo"])
        assert "MANIFIESTO_SHA256.txt" in z.namelist() and "puntos_anonimo.csv" in z.namelist()
        con.close()


def test_respaldos(base):
    con = db.conectar()
    db.guardar_recorrido(con, {"id": "R-respaldo-1", "inicio": AHORA, "puntos": [{"lat": -15.84, "lon": -70.02, "timestamp": AHORA}]})
    con.close()
    r = respaldos.crear(etiqueta="prueba")
    assert r["integridad"] == "ok"
    archivo = config.RESPALDOS / r["archivo"]
    v = respaldos.verificar(archivo)
    assert v["sha256_correcto"] and v["integridad"] == "ok" and v["recorridos"] == 1
    restaurada = respaldos.restaurar(archivo, config.DATOS / "restaurada.db")
    assert sqlite3.connect(restaurada).execute("SELECT id FROM recorridos").fetchone()[0] == "R-respaldo-1"
    for i in range(3):
        time.sleep(1.05)
        respaldos.crear(etiqueta=f"x{i}")
    assert respaldos.depurar(conservar=2) == 2 and len(respaldos.listar()) == 2
    with TestClient(api.app) as cli:
        iniciar_sesion(cli)
        assert cli.post("/api/admin/respaldos").json()["integridad"] == "ok"
        nombre = cli.get("/api/admin/respaldos").json()[0]["archivo"]
        assert gzip.decompress(cli.get(f"/api/admin/respaldos/{nombre}").content)[:15] == b"SQLite format 3"


def test_simulador_separado_de_lo_real(base):
    con = db.conectar()
    antes = [con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("recorridos", "puntos", "observaciones")]
    con.close()
    with TestClient(api.app) as cli:
        iniciar_sesion(cli)
        pl = cli.get("/api/admin/simulador/plantillas").json()
        ev = dict(pl["eventos"][0], fecha_inicio="2027-02-01")
        ev.pop("mes_dia")
        eid = cli.post("/api/admin/simulador/escenarios", json={"nombre": "Año de prueba", "fecha_inicio": "2027-01-01",
                                                               "fecha_fin": "2027-12-31", "eventos": [ev]}).json()["id"]
        r = cli.post(f"/api/admin/simulador/escenarios/{eid}/ejecutar?esperar=true").json()
        assert r["estado"] == "ejecutado" and r["resumen"]["dias"] == 365
        linea = cli.get(f"/api/admin/simulador/escenarios/{eid}/linea").json()["dias"]
        assert len(linea) == 365 and linea[-1]["cobertura_pct"] >= linea[0]["cobertura_pct"]
        assert all(b["aristas_acumuladas"] >= a["aristas_acumuladas"] for a, b in zip(linea, linea[1:]))
        assert any("Candelaria" in d["eventos"] for d in linea)
        d = cli.get(f"/api/admin/simulador/escenarios/{eid}/dia/200").json()
        assert d["aviso"].startswith("SIMULACIÓN") and d["aristas"]
        exp = cli.get(f"/api/admin/simulador/escenarios/{eid}/exportar").json()
        assert exp["tipo"] == "escenario_simulado" and len(exp["linea_tiempo"]) == 365
        csv = cli.get(f"/api/admin/simulador/escenarios/{eid}/exportar?formato=csv").text
        assert csv.lstrip("\ufeff").startswith("# SIMULACIÓN")
        cre = cli.get(f"/api/admin/simulador/escenarios/{eid}/crecimiento").json()
        assert cre["pasos"]
    con = db.conectar()
    despues = [con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("recorridos", "puntos", "observaciones")]
    con.close()
    assert antes == despues, "El simulador no debe tocar la base real"
    assert config.SIM_DB_PATH.exists()


def test_integracion_externa(base):
    with TestClient(api.app) as cli:
        iniciar_sesion(cli)
        f = cli.post("/api/admin/fuentes", json={"nombre": "Taxis de prueba", "tipo": "taxi"}).json()
        cab = {"X-Fuente": f["id"], "X-Fuente-Clave": f["clave"]}
        con = db.conectar()
        pts = recorrido_sobre_calles(con)
        rec = {"id": str(uuid.uuid4()), "inicio": pts[0]["timestamp"], "n_puntos": len(pts), "checksum": checksum(pts), "modo": "taxi", "puntos": pts}
        r = cli.post("/api/v1/integracion/recorridos?vehiculo=T12", headers=cab, json={"recorridos": [rec]}).json()
        assert r["ok"] and r["resultados"][0]["confirmado"]
        assert con.execute("SELECT origen, fuente_id, dispositivo FROM recorridos").fetchone()[:] == ("externo", f["id"], f"{f['id']}:T12")
        assert cli.post("/api/v1/integracion/recorridos", headers={"X-Fuente": f["id"], "X-Fuente-Clave": "x"}, json={"recorridos": [rec]}).status_code == 401
        assert "datos" in cli.get("/api/v1/integracion/velocidades", headers=cab).json()
        assert cli.get("/api/v1/integracion/esquema").status_code == 200
        con.close()


def test_migracion_base_v1(tmp_path, monkeypatch, entorno):
    """Una base de la versión 1 se actualiza sin perder datos."""
    origen = Path(__file__).resolve().parents[1] / "datos" / "historico" / "reales_700m.db"
    if not origen.exists():
        pytest.skip("base histórica no incluida")
    copia = tmp_path / "v1.db"
    shutil.copy(origen, copia)
    antes = sqlite3.connect(copia).execute("SELECT COUNT(*) FROM puntos").fetchone()[0]
    con = db.conectar(copia)
    assert con.execute("SELECT COUNT(*) FROM puntos").fetchone()[0] == antes
    assert "checksum" in {r[1] for r in con.execute("PRAGMA table_info(recorridos)")}
    nodos.derivar_nodos(con)
    assert con.execute("SELECT COUNT(*) FROM nodos").fetchone()[0] == 340  # valor del artículo (700 m)
    con.close()


@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ no disponible")
def test_cpp_coincide_con_python(base, tmp_path):
    with TestClient(api.app) as cli:
        cab = registrar(cli)
        con = db.conectar()
        for i in range(4):
            subir(cli, cab, recorrido_sobre_calles(con, n_aristas=15, t0=AHORA - (i + 1) * 7200_000))
        iniciar_sesion(cli)
        cli.post("/api/admin/procesar")
    fuente = Path(__file__).resolve().parents[2] / "cpp" / "grafo_aristas.cpp"
    exe = tmp_path / "grafo"
    subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-o", str(exe), str(fuente)], check=True)
    salida = subprocess.run([str(exe), str(config.EXPORTES / "aristas.csv"), str(config.EXPORTES / "observaciones.csv"), "0", "35"],
                            capture_output=True, text=True, check=True).stdout
    assert "Componentes conexas: 1" in salida and "Nodos: 36" in salida
    tiempo_cpp_min = float(salida.split("Tiempo estimado:")[1].split()[0])
    py = nodos.dijkstra(con, 0, 35, "tiempo")
    con.close()
    # Mismos pesos (media observada → referencia por tipo): mismo tiempo.
    assert abs(tiempo_cpp_min - py["tiempo_s"] / 60) < 0.01, (tiempo_cpp_min, py["tiempo_s"] / 60)
    assert f"Aristas recorridas: {py['aristas']}" in salida
