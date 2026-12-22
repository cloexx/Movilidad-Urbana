"""Copias de seguridad de SQLite con verificación de integridad.

Usa la API de respaldo en línea de SQLite (no hace falta detener el
servidor), comprueba ``PRAGMA integrity_check`` sobre la copia, la comprime
y guarda su SHA-256. Conserva las últimas ``RESPALDOS_CONSERVAR`` copias.
"""

import argparse
import gzip
import hashlib
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from . import config


def integridad(ruta: Path) -> str:
    con = sqlite3.connect(ruta)
    try:
        return con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def crear(origen: Path = None, destino: Path = None, etiqueta: str = "manual") -> dict:
    origen = Path(origen or config.DB_PATH)
    destino = Path(destino or config.RESPALDOS)
    destino.mkdir(parents=True, exist_ok=True)
    marca = datetime.now(config.ZONA_HORARIA).strftime("%Y%m%d_%H%M%S")
    tmp = destino / f".{origen.stem}_{marca}.tmp.db"

    fuente = sqlite3.connect(origen)
    copia = sqlite3.connect(tmp)
    try:
        fuente.backup(copia)
    finally:
        copia.close()
        fuente.close()

    estado = integridad(tmp)
    if estado != "ok":
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"La copia no superó la verificación de integridad: {estado}")

    final = destino / f"{origen.stem}_{marca}_{etiqueta}.db.gz"
    with open(tmp, "rb") as f_in, gzip.open(final, "wb", compresslevel=6) as f_out:
        shutil.copyfileobj(f_in, f_out)
    tam_original = tmp.stat().st_size
    tmp.unlink()
    sha = _sha256(final)
    final.with_suffix(final.suffix + ".sha256").write_text(f"{sha}  {final.name}\n", encoding="utf-8")
    depurar(destino)
    return {"archivo": final.name, "bytes": final.stat().st_size, "bytes_sin_comprimir": tam_original,
            "sha256": sha, "integridad": estado}


def listar(destino: Path = None) -> list:
    destino = Path(destino or config.RESPALDOS)
    if not destino.exists():
        return []
    out = []
    for p in sorted(destino.glob("*.db.gz"), reverse=True):
        sha = p.with_suffix(p.suffix + ".sha256")
        out.append({
            "archivo": p.name, "bytes": p.stat().st_size,
            "fecha": datetime.fromtimestamp(p.stat().st_mtime, config.ZONA_HORARIA).isoformat(timespec="seconds"),
            "sha256": sha.read_text().split()[0] if sha.exists() else None,
        })
    return out


def depurar(destino: Path = None, conservar: int = None) -> int:
    conservar = conservar or config.RESPALDOS_CONSERVAR
    archivos = sorted(Path(destino or config.RESPALDOS).glob("*.db.gz"), reverse=True)
    borrados = 0
    for p in archivos[conservar:]:
        p.unlink(missing_ok=True)
        p.with_suffix(p.suffix + ".sha256").unlink(missing_ok=True)
        borrados += 1
    return borrados


def verificar(archivo: Path) -> dict:
    """Comprueba el SHA-256 y la integridad interna de un respaldo."""
    archivo = Path(archivo)
    sha_ok = None
    f_sha = archivo.with_suffix(archivo.suffix + ".sha256")
    if f_sha.exists():
        sha_ok = f_sha.read_text().split()[0] == _sha256(archivo)
    tmp = archivo.with_suffix(".verificar.db")
    with gzip.open(archivo, "rb") as f_in, open(tmp, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    try:
        estado = integridad(tmp)
        con = sqlite3.connect(tmp)
        n = con.execute("SELECT COUNT(*) FROM recorridos").fetchone()[0]
        con.close()
    finally:
        tmp.unlink(missing_ok=True)
    return {"archivo": archivo.name, "sha256_correcto": sha_ok, "integridad": estado, "recorridos": n}


def restaurar(archivo: Path, destino_db: Path) -> Path:
    """Descomprime un respaldo en ``destino_db`` (no sobrescribe)."""
    destino_db = Path(destino_db)
    if destino_db.exists():
        raise FileExistsError(f"{destino_db} ya existe; elige otro nombre")
    with gzip.open(archivo, "rb") as f_in, open(destino_db, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    return destino_db


def main():
    ap = argparse.ArgumentParser(description="Copias de seguridad de la base de datos")
    ap.add_argument("accion", choices=["crear", "listar", "verificar", "restaurar"], nargs="?", default="crear")
    ap.add_argument("--archivo")
    ap.add_argument("--destino")
    a = ap.parse_args()
    if a.accion == "crear":
        print(crear(etiqueta="script"))
    elif a.accion == "listar":
        for r in listar():
            print(r)
    elif a.accion == "verificar":
        print(verificar(Path(a.archivo)))
    else:
        print("Restaurado en", restaurar(Path(a.archivo), Path(a.destino)))


if __name__ == "__main__":
    main()
