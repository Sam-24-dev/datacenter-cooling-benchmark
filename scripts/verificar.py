"""Comprueba el repositorio desde su raiz:  python scripts/verificar.py

No simula, no usa red ni Docker, no necesita datos externos y solo escribe en carpetas temporales.
Cada comprobacion acaba en PASS, FAIL, ERROR o NOT_RUN. Lo que no se ejecuta se dice y nunca cuenta como superado.
"""
import argparse
import concurrent.futures
import importlib.util
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PRUEBAS = RAIZ / 'tests'
UNITARIAS = ('test_rbc', 'test_supervisor', 'test_dominio', 'test_plan', 'test_muestras', 'test_registro', 'test_repositorio',
             'test_resultados', 'test_reconstruccion', 'test_evidencia', 'test_ejemplos')
ESTADOS = ('PASS', 'FAIL', 'ERROR', 'NOT_RUN')


def partes(suite):
    """Lo que va en cada proceso: los modulos rapidos, enteros; en los demas, una prueba, o su clase si comparte preparacion."""
    out = set()
    for x in suite:
        if isinstance(x, unittest.TestSuite):
            out |= partes(x)
        elif type(x).__module__ == 'unittest.loader':       # modulo que no se importa aqui
            out.add(x._testMethodName)
        elif type(x).__module__ in UNITARIAS:
            out.add(type(x).__module__)
        else:
            comparte = type(x).setUpClass.__func__ is not unittest.TestCase.setUpClass.__func__
            out.add(x.id().rpartition('.')[0] if comparte else x.id())
    return out


class Resultado(unittest.TextTestResult):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.filas = []

    def anota(self, test, estado, detalle=''):
        self.filas.append((test.id(), estado, detalle))

    def addSuccess(self, test):
        super().addSuccess(test)
        self.anota(test, 'PASS')

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.anota(test, 'FAIL', self.failures[-1][1])

    def addError(self, test, err):
        super().addError(test, err)
        self.anota(test, 'ERROR', self.errors[-1][1])

    def addSkip(self, test, razon):
        super().addSkip(test, razon)
        self.anota(test, 'NOT_RUN', razon)

    def addSubTest(self, test, sub, err):
        super().addSubTest(test, sub, err)
        if err:
            fallo = issubclass(err[0], test.failureException)
            self.anota(sub, 'FAIL' if fallo else 'ERROR', (self.failures if fallo else self.errors)[-1][1])


def correr_parte(nombre, carpeta, destino):
    """Proceso hijo: una parte de las pruebas; deja sus resultados en `destino`."""
    sys.path[:0] = [str(carpeta), str(PRUEBAS)]
    runner = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Resultado)
    try:
        filas = runner.run(unittest.defaultTestLoader.loadTestsFromName(nombre)).filas
    except unittest.SkipTest as exc:        # el modulo entero no aplica en este sistema
        filas = [(nombre, 'NOT_RUN', str(exc))]
    Path(destino).write_text(json.dumps(filas), encoding='utf-8')


def hijo(nombre, carpeta, tmp):
    destino = Path(tmp) / f'{nombre}.json'
    r = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--parte', nombre, str(carpeta), str(destino)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=RAIZ,
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    if not destino.exists():
        return [(nombre, 'ERROR', (r.stderr or r.stdout)[-3000:])]
    return [tuple(f) for f in json.loads(destino.read_text(encoding='utf-8'))] or [(nombre, 'ERROR', 'no contiene pruebas')]


def descubrir(carpeta):
    codigo = ('import sys,unittest; sys.path[:0]=sys.argv[1:4]; import verificar as v; '
              'print("\\n".join(sorted(v.partes(unittest.defaultTestLoader.discover(sys.argv[1], top_level_dir=sys.argv[1])))))')
    r = subprocess.run([sys.executable, '-B', '-c', codigo, str(carpeta), str(PRUEBAS), str(RAIZ / 'scripts')],
                       capture_output=True, text=True, cwd=RAIZ)
    if r.returncode:
        raise SystemExit('no se pudieron descubrir las pruebas:\n' + r.stderr)
    return r.stdout.split()


