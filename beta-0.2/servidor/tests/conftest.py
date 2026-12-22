"""Configuración común de pruebas: base temporal aislada y sesión de admin."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from puno import config  # noqa: E402


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATOS", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "prueba.db")
    monkeypatch.setattr(config, "SIM_DB_PATH", tmp_path / "simulacion.db")
    monkeypatch.setattr(config, "EXPORTES", tmp_path / "exportes")
    monkeypatch.setattr(config, "RESPALDOS", tmp_path / "respaldos")
    monkeypatch.setattr(config, "LOGS", tmp_path / "logs")
    monkeypatch.setattr(config, "ARCHIVO_URL_TUNEL", tmp_path / "url_publica.txt")
    monkeypatch.setattr(config, "API_KEY", "clave-de-prueba")
    monkeypatch.setattr(config, "ADMIN_USUARIO", "admin")
    monkeypatch.setattr(config, "ADMIN_CLAVE_HASH", "")
    monkeypatch.setattr(config, "ADMIN_CLAVE", "clave-admin-prueba")
    monkeypatch.setattr(config, "URL_PUBLICA", "https://puno.ejemplo.org")
    return tmp_path


def iniciar_sesion(cli):
    r = cli.post("/api/admin/login", json={"usuario": "admin", "clave": "clave-admin-prueba"})
    assert r.status_code == 200, r.text
