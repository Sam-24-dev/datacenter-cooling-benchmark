"""Los ejemplos de examples/ corren, dan la salida publicada y dicen de donde salen sus datos."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

E = Path(__file__).resolve().parents[1] / 'examples'
EJEMPLOS = sorted(E.glob('[0-9]*.py'))


def correr(path):
    r = subprocess.run([sys.executable, '-B', str(path)], capture_output=True, text=True, encoding='utf-8',
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    return r.returncode, r.stdout, r.stderr


class Ejemplos(unittest.TestCase):
    def test_salida_publicada(self):
        self.assertEqual(len(EJEMPLOS), 8)
        for p in EJEMPLOS:
            with self.subTest(p.name):
                codigo, salida, error = correr(p)
                self.assertEqual((codigo, error), (0, ''))
                self.assertEqual(salida, (E / 'esperado' / (p.stem + '.txt')).read_text(encoding='utf-8'))
                self.assertTrue(salida.startswith('DATOS REALES AGREGADOS' if p.stem == '08_energia_pilotos' else 'DATOS SINTETICOS'))

    def test_el_indice_los_nombra_a_todos(self):
        indice = (E / 'README.md').read_text(encoding='utf-8')
        for p in EJEMPLOS:
            self.assertIn(p.name, indice)

    def test_hechos_que_no_dependen_de_la_salida_guardada(self):
        """Calculados aqui a mano a partir de la metodologia, no copiados del programa."""
        salidas = {p.stem[:2]: correr(p)[1] for p in EJEMPLOS}
        self.assertIn('hora 3:   1200    700  12.50   7.10', salidas['02'])         # 3 rampas de 100, 100, 0,5 y 0,5
        self.assertIn("'respuesta_excluida': 2", salidas['05'])                     # las horas 40 y 60
        self.assertIn("'ventana_perdida': 12", salidas['05'])                       # respuestas 61 a 72: la 60 esta en su ventana
        for x in ('PROTECCION', 'RECUPERACION', 'NORMAL'):
            self.assertIn(x, salidas['03'])
            self.assertIn(x, salidas['07'])
        for x in ('-0.962', '-0.765', '-0.949', '-0.762'):
            self.assertIn(x, salidas['08'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
