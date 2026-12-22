"""Supervisor: mantiene vivos el servidor y el túnel de Cloudflare.

    python -m puno.supervisor            # iniciar (bloquea)
    python -m puno.supervisor detener    # pedir la detención
    python -m puno.supervisor estado     # ver si está en ejecución

* Reinicia el servidor si se cae o si deja de responder a /api/v1/salud.
* Si ``PUNO_TUNEL=rapido`` lanza ``cloudflared tunnel --url`` y guarda la URL
  pública temporal en ``datos/url_publica.txt``.
* Si ``PUNO_TUNEL=token`` lanza ``cloudflared tunnel run --token <PUNO_TUNEL_TOKEN>``
  (túnel con nombre y dominio fijo: recomendado para producción).
* ``PUNO_TUNEL=no`` desactiva el túnel (por ejemplo, en un VPS con Caddy).
"""

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from . import config

PID = config.DATOS / "supervisor.pid"
BANDERA = config.DATOS / "detener.bandera"
REGISTRO = config.LOGS / "supervisor.log"
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def _log(msg: str) -> None:
    config.LOGS.mkdir(parents=True, exist_ok=True)
    linea = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(linea, flush=True)
    with open(REGISTRO, "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def _cloudflared() -> str:
    ruta = os.environ.get("PUNO_CLOUDFLARED") or shutil.which("cloudflared")
    if not ruta:
        local = config.RAIZ / "herramientas" / ("cloudflared.exe" if os.name == "nt" else "cloudflared")
        ruta = str(local) if local.exists() else None
    return ruta


def _flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


class Proceso:
    def __init__(self, nombre, comando, lector=None):
        self.nombre, self.comando, self.lector = nombre, comando, lector
        self.p = None
        self.reinicios = 0
        self.ultimo_inicio = 0

    def iniciar(self):
        self.ultimo_inicio = time.time()
        config.LOGS.mkdir(parents=True, exist_ok=True)
        log = open(config.LOGS / f"{self.nombre}_salida.log", "a", encoding="utf-8")
        self.p = subprocess.Popen(self.comando, cwd=config.SERVIDOR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding="utf-8", errors="replace", creationflags=_flags())

        def leer():
            for linea in self.p.stdout:
                log.write(linea)
                log.flush()
                if self.lector:
                    self.lector(linea)
        threading.Thread(target=leer, daemon=True).start()
        _log(f"{self.nombre} iniciado (pid {self.p.pid})")

    def vivo(self):
        return self.p is not None and self.p.poll() is None

    def detener(self):
        if self.vivo():
            self.p.terminate()
            try:
                self.p.wait(15)
            except subprocess.TimeoutExpired:
                self.p.kill()
            _log(f"{self.nombre} detenido")

    def vigilar(self):
        if self.vivo():
            return
        if self.p is not None:
            _log(f"{self.nombre} terminó con código {self.p.returncode}; reiniciando")
        espera = min(60, 2 ** min(self.reinicios, 6))
        if time.time() - self.ultimo_inicio > 600:
            self.reinicios = 0
        time.sleep(espera if self.p is not None else 0)
        self.reinicios += 1
        self.iniciar()


def _salud() -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{config.PUERTO}/api/v1/salud", timeout=10) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def _guardar_url(linea: str):
    m = URL_RE.search(linea)
    if m:
        config.ARCHIVO_URL_TUNEL.write_text(m.group(0), encoding="utf-8")
        _log(f"URL pública del túnel: {m.group(0)}")


def iniciar():
    config.DATOS.mkdir(parents=True, exist_ok=True)
    if PID.exists():
        try:
            viejo = int(PID.read_text())
            if _pid_vivo(viejo):
                print(f"El supervisor ya está en ejecución (pid {viejo}).")
                return
        except ValueError:
            pass
    PID.write_text(str(os.getpid()))
    BANDERA.unlink(missing_ok=True)
    procesos = [Proceso("servidor", [sys.executable, "-m", "puno.servidor"])]

    modo = os.environ.get("PUNO_TUNEL", "rapido").lower()
    cf = _cloudflared()
    if modo in ("rapido", "token"):
        if not cf:
            _log("cloudflared no encontrado: instala con instalar_cloudflared.bat. El servidor seguirá solo en la red local.")
        elif modo == "rapido":
            config.ARCHIVO_URL_TUNEL.unlink(missing_ok=True)
            procesos.append(Proceso("tunel", [cf, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{config.PUERTO}"], _guardar_url))
        else:
            token = os.environ.get("PUNO_TUNEL_TOKEN", "")
            if not token:
                _log("PUNO_TUNEL=token pero falta PUNO_TUNEL_TOKEN en .env")
            else:
                procesos.append(Proceso("tunel", [cf, "tunnel", "--no-autoupdate", "run", "--token", token]))

    fallos = 0
    ultimo_chequeo = time.time()
    try:
        for p in procesos:
            p.iniciar()
        while not BANDERA.exists():
            time.sleep(2)
            for p in procesos:
                p.vigilar()
            if time.time() - ultimo_chequeo > 60:
                ultimo_chequeo = time.time()
                fallos = 0 if _salud() else fallos + 1
                if fallos >= 3:
                    _log("El servidor no responde a /api/v1/salud; reiniciando")
                    procesos[0].detener()
                    fallos = 0
    except KeyboardInterrupt:
        pass
    finally:
        for p in procesos:
            p.detener()
        PID.unlink(missing_ok=True)
        BANDERA.unlink(missing_ok=True)
        _log("Supervisor detenido")


def _pid_vivo(pid: int) -> bool:
    if os.name == "nt":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def detener(esperar: int = 40):
    if not PID.exists():
        print("El supervisor no está en ejecución.")
        return
    BANDERA.write_text("1")
    for _ in range(esperar):
        if not PID.exists():
            print("Servidor detenido.")
            return
        time.sleep(1)
    print("No se detuvo a tiempo; revisa datos/logs/supervisor.log")


def estado():
    vivo = PID.exists() and _pid_vivo(int(PID.read_text() or 0))
    url = config.ARCHIVO_URL_TUNEL.read_text().strip() if config.ARCHIVO_URL_TUNEL.exists() else None
    print(json.dumps({"supervisor": "en ejecución" if vivo else "detenido", "salud_servidor": _salud(),
                      "url_publica": config.URL_PUBLICA or url}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "iniciar"
    {"iniciar": iniciar, "detener": detener, "estado": estado}.get(accion, iniciar)()
