"""Las tablas publicadas son coherentes entre si y dan las cifras que citan los documentos."""
import csv
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

A = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(A / 'scripts'))
import verificar_fuentes as vf      # noqa: E402

R = A / 'results/2026-12-29'
COMPONENTES = ('enfriadora', 'ventilador_crah', 'bomba_primaria', 'bomba_secundaria', 'bomba_condensacion', 'ventilador_torre')


def tabla(nombre):
    with (R / nombre).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


class Energia(unittest.TestCase):
    def setUp(self):
        self.p = {f['piloto']: {k: float(v) for k, v in f.items() if k != 'piloto'} for f in tabla('pilotos.csv')}

    def test_porcentajes_publicados(self):
        for a, b, seis, cinco in (('C1', 'T2', -0.962, -0.765), ('T1', 'T3', -0.949, -0.762)):
            x, y = self.p[a], self.p[b]
            self.assertAlmostEqual(100 * (y['seis_GJ'] / x['seis_GJ'] - 1), seis, delta=5e-4)
            sin = [q['seis_GJ'] - q['ventilador_torre_GJ'] for q in (x, y)]
            self.assertAlmostEqual(100 * (sin[1] / sin[0] - 1), cinco, delta=5e-4)

    def test_los_componentes_suman_y_las_dos_tablas_coinciden(self):
        for f in (*tabla('pilotos.csv'), *tabla('resolucion.csv')):
            self.assertAlmostEqual(sum(float(f[c + '_GJ']) for c in COMPONENTES), float(f['seis_GJ']), delta=4e-6)
        for f in tabla('transferencia.csv'):
            self.assertAlmostEqual(float(f['seis_GJ']), self.p[f['piloto']]['seis_GJ'], delta=1e-6)
            self.assertAlmostEqual(float(f['ventilador_torre_GJ']), self.p[f['piloto']]['ventilador_torre_GJ'], delta=1e-6)

    def test_el_programa_imprime_esas_cifras(self):
        r = subprocess.run([sys.executable, str(A / 'scripts/transferencia.py')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        for x in ('-0.962', '-0.765', '-0.949', '-0.762'):
            self.assertIn(x, r.stdout)

    def test_regimen_de_los_pilotos(self):
        for n, f in self.p.items():
            self.assertEqual((f['PLR_min'], f['PLR_max']), (0.25, 0.25), n)
        self.assertEqual({(self.p[n]['condensacion_min_kg_s'], self.p[n]['condensacion_max_kg_s']) for n in ('T2', 'T3')}, {(300, 300)})


class Resolucion(unittest.TestCase):
    def test_un_paso_por_hora_no_cumple_y_cuatro_si(self):
        e = {(f['trayectoria'], int(f['pasos_por_hora'])): float(f['seis_GJ']) for f in tabla('resolucion.csv')}
        c = {T: e['B', T] - e['A', T] for T in (1, 4, 12)}
        self.assertGreater(abs(c[4] - c[1]), max(0.1 * abs(c[1]), 0.002 * e['A', 1]))        # se descarto
        self.assertLess(abs(c[12] - c[4]), max(0.1 * abs(c[4]), 0.002 * e['A', 4]))


class Fuentes(unittest.TestCase):
    def test_estados(self):
        with tempfile.TemporaryDirectory(prefix='g7-fuentes-') as t:
            t = Path(t)
            (t / 'tabla.csv').write_text('archivo,sha256,uso\n' + ''.join(
                f'{n},{hashlib.sha256(n.encode()).hexdigest()},x\n' for n in 'abc'))
            (t / 'raw').mkdir()
            (t / 'raw/a').write_bytes(b'a')
            (t / 'raw/b').write_bytes(b'otra cosa')
            with mock.patch.object(vf, 'TABLA', t / 'tabla.csv'):
                self.assertEqual([x[:2] for x in vf.comprobar(t / 'raw')], [('PASS', 'a'), ('FAIL', 'b'), ('NOT_RUN', 'c')])


if __name__ == '__main__':
    unittest.main(verbosity=2)
