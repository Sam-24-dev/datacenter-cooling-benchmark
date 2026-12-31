"""Dice que se puede hacer en este equipo y que falta. No simula, no instala, no usa red y no ejecuta Docker ni EnergyPlus.

    python scripts/diagnostico.py
    python scripts/diagnostico.py --fuentes data/raw --energyplus /ruta/EnergyPlus-23.1.0-87ed9199d4-Linux-Ubuntu22.04-x86_64
    python scripts/diagnostico.py --laboratorio /ruta/a/la/evidencia        solo con evidencia privada

Los niveles son los de docs/REPRODUCIBILIDAD.md. PASS: comprobado aqui. FALTA: no esta. DISTINTO: esta, pero no es la version probada.
"""
import argparse
import hashlib
import importlib.metadata
import os
import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'scripts'))

import derivar_planta       # noqa: E402
import verificar_fuentes    # noqa: E402
import verify_snapshot      # noqa: E402

# Archivos del paquete oficial de EnergyPlus 23.1.0 que uso el laboratorio
MOTOR = {'energyplus-23.1.0': 'f9e02e4835a039820205290708fa781a7e84d5b7d808bd8b972192ecdeb66949',
         'libenergyplusapi.so.23.1.0': 'a8d673fc2a20f1aee9151556255639f9b68c1dc489d954e6d74bfff045c1bc40',
         'Energy+.idd': 'd171e0583cd43c8c0abe39a5ffcf95d7100f4ec6809c887963e25c9cbcfe1df3',
         'Energy+.schema.epJSON': '5983ae72b938474c23ef67d58333c70315f6f4c86787a5be1fd5c72efa6a3d57'}


def python_y_paquetes():
    v = platform.python_version()
    yield 'PASS' if sys.version_info >= (3, 11) else 'FALTA', f'Python {v}', 'se necesita 3.11 o posterior'
    for linea in (RAIZ / 'requirements.txt').read_text(encoding='utf-8').splitlines():
        if m := re.fullmatch(r'([\w-]+)==([\w.]+)', linea.strip()):
            try:
                hay = importlib.metadata.version(m[1])
            except importlib.metadata.PackageNotFoundError:
                yield 'FALTA', m[1], 'pip install -r requirements.txt'
            else:
                yield 'PASS' if hay == m[2] else 'DISTINTO', f'{m[1]} {hay}', f'version probada: {m[2]}'


def copia():
    problemas = verify_snapshot.comprobar(RAIZ)
    yield 'DISTINTO' if problemas else 'PASS', 'integridad de la copia', '; '.join(problemas[:3]) or 'coincide con SHA256SUMS.txt'
    try:
        with tempfile.TemporaryDirectory(prefix='g7-diagnostico-'):
            yield 'PASS', 'carpeta temporal', 'se puede escribir'
    except OSError as exc:
        yield 'FALTA', 'carpeta temporal', str(exc)


def fuentes(carpeta):
    if not carpeta or not carpeta.is_dir():
        yield 'FALTA', 'originales externos', 'vease data/README.md; se indica la carpeta con --fuentes'
        return
    for estado, archivo, uso in verificar_fuentes.comprobar(carpeta):
        yield {'PASS': 'PASS', 'FAIL': 'DISTINTO', 'NOT_RUN': 'FALTA'}[estado], archivo, uso
    for nombre, dia in (('dimensionamiento', None), ('dias 66-68', 66), ('dias 129-131', 129)):
        try:
            derivar_planta.construir(carpeta, dia)
            yield 'PASS', f'planta derivada, {nombre}', 'identica a la del laboratorio'
        except derivar_planta.Incompatible as exc:
            yield 'FALTA', f'planta derivada, {nombre}', str(exc)


def rutas():
    """El modulo con los lugares de la evidencia. Lee G7_LAB al importarse, por eso no se importa arriba."""
    sys.path.insert(0, str(RAIZ / 'src/g7'))
    import rutas as modulo
    return modulo


