"""Directorio congelado de un ensayo, como lo dejaba el lanzador del laboratorio, sin contenedores ni autorizaciones."""
import datetime
import hashlib
import json
import os
import re

from comun import G7, LAB, RUN
import control_c
import evaluar_c
import rutas
import trayectoria as tr
import transferencia

STAGE = 'S_run'
# Solo lo que el controlador lee dentro del contenedor
ENTRADAS = ('control_c.py', 'estados.py', 'rbc.py', 'politicas.py', 'trayectoria.py', 'umbrales.json', 'signals.json')
sha = evaluar_c.sha


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def planta(raw, T, dia_inicial, dias):
    """Planta de referencia con Timestep=T y el RunPeriod del episodio; ningun otro byte cambia."""
    raw = tr.planta(raw, T)
    ini = datetime.date(2025, 1, 1) + datetime.timedelta(dia_inicial - 1)
    fin = ini + datetime.timedelta(dias - 1)
    a = raw.index(b'"RunPeriod": {')
    b = raw.index(b'"RunPeriodControl', a)
    bloque = raw[a:b]
    for campo, valor in (('begin_month', ini.month), ('begin_day_of_month', ini.day), ('end_month', fin.month),
                         ('end_day_of_month', fin.day), ('day_of_week_for_start_day', ini.strftime('%A'))):
        bloque, n = re.subn(rb'("%s": )(\d+|"\w+")' % campo.encode(),
                            lambda m: m[1] + json.dumps(valor).encode(), bloque)
        need(n == 1, 'RunPeriod: campo no localizado una sola vez ' + campo)
    return raw[:a] + bloque + raw[b:]


def escribir(path, data):
    with path.open('xb') as f:
        f.write(data if isinstance(data, bytes) else (json.dumps(data, indent=2, sort_keys=True) + '\n').encode())
    os.chmod(path, 0o600)


def preparar(nombre, base, ensayo=None):
    """Directorio de un ensayo, congelado. Si ya existe falla: un solo intento."""
    del_dataset, ensayo = ensayo is not None, ensayo or evaluar_c.ensayo_de(nombre)
    clima = control_c.clima_de(evaluar_c.UMBRALES, ensayo)
    meteo = {}
    for ext in ('epw', 'stat'):
        data = (LAB / 'climas' / f"{clima['archivo']}.{ext}").read_bytes()
        need(hashlib.sha256(data).hexdigest() == clima[ext], f'huella del {ext} distinta de la del clima {nombre}')
        meteo[f"{clima['archivo']}.{ext}"] = data
    p = base / nombre
    for d in (p, p / STAGE, p / 'run'):
        d.mkdir(mode=0o700)
    for n in ENTRADAS:
        escribir(p / n, (G7 / n).read_bytes())
    for n, data in meteo.items():
        escribir(p / n, data)
    escribir(p / 'ensayo.json', ensayo)
    escribir(p / 'earth.json', dict(fuente_sha256=sha(evaluar_c.CSV),
                                    u=evaluar_c.carga_csv(ensayo['dia_inicial'], ensayo['dias'])))
    escribir(p / 'plant.epJSON', planta((RUN / 'plant.epJSON').read_bytes(), ensayo['T'], ensayo['dia_inicial'], ensayo['dias']))
    if nombre in transferencia.ENSAYOS and transferencia.C1.exists():
        need(sha(p / 'plant.epJSON') == sha(transferencia.C1 / 'plant.epJSON'), 'planta distinta de la de C1')
    lock = {n: sha(p / n) for n in [*ENTRADAS, *meteo, 'ensayo.json', 'earth.json', 'plant.epJSON']}
    escribir(p / 'runtime-lock.json', lock)
    escribir(p / STAGE / 'payload.py', (G7 / 'payload_c.py').read_bytes())
    escribir(p / STAGE / 'plan.json', dict(network='none', case=nombre))
    orden = transferencia.ENSAYOS if nombre in transferencia.ENSAYOS else evaluar_c.ENSAYOS
    anteriores = () if del_dataset else orden[:orden.index(nombre)]
    anclas = [rutas.CSV] + [transferencia.C1 / rel for rel in evaluar_c.ANCLADOS]
    anclas += [transferencia.lugar(base, n) / n / rel for n in anteriores for rel in evaluar_c.ANCLADOS]
    escribir(p / 'freeze.json', dict(files=dict(lock, **{'runtime-lock.json': sha(p / 'runtime-lock.json')}),
                                     anchors={str(f): sha(f) for f in anclas if f.is_file()}))
    return p
