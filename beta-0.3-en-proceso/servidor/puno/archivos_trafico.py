"""Biblioteca independiente de datasets de video e importador validado."""
import base64
import binascii
import csv
import json
import math
import re
import sys
import uuid
import zipfile
from array import array
from datetime import date, datetime, timedelta
from pathlib import Path

from . import config, trafico_temporal as t

MAX_BYTES = 100 * 1024 * 1024
UNKNOWN = 255


def carpeta():
    p = config.DATOS / "datasets_video"
    p.mkdir(parents=True, exist_ok=True)
    return p


def titulo(nombre):
    return Path(str(nombre).replace("\\","/")).name[:150]


def guardar(d, nombre, verificado=False):
    ident = uuid.uuid4().hex
    origen = d.get("origen") or ("simulado" if d["fuente"]=="candelaria" else "real" if d["fuente"]=="real" else "desconocido")
    datos = {**d, "fuente":"archivo", "origen":origen, "nombre_dataset":titulo(nombre),
             "origen_verificado":bool(verificado), "archivo_id":ident}
    meta = {"id":ident,"nombre":datos["nombre_dataset"],"desde":datos["dias"][0]["fecha"],
            "hasta":datos["dias"][-1]["fecha"],"origen":origen,"horas":datos["horas"],
            "aristas":len(datos["aristas"]),"tipo":"guardado"}
    base=carpeta()
    archivo=base/(ident+".json")
    try:
        with archivo.open("x",encoding="utf-8") as f:
            json.dump(datos,f,ensure_ascii=False,separators=(",",":"),allow_nan=False)
        (base/(ident+".meta")).write_text(json.dumps(meta,ensure_ascii=False),encoding="utf-8")
    except Exception:
        archivo.unlink(missing_ok=True)
        raise
    return meta


def catalogo():
    base=carpeta()
    salida=[]
    for p in sorted(base.glob("*.meta"),key=lambda x:x.stat().st_mtime,reverse=True):
        try:
            m=json.loads(p.read_text(encoding="utf-8"))
            if (base/(p.stem+".json")).is_file(): salida.append(m)
        except (OSError,ValueError): continue
    # También aparecen exportes originales de observaciones del propio servidor.
    root=config.EXPORTES.resolve()
    if root.exists():
        for p in sorted(root.rglob("*"), key=lambda p:p.stat().st_mtime,reverse=True):
            if (p.is_file() and p.suffix.lower() in (".csv",".json",".xlsx") and
                    p.name.startswith(("observaciones","trafico_")) and root in p.resolve().parents):
                salida.append({"id":"exporte:"+p.relative_to(root).as_posix(),"nombre":p.name,
                               "tipo":"exporte","bytes":p.stat().st_size,"origen":"por_importar"})
                if len(salida)>=300: break
    return salida


def resolver(ident):
    if ident.startswith("exporte:"):
        base=config.EXPORTES.resolve(); p=(base/ident[8:]).resolve()
        if base not in p.parents or not p.name.startswith(("observaciones","trafico_")) or p.suffix.lower() not in (".csv",".json",".xlsx"):
            raise ValueError("Archivo no permitido.")
    elif re.fullmatch("[a-f0-9]{32}",ident):
        base=carpeta().resolve(); p=(base/(ident+".json")).resolve()
        if base not in p.parents: raise ValueError("Archivo no permitido.")
    else: raise ValueError("Identificador de dataset inválido.")
    if not p.is_file(): raise FileNotFoundError("No existe el dataset.")
    if p.stat().st_size>MAX_BYTES: raise ValueError("El archivo supera 100 MB.")
    return p


def _numero(v, nombre):
    try: x=float(v)
    except (ValueError,TypeError): raise ValueError(f"{nombre} inválido: {v!r}") from None
    if not math.isfinite(x): raise ValueError(f"{nombre} no es finito.")
    return x


def _bytes(s, n):
    try: b=base64.b64decode(s,validate=True)
    except (TypeError,ValueError,binascii.Error): raise ValueError("Matriz base64 inválida.") from None
    if len(b)!=n: raise ValueError("La matriz no coincide con fechas y aristas.")
    return b


