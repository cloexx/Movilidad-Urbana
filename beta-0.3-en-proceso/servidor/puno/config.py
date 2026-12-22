"""Configuración central del proyecto «Puno en movimiento».

Todos los valores sensibles o propios de cada instalación se leen de
variables de entorno o del archivo ``servidor/.env`` (ver ``.env.example``).
Los parámetros científicos (limpieza, map-matching, perfiles, anomalías)
conservan los valores descritos en el artículo.
"""

import os
from datetime import timedelta, timezone
from pathlib import Path

# ==========================================================
# CARGA DEL ARCHIVO .env (sin dependencias externas)
# ==========================================================

SERVIDOR = Path(__file__).resolve().parent.parent
RAIZ = SERVIDOR.parent


def _cargar_env(ruta: Path) -> None:
    """Carga ``CLAVE=valor`` sin sobrescribir variables ya definidas."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(clave, valor)


_cargar_env(Path(os.environ.get("PUNO_ENV", SERVIDOR / ".env")))


def _bool(nombre: str, defecto: bool) -> bool:
    v = os.environ.get(nombre)
    if v is None:
        return defecto
    return v.strip().lower() in ("1", "true", "si", "sí", "yes", "on")


def _int(nombre: str, defecto: int) -> int:
    try:
        return int(os.environ.get(nombre, defecto))
    except ValueError:
        return defecto


# ==========================================================
# CARPETAS
# ==========================================================

DATOS = Path(os.environ.get("PUNO_DATOS", SERVIDOR / "datos"))
DB_PATH = Path(os.environ.get("PUNO_DB", DATOS / "puno.db"))
SIM_DB_PATH = Path(os.environ.get("PUNO_SIM_DB", DATOS / "simulacion.db"))
EXPORTES = DATOS / "exportes"
RESPALDOS = Path(os.environ.get("PUNO_RESPALDOS", DATOS / "respaldos"))
LOGS = DATOS / "logs"

VISUALIZADOR = RAIZ / "visualizador"      # panel clásico (original)
PANEL = RAIZ / "panel"                    # panel administrativo nuevo

# ==========================================================
# SERVIDOR Y SEGURIDAD
# ==========================================================

VERSION = "0.3.0-beta-en-proceso"

HOST = os.environ.get("PUNO_HOST", "127.0.0.1")
PUERTO = _int("PUNO_PUERTO", 8001)

# Clave del proyecto que llevan las apps (X-API-Key).
API_KEY = os.environ.get("PUNO_API_KEY", "cambia-esta-clave")

# Administrador del panel.
ADMIN_USUARIO = os.environ.get("PUNO_ADMIN_USUARIO", "admin")
# Hash PBKDF2 generado con:  python -m puno.admin_cli clave
ADMIN_CLAVE_HASH = os.environ.get("PUNO_ADMIN_CLAVE_HASH", "")
# Solo para pruebas locales: clave en texto plano (se ignora si hay hash).
ADMIN_CLAVE = os.environ.get("PUNO_ADMIN_CLAVE", "")

# Secreto para firmar sesiones. Si no existe se genera uno por arranque.
SECRETO_SESION = os.environ.get("PUNO_SECRETO", "")

SESION_HORAS = _int("PUNO_SESION_HORAS", 12)

# Si es verdadero, el panel solo responde a peticiones hechas desde la
# propia laptop (no a través del túnel). Las apps siguen enviando datos.
PANEL_SOLO_LOCAL = _bool("PUNO_PANEL_SOLO_LOCAL", True)

# URL pública (túnel o VPS). Se muestra en el panel y en el código de
# configuración de la app. Nunca debe ser 127.0.0.1.
URL_PUBLICA = os.environ.get("PUNO_URL_PUBLICA", "").rstrip("/")
ARCHIVO_URL_TUNEL = DATOS / "url_publica.txt"

# Aceptar recorridos marcados como simulados en la base real.
PERMITIR_SIMULADOS = _bool("PUNO_PERMITIR_SIMULADOS", False)

MAX_PUNTOS_RECORRIDO = _int("PUNO_MAX_PUNTOS", 60000)

# ==========================================================
# TAREAS AUTOMÁTICAS
# ==========================================================

# Procesar recorridos nuevos cada N minutos (0 = desactivado).
PROCESAR_CADA_MIN = _int("PUNO_PROCESAR_CADA_MIN", 15)
# Copia de seguridad automática cada N horas (0 = desactivado).
RESPALDO_CADA_H = _int("PUNO_RESPALDO_CADA_H", 24)
RESPALDOS_CONSERVAR = _int("PUNO_RESPALDOS_CONSERVAR", 30)

# Actividad de dispositivos.
ACTIVO_HORAS = _int("PUNO_ACTIVO_HORAS", 24)          # heartbeat reciente
EN_RECORRIDO_MIN = _int("PUNO_EN_RECORRIDO_MIN", 10)  # recorrido en curso

# Política de la app (se envía a los teléfonos al registrarse).
SYNC_DIAS = _int("PUNO_SYNC_DIAS", 7)
RETENCION_DIAS = _int("PUNO_RETENCION_DIAS", 3)
INTERVALO_GPS_MS = _int("PUNO_INTERVALO_GPS_MS", 2000)

# ==========================================================
# ZONA PILOTO
# ==========================================================

CENTRO = (-15.8402, -70.0219)
RADIO_M = 3000
CRS_METRICO = "EPSG:32719"
ZONA_HORARIA = timezone(timedelta(hours=-5))

# ==========================================================
# LIMPIEZA DE PUNTOS GPS
# ==========================================================

PRECISION_MAX_M = 25
VEL_MAX_KMH = 90

# ==========================================================
# MAP-MATCHING
# ==========================================================

DIST_MAX_ARISTA_M = 20
MIN_PUNTOS_TRAMO = 2
VEL_ESTACIONADO_KMH = 2
DURACION_ESTACIONADO_S = 120

# ==========================================================
# PERFILES Y COLORES
# ==========================================================

MIN_OBS_FRANJA = 3
MIN_OBS_REFERENCIA = 10
PERCENTIL_REF = 85

UMBRAL_NORMAL = 0.75
UMBRAL_LENTA = 0.50

REF_POR_TIPO = {
    "primary": 45,
    "secondary": 40,
    "tertiary": 35,
    "residential": 30,
    "unclassified": 30,
    "living_street": 20,
    "service": 20,
}
REF_DEFECTO = 30

# ==========================================================
# ANOMALÍAS
# ==========================================================

MIN_OBS_HISTORIAL = 5
VENTANA_HORAS = 1
CAIDA_MIN = 0.50
Z_MIN = 2.0

# ==========================================================
# PRIVACIDAD DE EXPORTACIONES ANONIMIZADAS
# ==========================================================

# Metros que se recortan al inicio y al final de cada recorrido para no
# revelar domicilios ni destinos.
RECORTE_EXTREMOS_M = _int("PUNO_RECORTE_EXTREMOS_M", 200)
# Decimales de coordenadas en exportes anonimizados (4 ≈ 11 m).
DECIMALES_ANONIMO = _int("PUNO_DECIMALES_ANONIMO", 4)
