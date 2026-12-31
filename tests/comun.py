"""Lo comun de las pruebas publicas. Prepara la evidencia sintetica antes de importar el evaluador: nada depende de otra maquina."""
import atexit
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

A = Path(__file__).resolve().parents[1]
G7 = A / 'src/g7'
sys.path.insert(0, str(G7))


def obj(path):
    return json.loads(Path(path).read_bytes())


import base_sintetica       # noqa: E402
import control_c            # noqa: E402
import rutas                # noqa: E402

U = obj(G7 / 'umbrales.json')
LAB = Path(tempfile.mkdtemp(prefix='g7-sintetico-'))
atexit.register(shutil.rmtree, LAB, ignore_errors=True)
base_sintetica.crear(LAB, control_c.senales(obj(G7 / 'signals.json')), U['rbc']['secundaria_diseno_W'])

# Aunque G7_LAB apunte a evidencia real, estas pruebas solo ven la sintetica
rutas.LAB, rutas.CSV, rutas.RUN_R1 = LAB, LAB / 'Earth_hourly.csv', LAB / 'dimensionamiento'
rutas.PREVIA, rutas.C1 = LAB / 'pilotos', LAB / 'pilotos/C1'
RUN, OUT = rutas.RUN_R1, rutas.RUN_R1 / 'output'

import evaluar_c            # noqa: E402

for _clima, _nombre in base_sintetica.CLIMAS.items():      # los climas de relleno tienen su propia huella
    for _ext in ('epw', 'stat'):
        U['climas'][_clima][_ext] = evaluar_c.UMBRALES['climas'][_clima][_ext] = hashlib.sha256(
            (LAB / 'climas' / f'{_nombre}.{_ext}').read_bytes()).hexdigest()

EARTH = [float(x) for x in rutas.CSV.read_text().split()]


def earth(dia, dias=3):
    return EARTH[(dia - 1) * 24:(dia - 1 + dias) * 24]
