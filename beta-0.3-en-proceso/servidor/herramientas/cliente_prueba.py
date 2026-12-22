"""Cliente de prueba que se comporta como la app Android.

Sirve para comprobar, desde CUALQUIER red (datos móviles, otra casa), que el
servidor recibe, confirma y no duplica recorridos, antes de salir a campo.

    python herramientas/cliente_prueba.py --url https://xxxx.trycloudflare.com --clave <PUNO_API_KEY>

Genera un recorrido SINTÉTICO de prueba sobre una línea recta en el centro de
Puno. Por defecto lo marca como ``modo=prueba``; elimínalo o exclúyelo desde el
panel (Recorridos → Excluir del análisis) si no quieres que cuente.
"""

import argparse
import hashlib
import json
import math
import random
import ssl
import sys
import time
import urllib.error
import urllib.request
import uuid


def e7(v):
    return int(math.floor(v * 1e7 + 0.5))


def checksum(puntos):
    return hashlib.sha256("\n".join(f"{p['timestamp']}:{e7(p['lat'])}:{e7(p['lon'])}" for p in puntos).encode()).hexdigest()


def peticion(url, metodo="GET", cuerpo=None, cabeceras=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, method=metodo, headers={"Content-Type": "application/json", **(cabeceras or {})})
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def recorrido_sintetico(lat0=-15.8402, lon0=-70.0219, n=60, rumbo=35.0):
    t = int(time.time() * 1000) - n * 2000
    pts = []
    for i in range(n):
        d = i * 2 * 8.0  # 8 m/s, un punto cada 2 s
        lat = lat0 + d * math.cos(math.radians(rumbo)) / 111320 + random.gauss(0, 2) / 111320
        lon = lon0 + d * math.sin(math.radians(rumbo)) / (111320 * math.cos(math.radians(lat0)))
        pts.append({"lat": round(lat, 7), "lon": round(lon, 7), "altitud": 3830.0, "velocidad": 8.0,
                    "precision_gps": 6.0, "rumbo": rumbo, "timestamp": t + i * 2000})
    return pts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="URL pública del servidor (https://…)")
    ap.add_argument("--clave", required=True, help="Clave del proyecto (PUNO_API_KEY)")
    a = ap.parse_args()
    base = a.url.rstrip("/")
    if "127.0.0.1" in base or "localhost" in base:
        print("Aviso: estás probando la dirección local, no la remota.")

    print("1. Salud del servidor…")
    print("  ", peticion(f"{base}/api/v1/salud"))

    disp = "PM-PRUEBA-" + uuid.uuid4().hex[:8].upper()
    print(f"2. Registro del dispositivo seudónimo {disp}…")
    c, r = peticion(f"{base}/api/v1/dispositivos/registro", "POST", {
        "dispositivo_id": disp, "tipo_vehiculo": "prueba", "version_app": "cliente-prueba",
        "consentimiento_version": 2, "consentimiento_fecha": int(time.time() * 1000)}, {"X-API-Key": a.clave})
    if c != 200:
        sys.exit(f"   Registro rechazado ({c}): {r}")
    cab = {"X-API-Key": a.clave, "X-Dispositivo": disp, "Authorization": f"Bearer {r['token']}"}
    print("   política:", r["politica"])

    print("3. Heartbeat…")
    print("  ", peticion(f"{base}/api/v1/heartbeat", "POST", {"en_recorrido": False, "pendientes": 1, "bateria": 80}, cab))

    pts = recorrido_sintetico()
    rec = {"id": str(uuid.uuid4()), "inicio": pts[0]["timestamp"], "fin": pts[-1]["timestamp"], "modo": "prueba",
           "simulado": False, "version_app": "cliente-prueba", "n_puntos": len(pts), "checksum": checksum(pts), "puntos": pts}
    print("4. Envío del recorrido…")
    c, r = peticion(f"{base}/api/v1/recorridos", "POST", rec, cab)
    print(f"   HTTP {c}: estado={r.get('estado')} confirmado={r.get('confirmado')} puntos_guardados={r.get('puntos_guardados')}")
    print("5. Reenvío (debe detectarse como duplicado, sin duplicar datos)…")
    c2, r2 = peticion(f"{base}/api/v1/recorridos", "POST", rec, cab)
    print(f"   HTTP {c2}: estado={r2.get('estado')} confirmado={r2.get('confirmado')}")
    print("6. Verificación independiente…")
    print("  ", peticion(f"{base}/api/v1/recorridos/{rec['id']}/verificacion", cabeceras=cab)[1])
    ok = c == 200 and r.get("confirmado") and r2.get("estado") == "duplicado"
    print("\nRESULTADO:", "CORRECTO – el servidor recibe y confirma desde esta red" if ok else "REVISAR – ver mensajes arriba")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
