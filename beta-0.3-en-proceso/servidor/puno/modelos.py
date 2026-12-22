"""Modelos de entrada validados con Pydantic."""

from typing import Optional

from pydantic import BaseModel, Field, field_validator

from . import config

T_MIN = 1_577_836_800_000  # 2020-01-01 UTC (marcas anteriores se rechazan)


class PuntoIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    altitud: Optional[float] = Field(default=None, ge=-500, le=9000)
    velocidad: Optional[float] = Field(default=None, ge=0, le=120)  # m/s
    precision_gps: Optional[float] = Field(default=None, ge=0, le=100000)
    rumbo: Optional[float] = Field(default=None, ge=0, le=360)
    timestamp: int = Field(ge=T_MIN, le=4_102_444_800_000)


class RecorridoIn(BaseModel):
    """Formato de la versión 1 (se mantiene por compatibilidad)."""
    id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_.:\-]+$")
    dispositivo: Optional[str] = Field(default=None, max_length=64)
    inicio: int
    fin: Optional[int] = None
    simulado: bool = False
    puntos: list[PuntoIn] = Field(min_length=1, max_length=config.MAX_PUNTOS_RECORRIDO)


class RecorridoV2(RecorridoIn):
    n_puntos: int = Field(ge=1)
    checksum: str = Field(min_length=64, max_length=64)
    version_app: Optional[str] = Field(default=None, max_length=32)
    modo: Optional[str] = Field(default=None, max_length=24)

    @field_validator("checksum")
    @classmethod
    def _hex(cls, v):
        int(v, 16)
        return v.lower()


class RegistroIn(BaseModel):
    dispositivo_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    tipo_vehiculo: Optional[str] = Field(default=None, max_length=32)
    alias: Optional[str] = Field(default=None, max_length=60)
    codigo_participante: Optional[str] = Field(default=None, max_length=40)
    modelo: Optional[str] = Field(default=None, max_length=60)
    version_app: Optional[str] = Field(default=None, max_length=32)
    android_sdk: Optional[int] = None
    consentimiento_version: int = Field(ge=1)
    consentimiento_fecha: int


class HeartbeatIn(BaseModel):
    en_recorrido: bool = False
    pendientes: Optional[int] = Field(default=None, ge=0)
    bateria: Optional[int] = Field(default=None, ge=0, le=100)
    version_app: Optional[str] = Field(default=None, max_length=32)


class LoteIn(BaseModel):
    recorridos: list[RecorridoV2] = Field(min_length=1, max_length=50)


class LoginIn(BaseModel):
    usuario: str = Field(max_length=60)
    clave: str = Field(max_length=200)


class FuenteIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    tipo: str = Field(pattern=r"^(taxi|transporte_publico|turismo|movilidad|universidad|recolector|otro)$")
    descripcion: Optional[str] = Field(default=None, max_length=400)


class RevisionIn(BaseModel):
    estado: str = Field(pattern=r"^(posible|confirmada|descartada)$")
    nota: Optional[str] = Field(default=None, max_length=500)


class DispositivoUpd(BaseModel):
    habilitado: Optional[bool] = None
    alias: Optional[str] = Field(default=None, max_length=60)
    nota: Optional[str] = Field(default=None, max_length=500)
