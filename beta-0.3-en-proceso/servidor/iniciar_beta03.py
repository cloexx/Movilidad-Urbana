"""Inicio local aislado. No conecta con Railway ni escribe en el proyecto anterior."""
import hashlib
import os
import secrets
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "datos"
DATA.mkdir(exist_ok=True)
# Las rutas se fijan aquí aun si el entorno de otra beta sigue configurado.
for k,v in {
    "PUNO_DATOS":str(DATA), "PUNO_DB":str(DATA/"puno.db"),
    "PUNO_SIM_DB":str(DATA/"simulacion.db"), "PUNO_RESPALDOS":str(DATA/"respaldos"),
    "PUNO_ENV":str(DATA/"beta03.env"), "PUNO_PANEL_SOLO_LOCAL":"1",
    "PUNO_HOST":"127.0.0.1", "PUNO_PUERTO":"8003",
    "PUNO_PERMITIR_SIMULADOS":"0", "PUNO_URL_PUBLICA":"",
}.items():
    os.environ[k]=v

env = DATA/"beta03.env"
if not env.exists():
    password=secrets.token_urlsafe(15)
    salt=secrets.token_hex(16)
    iterations=250000
    hashed=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),iterations).hex()
    env.write_text(f"PUNO_ADMIN_USUARIO=admin\nPUNO_ADMIN_CLAVE_HASH=pbkdf2${iterations}${salt}${hashed}\nPUNO_SECRETO={secrets.token_hex(32)}\nPUNO_API_KEY={secrets.token_hex(32)}\n",encoding="utf-8")
    (DATA/"ACCESO_LOCAL.txt").write_text("Usuario: admin\nClave: "+password+"\nSolo para esta beta local en http://127.0.0.1:8003/panel/\n",encoding="utf-8")
# No heredar credenciales de Railway ni de otra versión.
for key in ("PUNO_ADMIN_USUARIO","PUNO_ADMIN_CLAVE_HASH","PUNO_ADMIN_CLAVE","PUNO_SECRETO","PUNO_API_KEY"):
    os.environ.pop(key,None)

if __name__=="__main__":
    from cloud_start import seed_graph
    n=seed_graph()
    print(f"Beta 0.3 en proceso | {n} aristas OSM | http://127.0.0.1:8003/panel/")
    print(f"Credenciales locales: {DATA/'ACCESO_LOCAL.txt'}")
    import uvicorn
    uvicorn.run("puno.api:app",host="127.0.0.1",port=8003)
