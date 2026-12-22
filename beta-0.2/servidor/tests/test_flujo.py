"""Prueba integral del sistema de movilidad urbana."""

from fastapi.testclient import TestClient

from puno import config, db, simulador, api


def test_flujo_completo(tmp_path, monkeypatch):

    # Configurar una base de datos temporal
    monkeypatch.setattr(config, "DATOS", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "prueba.db")
    monkeypatch.setattr(config, "EXPORTES", tmp_path / "exportes")
    monkeypatch.setattr(config, "API_KEY", "clave-de-prueba")
    monkeypatch.setattr(config, "ADMIN_CLAVE", "clave-admin-prueba")
    monkeypatch.setattr(config, "ADMIN_CLAVE_HASH", "")
    # Base de PRUEBAS: aquí sí se permiten recorridos simulados.
    monkeypatch.setattr(config, "PERMITIR_SIMULADOS", True)

    # Crear el grafo y los recorridos simulados
    con = db.conectar()

    try:
        assert simulador.crear_grilla(con) == 60
        assert simulador.simular(con, n_recorridos=60) == 67
    finally:
        con.close()

    with TestClient(api.app) as cli:

        headers = {
            "X-API-Key": "clave-de-prueba"
        }

        # Simular un recorrido enviado desde Android
        rec = {
            "id": "prueba-0001",
            "dispositivo": "test",
            "inicio": 1765290000000,
            "simulado": True,
            "puntos": [
                {
                    "lat": config.CENTRO[0],
                    "lon": config.CENTRO[1],
                    "velocidad": 8.0,
                    "precision_gps": 5,
                    "timestamp": 1765290000000
                }
            ]
        }

        # Verificar seguridad de la API
        r = cli.post(
            "/api/recorridos",
            json=rec
        )

        assert r.status_code == 401

        # Enviar recorrido con la clave correcta
        r = cli.post(
            "/api/recorridos",
            json=rec,
            headers=headers
        )

        assert r.status_code == 200
        assert r.json()["duplicado"] is False

        # Verificar que no existan duplicados
        r = cli.post(
            "/api/recorridos",
            json=rec,
            headers=headers
        )

        assert r.status_code == 200
        assert r.json()["duplicado"] is True

        # Las consultas del panel requieren sesión de administrador.
        assert cli.get("/api/resumen").status_code == 401
        r = cli.post("/api/admin/login", json={"usuario": "admin", "clave": "clave-admin-prueba"})
        assert r.status_code == 200

        # Ejecutar el pipeline mediante la API
        r = cli.post(
            "/api/procesar",
            headers=headers
        )

        assert r.status_code == 200

        res = r.json()

        assert res["observaciones_nuevas"] > 200
        assert res["anomalias"] >= 1

        # Verificar estadísticas generales
        resumen = cli.get("/api/resumen").json()

        assert resumen["calles_total"] == 60
        assert resumen["calles_observadas"] > 30
        assert resumen["pendientes"] == 0

        # Verificar Grafo 1: cobertura
        cobertura = cli.get("/api/calles").json()

        assert len(cobertura["features"]) == 60

        # Verificar Grafo 2: tráfico por hora
        trafico = cli.get(
            "/api/calles",
            params={"hora": 8}
        ).json()

        estados = {
            f["properties"]["estado"]
            for f in trafico["features"]
        }

        assert estados & {"lenta", "muy_lenta"}, estados

        # Verificar Grafo 3: tráfico por día y hora
        trafico_dia = cli.get(
            "/api/calles",
            params={"dia": 0, "hora": 8}
        ).json()

        assert len(trafico_dia["features"]) == 60

        # Verificar las anomalías detectadas
        anom = cli.get("/api/anomalias").json()

        assert any(a["vel_obs"] < 10 for a in anom)

        # Consultar el detalle de una calle
        edge_id = anom[0]["edge_id"]

        calle = cli.get(
            f"/api/calles/{edge_id}"
        ).json()

        assert calle["perfil"]
        assert calle["referencia"]

        # Verificar la descarga del dataset
        csv = cli.get("/api/exportar/observaciones.csv")

        assert csv.status_code == 200
        assert "recorrido_id" not in csv.text.splitlines()[0]

        # Verificar los archivos exportados
        archivos = [
            "observaciones.csv",
            "aristas.csv",
            "perfiles.csv",
            "anomalias.csv",
            "grafo.geojson"
        ]

        for nombre in archivos:
            assert (config.EXPORTES / nombre).exists()