def pruebas(carpeta, procesos, tmp):
    nombres = descubrir(carpeta)
    with concurrent.futures.ThreadPoolExecutor(procesos) as pool:
        return [f for filas in pool.map(lambda n: hijo(n, carpeta, tmp), nombres) for f in filas]


def orden(nombre, *args):
    r = subprocess.run([sys.executable, '-B', *map(str, args)], capture_output=True, text=True, encoding='utf-8', errors='replace',
                       cwd=RAIZ, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    return [(nombre, 'PASS' if not r.returncode else 'FAIL', (r.stdout + r.stderr)[-3000:])]


def main():
    if sys.version_info < (3, 11):
        raise SystemExit('se necesita Python 3.11 o posterior')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--parte', nargs=3, help=argparse.SUPPRESS)
    p.add_argument('--procesos', type=int, default=min(8, os.cpu_count() or 1), help='pruebas en paralelo (por defecto, hasta 8)')
    p.add_argument('--json', type=Path, help='guarda ademas el detalle en este archivo nuevo, fuera del repositorio')
    a = p.parse_args()
    if a.parte:
        return correr_parte(*a.parte)
    if a.json and a.json.resolve().is_relative_to(RAIZ):
        p.error('guarda el informe fuera del repositorio, por ejemplo --json ../revision-01.json: dentro romperia la integridad')
    if a.json and (a.json.exists() or not a.json.resolve().parent.is_dir()):
        p.error(f'{a.json}: ya existe o su carpeta no existe')
    faltan = [m for m in ('numpy', 'matplotlib') if not importlib.util.find_spec(m)]
    grupos = {}
    with tempfile.TemporaryDirectory(prefix='g7-verificar-') as tmp:
        grupos['Integridad de los archivos'] = orden('SHA256SUMS.txt', 'scripts/verify_snapshot.py')
        print('Comprobando; tarda unos minutos...', flush=True)
        grupos['Tabla de energia'] = orden('contrastes de transferencia', 'scripts/transferencia.py')
        grupos['Figuras historicas'] = ([('tres figuras', 'NOT_RUN', 'falta instalar: ' + ', '.join(faltan))] if faltan else
                                        orden('tres figuras', 'scripts/redibujar_figuras.py', '--out', Path(tmp) / 'figuras'))
        portables = pruebas(PRUEBAS, a.procesos, tmp)
        es_unitaria = lambda fila: any(m in fila[0] for m in UNITARIAS)
        grupos['Unitarias portables'] = [f for f in portables if es_unitaria(f)]
        grupos['Integracion sintetica'] = [f for f in portables if not es_unitaria(f)]
        lab = os.environ.get('G7_LAB')
        grupos['Regresion con evidencia privada'] = (pruebas(PRUEBAS / 'privadas', a.procesos, tmp) if lab else
                                                     [('tests/privadas', 'NOT_RUN', 'necesita G7_LAB con evidencia del laboratorio')])
        grupos['Integracion fisica'] = [('simulacion con EnergyPlus', 'NOT_RUN', 'necesita el laboratorio; este comando nunca simula')]
    print(f'Python {platform.python_version()} en {platform.system()}')
    for grupo, filas in grupos.items():
        n = {e: sum(f[1] == e for f in filas) for e in ESTADOS}
        print(f'\n{grupo}: ' + ', '.join(f'{v} {e}' for e, v in n.items() if v))
        for nombre, estado, detalle in filas:
            if estado != 'PASS':
                print(f'  {estado} {nombre}: ' + (detalle.strip() if estado != 'NOT_RUN' else detalle.strip().split('\n')[-1]))
    todas = [f for filas in grupos.values() for f in filas]
    total = {e: sum(f[1] == e for f in todas) for e in ESTADOS}
    print('\nTOTAL: ' + ', '.join(f'{total[e]} {e}' for e in ESTADOS))
    if a.json:
        with a.json.open('x', encoding='utf-8') as f:
            json.dump(dict(python=platform.python_version(), sistema=platform.system(), total=total, grupos=grupos), f, indent=1,
                      ensure_ascii=False)
    return 1 if total['FAIL'] or total['ERROR'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