def validar_compacto(d):
    if not isinstance(d,dict): raise ValueError("JSON inválido.")
    dias=d.get("dias"); aristas=d.get("aristas"); horas=d.get("horas")
    if not isinstance(dias,list) or not 1<=len(dias)<=7 or horas!=24*len(dias):
        raise ValueError("El JSON temporal debe contener de 1 a 7 días completos.")
    if not isinstance(aristas,list) or not 1<=len(aristas)<=10000:
        raise ValueError("Cantidad de aristas inválida.")
    if any(not isinstance(x,dict) for x in dias) or any(not isinstance(e,dict) for e in aristas):
        raise ValueError("Metadatos de fechas o aristas inválidos.")
    fs=[date.fromisoformat(x["fecha"]) for x in dias]
    if fs!=t.fechas(fs[0],fs[-1]): raise ValueError("Las fechas deben ser consecutivas.")
    clean=[]; ids=set(); vertices=0
    for e in aristas:
        ident=str(e["id"])
        if not ident or ident in ids or len(ident)>150: raise ValueError("ID de arista duplicado o inválido.")
        ids.add(ident)
        coords=e["coords"]
        if not isinstance(coords,list) or not 2<=len(coords)<=10000: raise ValueError("Geometría inválida.")
        vertices+=len(coords)
        if vertices>400000: raise ValueError("Demasiados vértices.")
        geo=[]
        for pt in coords:
            if not isinstance(pt,list) or len(pt)!=2: raise ValueError("Coordenada inválida.")
            lon,lat=(_numero(pt[0],"Longitud"),_numero(pt[1],"Latitud"))
            if not -180<=lon<=180 or not -90<=lat<=90: raise ValueError("Coordenada fuera de rango.")
            geo.append([lon,lat])
        libre=_numero(e["vel_libre"],"Velocidad de referencia"); longitud=_numero(e["longitud_m"],"Longitud del tramo")
        if not 0<libre<=200 or longitud<=0: raise ValueError("Referencia o longitud de tramo inválida.")
        clean.append({"id":ident,"nombre":str(e.get("nombre","Sin nombre"))[:200],"tipo":str(e.get("tipo",""))[:100],
                      "vel_libre":libre,"longitud_m":longitud,"coords":geo})
    n=horas*len(clean); matriz=_bytes(d.get("matriz_b64"),n)
    if any(x>100 and x not in (254,255) for x in matriz): raise ValueError("Estado de tráfico inválido.")
    out={"fuente":"archivo","modelo":"archivo-temporal","inicio":fs[0].isoformat(),"horas":horas,"zona_horaria":"America/Lima",
         "aristas":clean,"dias":[{"fecha":f.isoformat(),"evento":str(a.get("evento","Dataset importado"))[:120]} for f,a in zip(fs,dias)],
         "matriz_b64":t.b64(matriz),"origen":d.get("origen") if d.get("origen") in ("real","simulado","mixto","desconocido") else ("simulado" if d.get("fuente")=="candelaria" else "real" if d.get("fuente")=="real" else "desconocido"),
         "aviso":"Dataset importado; origen y cierres declarados por el archivo, no verificados."}
    if bool(d.get("vel_b64"))!=bool(d.get("muestras_b64")): raise ValueError("Faltan velocidades o muestras.")
    for k in ("vel_b64","muestras_b64"):
        if d.get(k): out[k]=t.b64(_bytes(d[k],n*2))
    return out


