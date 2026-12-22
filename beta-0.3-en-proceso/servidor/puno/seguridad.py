"""Credenciales, sesiones del panel y autenticación de dispositivos."""

import hashlib
import hmac
import secrets
import threading
import time
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request

from . import config, db

ITERACIONES = 240_000
COOKIE = "pm_sesion"

# ==========================================================
# CONTRASEÑAS (PBKDF2-SHA256, biblioteca estándar)
# ==========================================================


def hash_clave(clave: str, sal: Optional[str] = None) -> str:
    sal = sal or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), ITERACIONES)
    return f"pbkdf2${ITERACIONES}${sal}${dk.hex()}"


def verificar_clave(clave: str, guardado: str) -> bool:
    try:
        _, it, sal, dk = guardado.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), int(it))
        return hmac.compare_digest(calc.hex(), dk)
    except (ValueError, AttributeError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def comparar(a: str, b: str) -> bool:
    return hmac.compare_digest((a or "").encode(), (b or "").encode())


def credenciales_admin_validas(usuario: str, clave: str) -> bool:
    if not comparar(usuario, config.ADMIN_USUARIO):
        return False
    if config.ADMIN_CLAVE_HASH:
        return verificar_clave(clave, config.ADMIN_CLAVE_HASH)
    if config.ADMIN_CLAVE:
        return comparar(clave, config.ADMIN_CLAVE)
    return False


def admin_configurado() -> bool:
    return bool(config.ADMIN_CLAVE_HASH or config.ADMIN_CLAVE)


# ==========================================================
# LÍMITE DE INTENTOS DE INICIO DE SESIÓN
# ==========================================================

_intentos: dict = {}
_cand = threading.Lock()
MAX_INTENTOS = 5
BLOQUEO_S = 15 * 60


def ip_cliente(request: Request) -> str:
    return (
        request.headers.get("cf-connecting-ip")
        or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        or (request.client.host if request.client else "?")
    )


def es_local(request: Request) -> bool:
    """Petición hecha en la propia laptop (no llegó por el túnel)."""
    if request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for"):
        return False
    host = request.client.host if request.client else ""
    return host in ("127.0.0.1", "::1", "localhost", "testclient")


def verificar_bloqueo(ip: str) -> None:
    with _cand:
        n, hasta = _intentos.get(ip, (0, 0))
        if hasta and time.time() < hasta:
            raise HTTPException(429, "Demasiados intentos. Espera 15 minutos.")


def anotar_fallo(ip: str) -> None:
    with _cand:
        n, _ = _intentos.get(ip, (0, 0))
        n += 1
        _intentos[ip] = (n, time.time() + BLOQUEO_S if n >= MAX_INTENTOS else 0)


def limpiar_fallos(ip: str) -> None:
    with _cand:
        _intentos.pop(ip, None)


# ==========================================================
# SESIONES DEL PANEL
# ==========================================================


def crear_sesion(con, usuario: str) -> str:
    token = secrets.token_urlsafe(32)
    expira = int(time.time()) + config.SESION_HORAS * 3600
    con.execute("DELETE FROM sesiones WHERE expira < ?", (int(time.time()),))
    con.execute(
        "INSERT INTO sesiones(token_hash, usuario, expira) VALUES (?,?,?)",
        (hash_token(token), usuario, expira),
    )
    con.commit()
    return token


def cerrar_sesion(con, token: str) -> None:
    con.execute("DELETE FROM sesiones WHERE token_hash=?", (hash_token(token),))
    con.commit()


def usuario_de_sesion(con, token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    fila = con.execute(
        "SELECT usuario, expira FROM sesiones WHERE token_hash=?", (hash_token(token),)
    ).fetchone()
    if not fila or fila["expira"] < time.time():
        return None
    return fila["usuario"]


# ==========================================================
# DEPENDENCIAS DE FASTAPI
# ==========================================================


def con_db():
    con = db.conectar()
    try:
        yield con
    finally:
        con.close()


def exigir_admin(request: Request, con=Depends(con_db)) -> str:
    if config.PANEL_SOLO_LOCAL and not es_local(request):
        raise HTTPException(403, "El panel solo está disponible desde la laptop del servidor.")
    usuario = usuario_de_sesion(con, request.cookies.get(COOKIE))
    if not usuario:
        raise HTTPException(401, "Inicia sesión en el panel.")
    return usuario


def exigir_clave(x_api_key: str = Header(default="")) -> None:
    """Clave del proyecto (compatibilidad con la versión 1 de la app)."""
    if not comparar(x_api_key, config.API_KEY):
        raise HTTPException(401, "Clave X-API-Key incorrecta")


def exigir_dispositivo(
    x_api_key: str = Header(default=""),
    x_dispositivo: str = Header(default=""),
    authorization: str = Header(default=""),
    con=Depends(con_db),
) -> str:
    """Clave del proyecto + token individual emitido al registrarse."""
    exigir_clave(x_api_key)
    token = authorization.removeprefix("Bearer ").strip()
    fila = con.execute(
        "SELECT token_hash, habilitado FROM dispositivos WHERE id=?", (x_dispositivo,)
    ).fetchone()
    if not fila or not token or not comparar(fila["token_hash"] or "", hash_token(token)):
        raise HTTPException(401, "Dispositivo no registrado o token inválido")
    if not fila["habilitado"]:
        raise HTTPException(403, "Dispositivo deshabilitado por el equipo de investigación")
    return x_dispositivo


def exigir_fuente(x_fuente: str = Header(default=""), x_fuente_clave: str = Header(default=""), con=Depends(con_db)) -> str:
    fila = con.execute("SELECT clave_hash, activa FROM fuentes WHERE id=?", (x_fuente,)).fetchone()
    if not fila or not fila["activa"] or not comparar(fila["clave_hash"], hash_token(x_fuente_clave)):
        raise HTTPException(401, "Fuente externa no autorizada")
    return x_fuente


def secreto() -> str:
    if not config.SECRETO_SESION:
        config.SECRETO_SESION = secrets.token_hex(32)
    return config.SECRETO_SESION
