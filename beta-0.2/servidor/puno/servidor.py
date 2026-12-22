"""Arranque del servidor central con tareas automáticas.

    python -m puno.servidor

* registra logs rotativos en ``datos/logs/servidor.log``
* procesa recorridos nuevos cada ``PUNO_PROCESAR_CADA_MIN`` minutos
* crea una copia de seguridad cada ``PUNO_RESPALDO_CADA_H`` horas
* escucha en ``PUNO_HOST:PUNO_PUERTO`` (por defecto 127.0.0.1:8001). El acceso
  desde Internet lo da el túnel de Cloudflare, que se conecta localmente.
"""

import logging
import logging.handlers
import threading
import time

import uvicorn

from . import config, db, respaldos

log = logging.getLogger("puno")


def configurar_logs() -> None:
    config.LOGS.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    archivo = logging.handlers.RotatingFileHandler(config.LOGS / "servidor.log", maxBytes=5_000_000,
                                                   backupCount=10, encoding="utf-8")
    archivo.setFormatter(fmt)
    consola = logging.StreamHandler()
    consola.setFormatter(fmt)
    raiz = logging.getLogger()
    raiz.setLevel(logging.INFO)
    raiz.handlers[:] = [archivo, consola]
    for nombre in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(nombre)
        lg.handlers[:] = []
        lg.propagate = True


def _tarea_proceso(parar: threading.Event) -> None:
    from . import pipeline
    while not parar.wait(config.PROCESAR_CADA_MIN * 60):
        try:
            con = db.conectar()
            try:
                pend = con.execute("SELECT COUNT(*) FROM recorridos WHERE procesado=0 AND excluido=0").fetchone()[0]
                if pend and con.execute("SELECT 1 FROM aristas LIMIT 1").fetchone() and not pipeline.CANDADO.locked():
                    res = pipeline.ejecutar(con)
                    log.info("Procesamiento automático: %s", {k: v for k, v in res.items() if k != "exportados"})
            finally:
                con.close()
        except Exception:  # noqa: BLE001
            log.exception("Fallo en el procesamiento automático")


def _tarea_respaldo(parar: threading.Event) -> None:
    # Primer respaldo a los 5 minutos de arrancar si nunca se hizo uno hoy.
    espera = 300
    while not parar.wait(espera):
        espera = config.RESPALDO_CADA_H * 3600
        try:
            ultimo = respaldos.listar()
            if ultimo and (time.time() - _mtime(ultimo[0]["archivo"])) < config.RESPALDO_CADA_H * 3600 * 0.9:
                continue
            r = respaldos.crear(etiqueta="auto")
            log.info("Respaldo automático: %s", r["archivo"])
        except Exception:  # noqa: BLE001
            log.exception("Fallo en el respaldo automático")


def _mtime(nombre: str) -> float:
    try:
        return (config.RESPALDOS / nombre).stat().st_mtime
    except OSError:
        return 0


def main() -> None:
    configurar_logs()
    if config.API_KEY == "cambia-esta-clave":
        log.warning("PUNO_API_KEY tiene el valor por defecto. Ejecuta configurar.bat antes de usar el servidor con participantes.")
    if config.HOST not in ("127.0.0.1", "localhost"):
        log.warning("El servidor escucha en %s: asegúrate de que el firewall no lo exponga directamente.", config.HOST)
    con = db.conectar()
    try:
        from . import nodos
        nodos.asegurar_nodos(con)
        db.registrar(con, "servidor", f"Servidor {config.VERSION} iniciado en {config.HOST}:{config.PUERTO}")
    finally:
        con.close()
    parar = threading.Event()
    if config.PROCESAR_CADA_MIN > 0:
        threading.Thread(target=_tarea_proceso, args=(parar,), daemon=True, name="proceso").start()
    if config.RESPALDO_CADA_H > 0:
        threading.Thread(target=_tarea_respaldo, args=(parar,), daemon=True, name="respaldo").start()
    log.info("Escuchando en http://%s:%s  (panel: /panel/)", config.HOST, config.PUERTO)
    try:
        uvicorn.run("puno.api:app", host=config.HOST, port=config.PUERTO, log_config=None,
                    proxy_headers=True, forwarded_allow_ips="127.0.0.1", access_log=True)
    finally:
        parar.set()


if __name__ == "__main__":
    main()