def recortar(d, desde=None, hasta=None):
    a0=date.fromisoformat(d["dias"][0]["fecha"]); b0=date.fromisoformat(d["dias"][-1]["fecha"])
    a=desde or a0;b=hasta or b0
    if a<a0 or b>b0: raise ValueError(f"El archivo contiene fechas de {a0} a {b0}.")
    fs=t.fechas(a,b); i=(a-a0).days*24; j=i+len(fs)*24; n=len(d["aristas"])
    out={**d,"inicio":a.isoformat(),"horas":j-i,"dias":d["dias"][i//24:j//24]}
    for k,w in (("matriz_b64",1),("vel_b64",2),("muestras_b64",2)):
        if d.get(k): out[k]=t.b64(base64.b64decode(d[k])[i*n*w:j*n*w])
    return out


def _filas(p, objeto=None):
    if p.suffix.lower()==".json":
        rows=objeto.get("datos") if isinstance(objeto,dict) else objeto
        if not isinstance(rows,list): raise ValueError("JSON: se requiere una matriz temporal o una lista de observaciones.")
        yield from rows
        return
    if p.suffix.lower()==".xlsx":
        from openpyxl import load_workbook
        # Límite de expansión para archivos comprimidos recibidos del usuario.
        with zipfile.ZipFile(p) as z:
            if sum(i.file_size for i in z.infolist())>350*1024*1024:
                raise ValueError("Excel demasiado grande al descomprimirse; usa CSV o un periodo menor.")
        wb=load_workbook(p,read_only=True,data_only=True,keep_links=False)
        try:
            ws=wb["observaciones"] if "observaciones" in wb.sheetnames else wb[wb.sheetnames[0]]
            if ws.max_column>100 or ws.max_row>1000000: raise ValueError("Excel supera los límites de filas o columnas.")
            it=ws.iter_rows(values_only=True); head=next(it,())
            if not {"edge_id","id_arista"} & set(head): raise ValueError("Excel: falta edge_id o id_arista.")
            for row in it:
                if any(x is not None for x in row): yield dict(zip(head,row))
        finally: wb.close()
        return
    with p.open(encoding="utf-8-sig",newline="") as f:
        # Los CSV del simulador antiguo pueden incluir una línea de aviso.
        pos=f.tell()
        if not f.readline().startswith("#"): f.seek(pos)
        reader=csv.DictReader(f)
        if not reader.fieldnames or not ({"edge_id","id_arista"} & set(reader.fieldnames)):
            raise ValueError("CSV: falta edge_id o id_arista. Usa observaciones, no puntos GPS crudos.")
        yield from reader


def _hora(r):
    marca=r.get("fecha_hora_local") or r.get("inicio_local")
    if marca:
        d=datetime.fromisoformat(str(marca))
        if d.tzinfo: d=d.astimezone(config.ZONA_HORARIA)
        return d.date(),d.hour
    fecha=date.fromisoformat(str(r.get("fecha") or "").split(" ")[0])
    valor=r.get("hora_local",r.get("hora"))
    h=int(str(valor).split(":")[0])
    if not 0<=h<=23: raise ValueError("Hora fuera de 0–23.")
    return fecha,h


def importar(p,con,desde=None,hasta=None):
    if p.stat().st_size>MAX_BYTES: raise ValueError("El archivo supera 100 MB.")
    obj=None
    if p.suffix.lower()==".json":
        with p.open(encoding="utf-8-sig") as f: obj=json.load(f)
        if isinstance(obj,dict) and "matriz_b64" in obj: return recortar(validar_compacto(obj),desde,hasta)
    red,_=t.red_vial(con)
    ids={e["id"]:i for i,e in enumerate(red)}; n=len(red)
    if not n: raise ValueError("No hay grafo vial cargado.")
    menor=mayor=None; total=0
    for r in _filas(p,obj):
        if not isinstance(r,dict): raise ValueError("La fila no es un objeto.")
        f,_=_hora(r); menor=min(menor,f) if menor else f; mayor=max(mayor,f) if mayor else f
        total+=1
    if not total: raise ValueError("El archivo no contiene registros.")
    a=desde or menor; b=hasta or mayor
    if a<menor or b>mayor: raise ValueError(f"Fechas del archivo: {menor} a {mayor}.")
    try: fs=t.fechas(a,b)
    except ValueError: raise ValueError(f"Archivo con fechas {menor} a {mayor}. Elige un intervalo de hasta 7 días.") from None
    h=len(fs)*24; size=h*n
    sums=array("d",[0])*size; counts=array("I",[0])*size; actual=array("I",[0])*size
    marked=bytearray([255])*size; agregado=bytearray(size); refs={}; ignoradas=0; usadas=0; origen=set()
    estados={"rapida":75,"normal":50,"saturada":1,"cerrada":0,"insuficiente":254,"sin_datos":255}
    for r in _filas(p,obj):
        f,hora=_hora(r)
        if not a<=f<=b: continue
        ident=str(r.get("edge_id") or r.get("id_arista") or "")
        i=ids.get(ident)
        if i is None: ignoradas+=1; continue
        usadas+=1; k=((f-a).days*24+hora)*n+i
        sim=str(r.get("simulado","")).lower()
        origen.add("simulado" if sim in ("1","true") else "real" if sim in ("0","false") else "desconocido")
        estado=str(r.get("estado","")).strip().lower()
        if estado=="sin_datos": continue
        vel=r.get("velocidad_kmh",r.get("vel_simulada_kmh",r.get("velocidad_media_kmh")))
        if estado=="cerrada": vel=0
        if vel is None or vel=="": continue
        v=_numero(vel,"Velocidad")
        if not 0<=v<=250: raise ValueError("Velocidad fuera de 0–250 km/h.")
        referencia=r.get("referencia_kmh",r.get("vel_libre_kmh"))
        if referencia not in (None,""):
            ref=_numero(referencia,"Referencia")
            if not 0<ref<=200: raise ValueError("Referencia fuera de rango.")
            if i in refs and abs(ref-refs[i])>.1: raise ValueError("La misma arista tiene referencias de velocidad diferentes.")
            refs[i]=ref
        raw=bool(r.get("fecha_hora_local"))
        m=r.get("muestras")
        c=int(m) if m not in (None,"") else 1
        if c<0 or c>1000000: raise ValueError("Cantidad de muestras inválida.")
        if m not in (None,"") and c==0 and estado!="cerrada": continue
        w=max(1,c)
        sums[k]+=v*w; counts[k]+=w
        # Para filas agregadas sin recuento explícito no se presume falta de muestras.
        if raw or m not in (None,""): actual[k]+=c
        else: agregado[k]=1
        if estado in estados: marked[k]=estados[estado] if marked[k]==255 or marked[k]==estados[estado] else 253
        elif marked[k]!=255: marked[k]=253
    if not usadas: raise ValueError("No hay registros con aristas reconocidas en las fechas seleccionadas.")
    for i,ref in refs.items(): red[i]["vel_libre"]=ref
    ratios=bytearray([255])*size; velocidades=array("H",[0])*size; muestras=array("H",[0])*size
    for k,c in enumerate(counts):
        if not c: continue
        v=sums[k]/c; velocidades[k]=min(65535,round(v*10)); muestras[k]=min(actual[k],65535)
        q=max(1,min(100,round(v/red[k%n]["vel_libre"]*100)))
        mark=marked[k]
        if mark==0: q=0
        elif mark==254: q=254
        elif mark==75: q=max(75,q)
        elif mark==50: q=min(74,max(50,q))
        elif mark==1: q=min(49,q)
        elif actual[k]<3 and not agregado[k]: q=254
        ratios[k]=q
    if sys.byteorder!="little": velocidades.byteswap();muestras.byteswap()
    origen=next(iter(origen)) if len(origen)==1 else "mixto"
    return {"fuente":"archivo","origen":origen,"modelo":"csv-importado","inicio":a.isoformat(),"horas":h,
        "zona_horaria":"America/Lima","aristas":red,"dias":[{"fecha":f.isoformat(),"evento":"Dataset importado"} for f in fs],
        "matriz_b64":t.b64(ratios),"vel_b64":t.b64(velocidades),"muestras_b64":t.b64(muestras),
        "aviso":f"Archivo importado; datos y cierres no verificados. {usadas} filas con arista reconocida; {ignoradas} filas de aristas desconocidas omitidas."}
