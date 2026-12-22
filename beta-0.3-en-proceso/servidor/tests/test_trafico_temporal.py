import base64
import csv
import io
import sqlite3
from datetime import date, datetime, timedelta

from puno import config, trafico_temporal as t


def test_semana_candelaria():
    d=t.simulado(date(2026,2,5),date(2026,2,11))
    n=len(d["aristas"]); m=base64.b64decode(d["matriz_b64"])
    assert n==4139 and len(m)==n*168
    assert 0 not in m[99*n:100*n]
    assert m[108*n:109*n].count(0)==8
    assert sum(x<50 for x in m[108*n:109*n]) > sum(x<50 for x in m[99*n:100*n])
    sub=t.simulado(date(2026,2,9),date(2026,2,9))
    assert base64.b64decode(sub["matriz_b64"])==m[96*n:120*n]
    rows=list(csv.DictReader(io.StringIO("".join(t.columnas_csv(sub)).lstrip("\ufeff"))))
    assert len(rows)==n*24 and rows[n*12]["hora_local"]=="12:00"
    assert sum(x["estado"]=="cerrada" for x in rows[n*12:n*13])==8


def test_real_fecha_hora_y_muestras():
    con=sqlite3.connect(":memory:")
    con.executescript("""CREATE TABLE aristas(edge_id,u,v,nombre,tipo,longitud_m,geometria);
    CREATE TABLE referencias(edge_id,vel_ref);
    CREATE TABLE observaciones(edge_id,t_inicio,velocidad_kmh,simulado);""")
    con.execute("INSERT INTO aristas VALUES ('e',1,2,'Calle','residential',10,'LINESTRING (-70.02 -15.84,-70.021 -15.84)')")
    con.execute("INSERT INTO referencias VALUES ('e',30)")
    b=int(datetime(2026,2,9,12,tzinfo=config.ZONA_HORARIA).timestamp()*1000)
    con.executemany("INSERT INTO observaciones VALUES(?,?,?,?)",[
        ("e",b,9,0),("e",b+1000,12,0),("e",b+2000,9,0),("e",b,90,1),
        ("e",b+3600000,30,0),("e",b-86400000,30,0)])
    d=t.real(con,date(2026,2,9),date(2026,2,9))
    m=base64.b64decode(d["matriz_b64"])
    assert m[12]==33 and m[13]==254 and m[11]==255
    assert 0 not in m  # lentitud real no implica cierre
    assert int.from_bytes(base64.b64decode(d["vel_b64"])[24:26],"little")==100
    con.close()
