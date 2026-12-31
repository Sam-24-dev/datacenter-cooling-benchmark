"""El propio repositorio: procedencia del codigo portado, manifiesto, importacion sin efectos y ausencia de rutas de una maquina."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

A = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(A / 'scripts'))
import verify_snapshot as vs        # noqa: E402

MODULOS = sorted(p.stem for p in (A / 'src/g7').glob('*.py'))
# solo Linux (fcntl) y las que hablan con el motor dentro del contenedor
NO_EN_WINDOWS = {'registro'}


class Procedencia(unittest.TestCase):
    def test_cada_modulo_portado_conserva_la_huella_declarada(self):
        filas = json.loads((A / 'src/procedencia.json').read_text(encoding='utf-8'))
        filas = filas['archivos'] if isinstance(filas, dict) else filas
        self.assertGreater(len(filas), 30)
        for f in filas:
            sha = hashlib.sha256((A / f['publicado']).read_bytes()).hexdigest()
            self.assertEqual(sha, f['sha256_publicado'], f['publicado'])
            self.assertEqual(f['clase'] == 'identico', sha == f['sha256_original'], f['publicado'])


class Manifiesto(unittest.TestCase):
    def test_detecta_alterado_ausente_repetido_y_sin_registrar(self):
        with tempfile.TemporaryDirectory(prefix='g7-manifiesto-') as t:
            r = Path(t)
            (r / 'a').write_bytes(b'a')
            (r / '__pycache__').mkdir()
            (r / '__pycache__/x.pyc').write_bytes(b'x')
            linea = hashlib.sha256(b'a').hexdigest() + '  a\n'
            m = r / vs.MANIFEST
            m.write_text(linea)
            self.assertEqual(vs.comprobar(r), [])
            m.write_text(linea * 2)
            self.assertEqual(vs.comprobar(r), ['repetido en el manifiesto: a'])
            m.write_text(linea + linea.replace('  a', '  b'))
            self.assertEqual(vs.comprobar(r), ['falta: b'])
            m.write_text(linea)
            (r / 'c').write_bytes(b'c')
            self.assertEqual(vs.comprobar(r), ['sin registrar: c'])
            (r / 'c').unlink()
            (r / 'a').write_bytes(b'z')
            self.assertEqual(vs.comprobar(r), ['alterado: a'])
            (r / 'c').write_bytes(b'c')
            vs.actualizar(r)
            self.assertEqual(vs.comprobar(r), [])
            self.assertEqual([x[66:] for x in m.read_text().splitlines()], ['a', 'c'])      # sin __pycache__ ni el propio manifiesto


class Informe(unittest.TestCase):
    def test_el_informe_no_puede_quedar_dentro_del_arbol(self):
        """Un informe dentro del repositorio seria un archivo sin registrar y la siguiente verificacion fallaria."""
        for destino in (A / 'informe-prueba.json', A / 'docs/informe-prueba.json', Path('informe-prueba.json')):
            r = subprocess.run([sys.executable, '-B', str(A / 'scripts/verificar.py'), '--json', str(destino)], cwd=A,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn('fuera del repositorio', r.stderr)
            self.assertFalse((A / destino).exists())

    def test_un_informe_existente_no_se_pisa(self):
        with tempfile.TemporaryDirectory(prefix='g7-informe-') as t:
            previo = Path(t) / 'revision.json'
            previo.write_text('anterior')
            r = subprocess.run([sys.executable, '-B', str(A / 'scripts/verificar.py'), '--json', str(previo)], cwd=A,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual((r.returncode, previo.read_text()), (2, 'anterior'))


class Importar(unittest.TestCase):
    def test_importar_no_abre_red_procesos_ni_evidencia_externa(self):
        modulos = [m for m in MODULOS if os.name != 'nt' or m not in NO_EN_WINDOWS]
        codigo = '''import sys
def vigia(evento, args):
    if evento in ("socket.connect", "subprocess.Popen", "os.system", "os.exec") or (
            evento == "open" and "no-existe-g7" in str(args[0])) or (
            evento == "open" and isinstance(args[1], str) and set(args[1]) & set("wax+")):
        raise RuntimeError(f"efecto al importar: {evento} {args}")
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
sys.addaudithook(vigia)
for m in sys.argv[2:]:
    __import__(m)
print("bien")'''
        r = subprocess.run([sys.executable, '-c', codigo, str(A / 'src/g7'), *modulos], capture_output=True, text=True,
                           env=dict(os.environ, G7_LAB=str(A / 'no-existe-g7')))
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'bien'), r.stderr)


class SinRutasPropias(unittest.TestCase):
    def test_ningun_archivo_depende_de_una_maquina_ni_guarda_claves(self):
        malo = re.compile(r'[A-Za-z]:[\\/]+Users[\\/]|/home/\w|/mnt/[a-z]/|scratchpad|BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_\w{20}|'
                          r'sk-[A-Za-z0-9_-]{20}|[\w.+-]+@(?!users\.noreply)[\w-]+\.(?:com|edu|org|ec)\b', re.I)
        for rel in vs.presentes(A):
            if Path(rel).suffix in ('.png',) or rel == 'tests/test_repositorio.py':
                continue
            texto = (A / rel).read_text(encoding='utf-8')
            self.assertIsNone(malo.search(texto), (rel, malo.search(texto)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
