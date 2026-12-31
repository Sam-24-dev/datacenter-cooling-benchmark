"""La evidencia privada se puede mover de sitio sin perder ningun control. Todo con archivos inventados."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from comun import A
import evaluar_c as ev
import evaluar_d
import sintetico as s
sys.path.insert(0, str(A / 'scripts'))
import diagnostico              # noqa: E402

ORIGEN = '/equipo/de/origen/sim'        # donde estaba la evidencia al congelarla; no existe aqui
DIM = f'{ORIGEN}/evidence/DIM-1'
CAMPANA = f'{ORIGEN}/evidence/CAMPANA-1'


class Movida(unittest.TestCase):
    """Un T3 que ancla la traza, el dimensionamiento, dos pilotos y un intento previo de T3 en otra campana."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='g7 evidencia ')
        self.addCleanup(t.cleanup)
        self.lab = Path(t.name) / 'otra carpeta'
        historicos = {                                  # ruta historica -> lugar en <G7_LAB>
            f'{ORIGEN}/source/Earth_hourly.csv': 'Earth_hourly.csv',
            f'{DIM}/run/ref/salida/plant.epJSON': 'dimensionamiento/salida/plant.epJSON',
            f'{DIM}/protocol.json': 'referencias/DIM-1/protocol.json',
            f'{CAMPANA}/T3/S_run/receipt.json': 'referencias/CAMPANA-1/T3/S_run/receipt.json'}
        historicos |= {f'{CAMPANA}/{n}/{rel}': f'pilotos/{n}/{rel}' for n in ('C1', 'T1') for rel in ev.ANCLADOS}
        for ancla, rel in historicos.items():
            self.poner(rel, 'contenido de ' + ancla)
        self.anclas = {a: ev.sha(self.lab / rel) for a, rel in historicos.items()}
        self.p = self.lab / 'pilotos/T3'
        for rel in ('plant.epJSON', 'S_run/payload.py', 'S_run/plan.json', 'run/s/result.json'):
            self.poner('pilotos/T3/' + rel, rel)
        self.congelar()
        lugares = dict(LAB=self.lab, CSV=self.lab / 'Earth_hourly.csv', RUN_R1=self.lab / 'dimensionamiento',
                       PREVIA=self.lab / 'pilotos')
        parche = mock.patch.multiple(ev, **lugares)
        parche.start()
        self.addCleanup(parche.stop)

    def poner(self, rel, texto):
        f = self.lab / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texto)

    def congelar(self):
        s.guardar(self.p / 'freeze.json', dict(files={'plant.epJSON': ev.sha(self.p / 'plant.epJSON')}, anchors=self.anclas))
        s.sellar(self.p)

    def test_en_otra_carpeta_se_verifica_y_no_se_escribe_nada(self):
        foto = lambda: {f: (f.read_bytes(), f.stat().st_mtime_ns) for f in self.lab.rglob('*') if f.is_file()}
        antes = foto()
        self.assertTrue(ev.cadena(self.p))
        self.assertEqual(foto(), antes)
        self.assertEqual(len(ev.anclas(self.p)), len(self.anclas))
        self.assertTrue(all(x.is_relative_to(self.lab) for x in ev.anclas(self.p)))

    def test_alterado_no_vale_aunque_se_llame_igual(self):
        for rel in ('Earth_hourly.csv', 'dimensionamiento/salida/plant.epJSON', 'referencias/DIM-1/protocol.json',
                    'referencias/CAMPANA-1/T3/S_run/receipt.json', 'pilotos/C1/lectura.json', 'pilotos/T1/run/outputs.json'):
            bueno = (self.lab / rel).read_text()
            self.poner(rel, 'otro contenido')
            with self.assertRaisesRegex(ValueError, 'ancla alterada.*' + Path(rel).name):
                ev.cadena(self.p)
            self.poner(rel, bueno)
        self.assertTrue(ev.cadena(self.p))

    def test_ausente_se_distingue_de_alterado(self):
        """Lo que falta es falta de evidencia (SIN_RESOLVER), no una infraccion. Si ademas hay algo alterado, manda lo alterado."""
        (self.lab / 'referencias/DIM-1/protocol.json').unlink()
        with self.assertRaisesRegex(FileNotFoundError, rf'faltan 1 de {len(self.anclas)} anclas.*protocol.json'):
            ev.cadena(self.p)
        self.poner('Earth_hourly.csv', 'otra')
        with self.assertRaisesRegex(ValueError, 'ancla alterada'):
            ev.cadena(self.p)

    def test_el_intento_previo_no_se_confunde_con_el_piloto(self):
        """El recibo anclado de otro T3 no es el de este: sin su copia falta; no esta alterado."""
        (self.lab / 'referencias/CAMPANA-1/T3/S_run/receipt.json').unlink()
        with self.assertRaisesRegex(FileNotFoundError, 'CAMPANA-1'):
            ev.cadena(self.p)
        antes = os.getcwd()
        self.addCleanup(os.chdir, antes)
        os.chdir(self.p)                        # tampoco al lanzarlo desde dentro de la carpeta del piloto
        with self.assertRaisesRegex(FileNotFoundError, 'CAMPANA-1'):
            ev.cadena(Path('.'))
        os.chdir(antes)

    def test_referencia_ambigua(self):
        """Dos campanas con un C1 distinto acaban en el mismo lugar: no se elige por el nombre."""
        self.anclas[f'{ORIGEN}/evidence/CAMPANA-2/C1/lectura.json'] = '0' * 64
        self.congelar()
        with self.assertRaisesRegex(LookupError, 'ancla ambigua.*lectura.json'):
            ev.cadena(self.p)

    def test_solo_lo_alterado_es_una_infraccion(self):
        """Como lo lee evaluar_d: alterado, NO_VALIDO; ausente, ambiguo o sin anclas, SIN_RESOLVER."""
        def lectura():
            try:
                ev.cadena(self.p)
            except Exception as exc:
                return evaluar_d.comprobada(f'{type(exc).__name__}: {exc}')
        self.poner('pilotos/C1/lectura.json', 'otra')
        self.assertIs(lectura(), True)
        (self.lab / 'pilotos/C1/lectura.json').unlink()
        self.assertIs(lectura(), False)
        self.anclas[f'{ORIGEN}/evidence/CAMPANA-2/C1/lectura.json'] = '0' * 64
        self.congelar()
        self.assertIs(lectura(), False)
        s.guardar(self.p / 'freeze.json', dict(files={}))
        s.sellar(self.p)
        self.assertIs(lectura(), False)

    def test_ruta_sin_equivalente_falla_y_no_se_omite(self):
        self.anclas['/otro/sitio/desconocido.json'] = '0' * 64
        self.congelar()
        with self.assertRaisesRegex(FileNotFoundError, 'faltan 1 de .*desconocido.json'):
            ev.cadena(self.p)

    def con_origen_presente(self):
        """El original de una referencia sigue en su sitio, fuera de <G7_LAB>, y la copia no lo trae."""
        fuera = self.lab.parent / 'evidence/DIM-1/protocol.json'
        fuera.parent.mkdir(parents=True)
        fuera.write_text('original')
        self.anclas[str(fuera)] = ev.sha(fuera)
        del self.anclas[f'{DIM}/protocol.json']
        self.congelar()
        (self.lab / 'referencias/DIM-1/protocol.json').unlink()
        return fuera

    def test_el_original_en_su_sitio_vale_con_su_huella(self):
        """El equipo del laboratorio no necesita copiar nada. Alterado, tampoco vale."""
        fuera = self.con_origen_presente()
        self.assertTrue(ev.cadena(self.p))
        self.assertIn(fuera, ev.anclas(self.p))
        fuera.write_text('otro')
        with self.assertRaisesRegex(ValueError, 'ancla alterada'):
            ev.cadena(self.p)

    def test_lo_alterado_en_la_copia_no_se_tapa_con_el_original(self):
        self.con_origen_presente()
        self.poner('referencias/DIM-1/protocol.json', 'alterado')
        with self.assertRaisesRegex(ValueError, 'ancla alterada.*referencias'):
            ev.cadena(self.p)

    def test_acreditar_encuentra_las_anclas_de_los_anteriores(self):
        """anclas() usa los mismos lugares con los que evaluar_c y transferencia buscan a cada anterior."""
        a = ev.anclas(self.p)
        for n in ('C1', 'T1'):
            for rel in ev.ANCLADOS:
                self.assertEqual(a.get(self.lab / 'pilotos' / n / rel), ev.sha(self.lab / 'pilotos' / n / rel))

    def test_diagnostico_distingue_los_cuatro_casos(self):
        def estados():
            return {que: (e, nota) for e, que, nota in diagnostico.laboratorio()}
        for rel in ('medicion.json', 'lectura.json', 'validacion/receipt.json', 'S_run/inspect-after.json'):
            self.poner('pilotos/T3/' + rel, '{}')
        with mock.patch.multiple(diagnostico.rutas(), LAB=self.lab, CSV=self.lab / 'Earth_hourly.csv',
                                 RUN_R1=self.lab / 'dimensionamiento', PREVIA=self.lab / 'pilotos'):
            self.assertEqual(estados()['piloto T3'][0], 'PASS')
            self.assertEqual(estados()['piloto C2'][0], 'FALTA')
            (self.p / 'medicion.json').unlink()
            self.assertEqual(estados()['piloto T3'][0], 'FALTA')
            self.assertIn('medicion.json', estados()['piloto T3'][1])
            self.poner('pilotos/T3/medicion.json', '{}')
            self.con_origen_presente()          # verificado, pero la copia no es autonoma: se dice
            self.assertEqual(estados()['piloto T3'][0], 'FALTA')
            self.assertIn('siguen en su ruta de origen', estados()['piloto T3'][1])
            self.poner('dimensionamiento/salida/plant.epJSON', 'otra')
            self.assertEqual(estados()['piloto T3'][0], 'DISTINTO')


if __name__ == '__main__':
    unittest.main(verbosity=2)