def laboratorio():
    """Cada piloto y lo que ancla. PASS: verificado. FALTA: ausente o incompleto. DISTINTO: alterado o ambiguo. Solo lee."""
    lugares = rutas()
    import evaluar_c as ev
    yield 'PASS' if lugares.CSV.is_file() else 'FALTA', 'Earth_hourly.csv', 'carga horaria'
    yield 'PASS' if (lugares.RUN_R1 / 'effective.json').is_file() else 'FALTA', 'dimensionamiento/', 'corrida que fijo los tamanos'
    # medicion, lectura y validacion no entran en la cadena de su propio piloto: solo se mira que esten
    sueltos = ('medicion.json', 'lectura.json', 'validacion/receipt.json', 'S_run/inspect-after.json')
    for n in (*ev.ENSAYOS, *ev.UMBRALES['transferencia']):
        p = lugares.PREVIA / n
        if not p.is_dir():
            yield 'FALTA', f'piloto {n}', 'no esta su carpeta'
            continue
        try:
            ev.cadena(p)
            faltan = [x for x in sueltos if not (p / x).is_file()]
            fuera = [str(x) for x in ev.anclas(p) if not x.is_relative_to(lugares.LAB)]
            if faltan:
                yield 'FALTA', f'piloto {n}', 'falta ' + ', '.join(faltan)
            elif fuera:
                yield 'FALTA', f'piloto {n}', f'verificado, pero {len(fuera)} anclas siguen en su ruta de origen y no en esta copia: ' + ', '.join(fuera)
            else:
                yield 'PASS', f'piloto {n}', 'cadena y anclas verificadas dentro de esta copia'
        except OSError as exc:
            yield 'FALTA', f'piloto {n}', str(exc)
        except (ValueError, LookupError) as exc:
            yield 'DISTINTO', f'piloto {n}', str(exc)


def motor(carpeta):
    """Solo compara archivos: no los carga ni los ejecuta."""
    for nombre, esperada in MOTOR.items():
        p = carpeta / nombre if carpeta else None
        if not p or not p.is_file():
            yield 'FALTA', nombre, 'EnergyPlus 23.1.0-87ed9199d4 para Ubuntu 22.04; se indica con --energyplus'
        else:
            with p.open('rb') as f:
                yield 'PASS' if hashlib.file_digest(f, 'sha256').hexdigest() == esperada else 'DISTINTO', nombre, 'EnergyPlus 23.1.0'
    linux = platform.system() == 'Linux' and platform.machine() == 'x86_64'
    yield 'PASS' if linux else 'FALTA', f'{platform.system()} {platform.machine()}', 'el motor probado es para Linux x86_64'
    docker = shutil.which('docker')
    yield 'PASS' if docker else 'FALTA', 'programa docker', 'esta en el PATH; no se ha ejecutado' if docker else 'solo para el nivel 3'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fuentes', type=Path, default=RAIZ / 'data/raw')
    ap.add_argument('--energyplus', type=Path, help='carpeta del paquete oficial ya extraido')
    ap.add_argument('--laboratorio', type=Path, help='carpeta con la evidencia privada (G7_LAB); solo se lee')
    a = ap.parse_args()
    if a.laboratorio:
        os.environ['G7_LAB'] = str(a.laboratorio.resolve())
    niveles = (('Nivel 1. Reproduccion inmediata', [*python_y_paquetes(), *copia()]),
               ('Nivel 2. Con originales externos', list(fuentes(a.fuentes))),
               ('Nivel 3. Simulacion fisica', list(motor(a.energyplus))),
               *([('Evidencia privada', list(laboratorio()))] if a.laboratorio else []))
    for titulo, filas in niveles:
        faltan = sum(estado != 'PASS' for estado, *_ in filas)
        print(f'\n{titulo}: ' + ('listo' if not faltan else f'{faltan} por resolver'))
        for estado, que, nota in filas:
            print(f'  {estado:8} {que}: {nota}')
    print('\nTener todo listo para el nivel 3 no autoriza a simular: vease infra/README.md.')
    return any(estado == 'FALTA' for estado, *_ in niveles[0][1])


if __name__ == '__main__':
    sys.exit(main())
