"""Configuración central del proyecto."""

import os
from datetime import timedelta, timezone
from pathlib import Path
# --- Carpetas ---

SERVIDOR = Path(__file__).resolve().parent.parent

DATOS = Path(os.environ.get("PUNO_DATOS", SERVIDOR / "datos"))

DB_PATH = DATOS / "puno.db"

EXPORTES = DATOS / "exportes"

VISUALIZADOR = SERVIDOR.parent / "visualizador"


API_KEY = os.environ.get("PUNO_API_KEY", "cambia-esta-clave")

# --- Zona piloto ---

CENTRO = (-15.8402, -70.0219)

RADIO_M = 3000

CRS_METRICO = "EPSG:32719"

ZONA_HORARIA = timezone(timedelta(hours=-5))

# --- Limpieza de puntos GPS ---

PRECISION_MAX_M = 25

VEL_MAX_KMH = 90
# --- Map-matching ---

DIST_MAX_ARISTA_M = 20

MIN_PUNTOS_TRAMO = 2

VEL_ESTACIONADO_KMH = 2

DURACION_ESTACIONADO_S = 120

# --- Perfiles y colores ---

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
    "service": 20
}

REF_DEFECTO = 30
# --- Anomalías ---

MIN_OBS_HISTORIAL = 5

VENTANA_HORAS = 1

CAIDA_MIN = 0.50

Z_MIN = 2.0