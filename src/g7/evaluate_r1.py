"""Tamanos del motor y densidad del aire. Extracto literal de un modulo anterior del Grupo 7: solo lo que usa el codigo publicado."""
import json, sqlite3
from collections import Counter
from pathlib import Path

RHO=101325.0*(1-2.25577e-05*6.70)**5.2559/(287.0*(20.0+273.15)*(1+1.6077687*1e-5))


def obj(p):return json.loads(Path(p).read_bytes())


def salida(run):return run/obj(run/'effective.json')['output']


def tamanos(run):
    db=sqlite3.connect((salida(run)/'eplusout.sql').resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:rows=db.execute('select CompType,CompName,Description,Units,Value from ComponentSizes').fetchall()
    finally:db.close()
    seen=Counter();out={}
    for *key,value in rows:                # el motor repite alguna fila: se numeran para no perder ninguna
        seen[tuple(key)]+=1;out[(*key,seen[tuple(key)])]=value
    return out
