"""Configuración inicial del servidor.

    python -m puno.admin_cli configurar   # asistente: crea/actualiza .env
    python -m puno.admin_cli clave        # cambia la clave del administrador
    python -m puno.admin_cli url <URL>    # fija la URL pública
"""

import getpass
import secrets
import sys
from pathlib import Path

from . import config
from .seguridad import hash_clave

ENV = config.SERVIDOR / ".env"
EJEMPLO = config.SERVIDOR / ".env.example"


def _leer() -> dict:
    datos = {}
    fuente = ENV if ENV.exists() else EJEMPLO
    if fuente.exists():
        for linea in fuente.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                datos[k.strip()] = v.strip()
    return datos


def _escribir(cambios: dict) -> None:
    base = (ENV if ENV.exists() else EJEMPLO).read_text(encoding="utf-8").splitlines() if (ENV.exists() or EJEMPLO.exists()) else []
    vistos = set()
    out = []
    for linea in base:
        if "=" in linea and not linea.strip().startswith("#"):
            k = linea.split("=", 1)[0].strip()
            if k in cambios:
                out.append(f"{k}={cambios[k]}")
                vistos.add(k)
                continue
        out.append(linea)
    for k, v in cambios.items():
        if k not in vistos:
            out.append(f"{k}={v}")
    ENV.write_text("\n".join(out) + "\n", encoding="utf-8")


def _pedir_clave() -> str:
    while True:
        c1 = getpass.getpass("Nueva clave del administrador (mínimo 10 caracteres): ")
        if len(c1) < 10:
            print("Demasiado corta.")
            continue
        if c1 != getpass.getpass("Repite la clave: "):
            print("No coinciden.")
            continue
        return c1


def configurar() -> None:
    actual = _leer()
    cambios = {}
    if actual.get("PUNO_API_KEY", "cambia-esta-clave") in ("", "cambia-esta-clave"):
        cambios["PUNO_API_KEY"] = "pm-" + secrets.token_urlsafe(24)
        print("Clave del proyecto generada (se copia a las apps con el enlace de configuración).")
    if not actual.get("PUNO_SECRETO"):
        cambios["PUNO_SECRETO"] = secrets.token_hex(32)
    if not actual.get("PUNO_ADMIN_CLAVE_HASH"):
        usuario = input(f"Usuario administrador [{actual.get('PUNO_ADMIN_USUARIO', 'admin')}]: ").strip() or actual.get("PUNO_ADMIN_USUARIO", "admin")
        cambios["PUNO_ADMIN_USUARIO"] = usuario
        cambios["PUNO_ADMIN_CLAVE_HASH"] = hash_clave(_pedir_clave())
    url = input("URL pública fija (vacío si usarás el túnel rápido temporal): ").strip().rstrip("/")
    if url:
        if "127.0.0.1" in url or "localhost" in url:
            print("No uses 127.0.0.1/localhost como URL pública: los celulares no podrían conectarse.")
        else:
            cambios["PUNO_URL_PUBLICA"] = url
    _escribir(cambios)
    print(f"Configuración guardada en {ENV}")


def cambiar_clave() -> None:
    _escribir({"PUNO_ADMIN_CLAVE_HASH": hash_clave(_pedir_clave())})
    print("Clave actualizada. Reinicia el servidor.")


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "configurar"
    if accion == "clave":
        cambiar_clave()
    elif accion == "url" and len(sys.argv) > 2:
        _escribir({"PUNO_URL_PUBLICA": sys.argv[2].rstrip("/")})
        print("URL pública guardada.")
    else:
        configurar()
