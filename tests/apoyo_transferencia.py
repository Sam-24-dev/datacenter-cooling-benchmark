"""Utilidades de las pruebas F8: C1 sintetico o real como control y falsos Guayaquil a partir de C1."""
import contextlib
import io
import json
import shutil
import unittest
from unittest import mock

from comun import obj
import evaluar_c as ev
import expediente
import sintetico as s
import transferencia as tr

GYE = s.ARCHIVOS['GYE']
SGP = s.ARCHIVOS['SGP']


def tres_ensayos():
    """setUpModule de las pruebas anteriores al candidato 5: T1, T2 y T3 en un mismo expediente."""
    unittest.enterModuleContext(mock.patch.multiple(tr, HEREDADOS=(), LANZABLES=tr.ENSAYOS))


def c1_sintetico(base, avisos=(), antes=()):
    """Un C1 sintetico evaluado, que las pruebas usan como control de Singapur."""
    p = s.armar(base / 'C1', 'C1', base=base)
    for bloque in avisos:
        avisar(p, bloque)
    for bloque in antes:
        avisar(p, bloque, antes=True)
    m = ev.medir(p, ev.perfil(obj(p / 'ensayo.json')))
    s.guardar(p / 'medicion.json', m)
    s.guardar(p / 'lectura.json', ev.lectura_de({'C1': json.loads(json.dumps(m))}, 'C1'))
    tr.C1 = p
    return p


def evaluar(base, nombre):
    """El camino de transferencia.main sin la puerta de la revision firmada."""
    with contextlib.redirect_stdout(io.StringIO()):
        return tr.evaluar(base, nombre)


def falso_guayaquil(base, nombre='T1'):
    """T1 preparado por el lanzador real y relleno con la evidencia de motor de C1 relabelada como Guayaquil."""
    p = expediente.preparar(nombre, base)
    shutil.copytree(tr.C1 / 'run', p / 'run', dirs_exist_ok=True)
    s.guardar(p / 'S_run/inspect-after.json', obj(tr.C1 / 'S_run/inspect-after.json'))
    run = p / 'run/s'
    for ext in ('.epw', '.stat'):
        (run / (SGP + ext)).unlink(missing_ok=True)
        shutil.copyfile(p / (GYE + ext), run / (GYE + ext))
    out = run / 'output'
    for n in ('eplusout.eso', 'eplusout.mtr'):
        lineas = (out / n).read_text().split('\n')
        i, = [i for i, x in enumerate(lineas) if x.startswith('1,RUN PERIOD 1,')]
        lineas[i] = s.linea_eso('GYE')
        (out / n).write_text('\n'.join(lineas))
    lineas = (out / 'eplusout.eio').read_text().split('\n')
    i, = [i for i, x in enumerate(lineas) if x.startswith('Site:Location,')]
    lineas[i] = s.linea_eio('GYE').split('\n')[1]
    (out / 'eplusout.eio').write_text('\n'.join(lineas))
    s.sellar(p)
    return p


def avisar(p, linea, antes=False):
    """Anade un aviso del motor al .err, antes del resumen final (o de la marca de simulacion), y vuelve a sellar."""
    err = next(p.glob('run/s/output/eplusout.err'))
    lineas = err.read_text().rstrip('\n').split('\n')
    donde = [x.strip('* ') for x in lineas].index('Beginning Simulation') if antes else len(lineas) - 1
    lineas.insert(donde, linea)
    err.write_text('\n'.join(lineas) + '\n')
    s.sellar(p)
