"""Caudal real, etapas tras proteccion, torre por periodo, avisos por bloque, controles y tamanos."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from comun import obj
import apoyo_transferencia as f8
import motor as sim
import sintetico as s
import transferencia as tr

TOPE = 3253.557         # kg/s, caudal real de la bomba en proteccion
TORRE = 'CoolingTower:VariableSpeed "CENTRIFUGAL FAN CYCLING OPEN COOLING TOWER 40.2 GPM/HP" - '
CHILLER = '"90.1-2019 WATERCOOLED  CENTRIFUGAL CHILLER 0 1230TONS 0.6KW/TON"'
# Lista escrita aparte del codigo que se prueba
OBLIGATORIOS = {'salidas', 'cadena', 'contrato', 'severe', 'simhvac', 'zona', 'utilizacion', 'consignas', 'cobertura',
                'caudal', 'tamanos_completos', 'clima', 'tamanos_valores', 'etapas', 'prefijo'}


def aproximacion(fecha, valor='0.82'):
    """Bloque fechado del motor, copiado de C2 con otra fecha."""
    return (f'   ** Warning ** {TORRE}Tower approach temperature is outside model boundaries at {valor}.\n'
            f'   **   ~~~   **  ...Valid range = 1.11 to 40.00. Occurrence info = RUN PERIOD 1, {fecha} 13:30 - 13:45\n'
            f'   **   ~~~   **  ...Tower approach temperature passed to the model = {valor}\n'
            '   **   ~~~   **  ...Approach temperatures outside model boundaries may not adversely affect tower '
            'performance.')


def recurrencia(total):
    """Bloque del resumen de recurrencias, sin fecha, copiado de C1."""
    return (f'   *************  ** Warning ** {TORRE}Tower approach temperature is out of range error continues...\n'
            f'   *************  **   ~~~   **   This error occurred {total} total times;\n'
            '   *************  **   ~~~   **   during Warmup 0 times;\n'
            '   *************  **   ~~~   **   during Sizing 0 times.\n'
            '   *************  **   ~~~   **   Max=-0.049655  Min=-0.167259')


def aire(valor, fecha):
    return (f'   ** Warning ** Fan:VariableVolume "CRAH FAN" air mass flow rate is below the minimum at {valor}.\n'
            f'   **   ~~~   **  Occurrence info = RUN PERIOD 1, {fecha} 05:00 - 05:15')


CONDENSADOR = (f'   ** Warning ** Chiller:Electric:EIR {CHILLER} - Operating point is outside the recommended limits.\n'
               '   **   ~~~   **  ...Occurrence info = RUN PERIOD 1, 03/08 05:00 - 05:15\n'
               '   **   ~~~   **  ...Condenser mass flow rate = 12.50 [kg/s] is below the minimum.')
TORRE_CAUDAL = (f'   ** Warning ** {TORRE}Water flow rate ratio is outside model boundaries at 9.00E-002.\n'
                '   **   ~~~   **  ...Valid range = 0.75 to 1.25. Occurrence info = RUN PERIOD 1, 03/08 05:00 - 05:15')
OTRO = ('   ** Warning ** Coil:Cooling:Water "CRAH WATER CLG COIL" - Outlet condition did not converge at 3.20.\n'
        '   **   ~~~   **  Occurrence info = RUN PERIOD 1, 03/08 05:00 - 05:15')


def paso(m):
    return 0 if m.warm or m.kind != 3 else 96 * m.d + 4 * m.h + m.k


def fisica(cuando, **cambios):
    """La fisica fija con `cambios` en los pasos (1-288) que cumplan `cuando`."""
    def f(m):
        v = sim.fisica_fija(m)
        if paso(m) and cuando(paso(m)):
            v.update(cambios)
        return v
    return f


def proteccion_en(n):
    """Zona sobre 30 al cerrar n-1: el EMS protege en n. La bomba se queda en su tope real."""
    def f(m):
        v = dict(sim.fisica_fija(m), pump_cap=TOPE)
        return dict(v, zone=31.0) if paso(m) == n - 1 else v
    return f


class Base(unittest.TestCase):
    AVISOS_C1 = ()

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='g7-f8-'))
        previo = tr.C1
        cls.addClassCleanup(lambda: (setattr(tr, 'C1', previo), shutil.rmtree(cls.tmp)))
        f8.c1_sintetico(cls.tmp, cls.AVISOS_C1)

    def correr(self, nombre='T2', fisica=sim.fisica_fija, avisos=(), base=None):
        base = base or Path(tempfile.mkdtemp(dir=self.tmp))
        p = s.armar(base / nombre, nombre, base=base, fisica=fisica)
        for bloque in avisos:
            f8.avisar(p, bloque)
        l = f8.evaluar(base, nombre)
        return l, obj(p / 'medicion.json'), obj(p / 'run/s/records.json')['pasos']


class CaudalReal(Base):
    def test_1_bomba_en_400_con_300_pedidos(self):
        l, m, pasos = self.correr(fisica=fisica(lambda n: n > 96, pump_flow=400.0))
        self.assertEqual({(p['aplicadas'][1], round(p['readbacks']['pump_flow'], 6)) for p in pasos[96:]}, {(300, 400)})
        self.assertEqual(l['lectura'], 'SIN_RESOLVER', l['motivos'])
        self.assertEqual(m['transferencia']['caudal']['25-72']['exceso'], list(range(97, 289)))

    def test_2_bomba_en_300_y_enfriadora_en_299(self):
        l, m, _ = self.correr(fisica=fisica(lambda n: n > 96, chiller_flow=299.0))
        self.assertEqual(l['lectura'], 'SIN_RESOLVER', l['motivos'])
        self.assertEqual(len(m['transferencia']['caudal']['25-72']['enfriadora_distinta']), 192)

    def test_3_bomba_y_enfriadora_en_299_en_un_solo_paso(self):
        l, m, _ = self.correr(fisica=fisica(lambda n: n == 200, pump_cap=299.0))
        self.assertEqual((l['lectura'], list(l['motivos'])), ('DESCARTADO', ['falta_caudal']))

    def test_las_horas_1_24_se_informan_y_no_deciden(self):
        l, m, _ = self.correr('T1', fisica=fisica(lambda n: n == 50, chiller_flow=399.0))
        self.assertEqual(l['lectura'], 'CONTROL_OK', l['motivos'])
        self.assertEqual(m['transferencia']['caudal']['1-24']['enfriadora_distinta'], [50])


class EtapasTrasProteccion(Base):
    def en(self, n, esperado):
        l, m, pasos = self.correr('T1', fisica=proteccion_en(n))
        self.assertEqual([i for i, p in enumerate(pasos, 1) if p['sup'] == 'PROTECCION'], [n])
        self.assertAlmostEqual(pasos[n - 1]['readbacks']['pump_flow'], TOPE, delta=1e-4)
        p97 = (pasos[96]['sup'], [round(x, 6) for x in pasos[96]['aplicadas']])
        self.assertEqual(l['lectura'], esperado, (p97, l['motivos']))
        return l, m, p97

    def test_4_proteccion_en_57_llega_a_tiempo(self):
        _, m, p97 = self.en(57, 'CONTROL_OK')
        self.assertEqual(p97, ('NORMAL', [900, 400, 15.5, 8]))
        self.assertEqual(m['transferencia']['etapas']['intervencion_previa'], 57)

    def test_4_proteccion_en_61(self):
        self.assertNotEqual(self.en(61, 'SIN_RESOLVER')[2], ('NORMAL', [900, 400, 15.5, 8]))

    def test_4_proteccion_en_65(self):
        self.assertNotEqual(self.en(65, 'SIN_RESOLVER')[2], ('NORMAL', [900, 400, 15.5, 8]))

    def test_4_proteccion_en_69(self):
        self.assertNotEqual(self.en(69, 'SIN_RESOLVER')[2], ('NORMAL', [900, 400, 15.5, 8]))

    def test_5_proteccion_evaluable_a_300(self):
        l, m, pasos = self.correr('T2', fisica=proteccion_en(150))
        self.assertEqual(pasos[149]['sup'], 'PROTECCION')
        self.assertEqual(l['lectura'], 'DESCARTADO', l['motivos'])
        self.assertIn('proteccion', l['motivos'])
        e = m['transferencia']['etapas']
        self.assertEqual(e['intervencion_evaluable'], 150)
        self.assertTrue(e['desvios_tras_intervencion'] and min(e['desvios_tras_intervencion']) >= 150)

    def test_proteccion_evaluable_a_400_es_sin_resolver(self):
        l, _, _ = self.correr('T1', fisica=proteccion_en(150))
        self.assertEqual(l['lectura'], 'SIN_RESOLVER')

    def test_paso_97_protegido(self):
        l, _, _ = self.correr('T2', fisica=proteccion_en(97))
        self.assertEqual(l['lectura'], 'SIN_RESOLVER', l['motivos'])
        self.assertIn('etapas', l['motivos'])


class TorrePorPeriodo(Base):
    """El control ya tiene la aproximacion fuera de rango, pero solo en las horas 1-24 (como el C1 real)."""
    AVISOS_C1 = (aproximacion('03/07'),)

    def test_6_solo_en_las_horas_1_24_de_los_dos(self):
        l, m, _ = self.correr(avisos=[aproximacion('03/07', '-1.03E-002')])
        self.assertEqual((l['lectura'], l['motivos']), ('ACEPTADO', {}))
        self.assertIn('approach', m['transferencia']['torre']['1-24'])

    def test_6_en_las_25_72_del_ensayo(self):
        for fecha in ('03/08', '03/09'):
            l, _, _ = self.correr(avisos=[aproximacion('03/07'), aproximacion(fecha)])
            self.assertEqual((l['lectura'], l['motivos']), ('SIN_RESOLVER', {'torre_nueva': ['approach']}))

    def test_solo_el_calculo_la_situa_en_25_72(self):
        l, _, _ = self.correr(fisica=fisica(lambda n: n == 200, wetbulb=29.5))
        self.assertEqual(l['lectura'], 'SIN_RESOLVER')
        self.assertIn('wb', l['motivos']['torre_nueva'])

    def test_7_recurrencia_que_no_se_puede_situar(self):
        l, _, _ = self.correr(avisos=[recurrencia(4)])
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['torre_sin_situar']))
        self.assertEqual(list(l['motivos']['torre_sin_situar']), ['approach'])

    def test_recurrencias_de_mas_sobre_una_categoria_situada_solo_en_1_24(self):
        """Sin explicar podrian estar en las 25-72: desde el candidato 3 para tambien una sola."""
        for n in (1, 4):
            l, _, _ = self.correr(avisos=[aproximacion('03/07'), recurrencia(n)])
            self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['torre_sin_situar']))


class AvisosDeCaudal(Base):
    AVISOS_C1 = (aire('801.5', '03/07'),)

    def test_8_caudal_del_condensador_en_la_continuacion(self):
        l, _, _ = self.correr(avisos=[CONDENSADOR])
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))
        self.assertIn('Condenser mass flow rate', json.dumps(l['motivos']))

    def test_caudal_de_la_torre(self):
        l, _, _ = self.correr(avisos=[TORRE_CAUDAL])
        self.assertEqual((l['lectura'], list(l['motivos'])), ('DESCARTADO', ['aviso_caudal']))

    def test_9_caudal_de_aire_nuevo(self):
        nuevo = aire('800.1', '03/08').replace('below the minimum', 'above the maximum')
        l, _, _ = self.correr(avisos=[nuevo])
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))
        self.assertIn('above the maximum at 800.1', json.dumps(l['motivos']))     # texto original

    def test_9_el_mismo_ya_en_el_control(self):
        l, _, _ = self.correr(avisos=[aire('812.0', '03/08')])      # con fecha: de mas aunque C1 lo tenga
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))
        self.assertIn('CRAH FAN', json.dumps(l['motivos']))

    def test_caudal_del_evaporador_no_es_del_condensador(self):
        l, _, _ = self.correr(avisos=[CONDENSADOR.replace('Condenser mass', 'Evaporator mass')])
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))

    def test_otro_bloque_nuevo(self):
        l, _, _ = self.correr(avisos=[OTRO])
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))

    def test_t1_para_por_un_aviso_operativo_nuevo(self):
        for aviso, texto in ((OTRO, 'did not converge'), (CONDENSADOR, 'Condenser mass flow rate')):
            l, _, _ = self.correr('T1', avisos=[aviso])
            self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))
            self.assertIn(texto, json.dumps(l['motivos']))


class ControlesObligatorios(Base):
    def test_10_quitar_uno_a_uno(self):
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        for nombre, buena, obligatorios in (('T1', 'CONTROL_OK', OBLIGATORIOS - {'prefijo'}),
                                            ('T2', 'ACEPTADO', OBLIGATORIOS)):
            l, m, _ = self.correr(nombre, base=base)
            self.assertEqual(l['lectura'], buena, l['motivos'])
            self.assertEqual(set(m['controles']), obligatorios)
            control = tr.control_de(base, nombre)
            for c in sorted(obligatorios):
                with self.subTest(ensayo=nombre, control=c):
                    sin = copy.deepcopy(m)
                    del sin['controles'][c]
                    r = tr.lectura_de(nombre, sin, control)
                    self.assertEqual(r['lectura'], 'SIN_RESOLVER')
                    self.assertIn(c, r['motivos'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
