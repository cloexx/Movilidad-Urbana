"""Pruebas del almacenamiento de recorridos GPS."""

from puno import db, config


def test_guardar_recorrido(tmp_path, monkeypatch):

    # Configurar una base de datos temporal
    monkeypatch.setattr(config, "DATOS", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "prueba.db")

    con = db.conectar()

    # Recorrido simulado
    recorrido = {
        "id": "R001",
        "dispositivo": "D001",
        "inicio": 1797062400000,
        "fin": 1797062402000,
        "simulado": True,
        "puntos": [
            {
                "lat": -15.8402,
                "lon": -70.0219,
                "velocidad": 8.5,
                "timestamp": 1797062400000
            },
            {
                "lat": -15.8403,
                "lon": -70.0220,
                "velocidad": 9.2,
                "timestamp": 1797062402000
            }
        ]
    }

    try:
        # Comprobar que se guarda correctamente
        assert db.guardar_recorrido(con, recorrido) is True

        # Comprobar que no se permiten duplicados
        assert db.guardar_recorrido(con, recorrido) is False

        # Contar los registros almacenados
        total_recorridos = con.execute(
            "SELECT COUNT(*) FROM recorridos"
        ).fetchone()[0]

        total_puntos = con.execute(
            "SELECT COUNT(*) FROM puntos"
        ).fetchone()[0]

        assert total_recorridos == 1
        assert total_puntos == 2

    finally:
        con.close()