"""Solo los avisos de dominio de la torre y de SimHVAC que el motor escribe de verdad quedan exceptuados, y enteros.

Evaluador completo sobre un episodio sintetico del plan. Los textos legitimos estan escritos aqui a mano, desde los literales de
EnergyPlus 23.1.0-87ed9199d4; no se toman del evaluador.
"""
import unittest

from comun import obj
from apoyo_transferencia import avisar
import sintetico as s
import test_evaluador_dataset as base
import transferencia as tr

NOMBRE = 'CoolingTower:VariableSpeed "CENTRIFUGAL FAN CYCLING OPEN COOLING TOWER 40.2 GPM/HP" - '
W, C, R = '   ** Warning ** ', '   **   ~~~   **  ...', '   *************  **   ~~~   **   '
ESPERABLE = 'This is not an unexpected occurrence when simulating actual conditions.'
# categoria: (dato, valor, limites, lo que se paso al modelo, plural, si lleva la frase final)
FAMILIAS = {'wb': ('Inlet air wet-bulb temperature', '29.45', '-34.40 to 29.44', '29.444400', 'Wet-bulb', False),
            'approach': ('Tower approach temperature', '-1.03E-002', '1.11 to 40.00', '-1.03368E-002', 'Approach', True),
            'rango': ('Tower range temperature', '0.94', '1.11 to 22.22', '0.943210', 'Range', True)}


def fechado(k, dia='01/02', hora='10:00 - 10:15'):
    dato, valor, limites, paso, plural, fin = FAMILIAS[k]
    return '\n'.join([f'{W}{NOMBRE}{dato} is outside model boundaries at {valor}.',
                      f'{C}Valid range = {limites}. Occurrence info = RUN PERIOD 1, {dia} {hora}', f'{C}{dato} passed to the model = {paso}',
                      f'{C}{plural} temperatures outside model boundaries may not adversely affect tower performance.', *([C + ESPERABLE] if fin else [])])


def recurrente(k, veces=4, extremos=True):
    return '\n'.join([f'   *************  ** Warning ** {NOMBRE}{FAMILIAS[k][0]} is out of range error continues...',
                      f'{R}This error occurred {veces} total times;', f'{R}during Warmup 0 times;', f'{R}during Sizing 0 times.',
                      *([R + 'Max=-0.049655  Min=-0.167259'] if extremos else [])])


class Preparado(unittest.TestCase):
    """Lo que prepara un episodio en test_evaluador_dataset, sin heredar sus pruebas."""
    setUp, armar, espera = base.Episodio.setUp, base.Episodio.armar, base.Episodio.espera


class Torre(Preparado):
    """El mismo episodio con un unico bloque de aviso nuevo cada vez."""

    def setUp(self):
        super().setUp()
        self.p = self.armar('D001_SGP')
        self.run, self.err = self.p / 'run/s', self.p / 'run/s/output/eplusout.err'
        self.limpio = self.err.read_bytes()
        _, l = self.espera(self.p, 'VALIDO')
        self.assertEqual((l['infracciones'], l['dudas']), ({}, {}))

    def insertar(self, bloque):
        self.err.write_bytes(self.limpio)
        avisar(self.p, bloque)
        return [linea.strip() for linea in bloque.splitlines()]

    def lee(self, bloque, lectura):
        texto = self.insertar(bloque)
        self.assertIn(texto, tr.bloques(self.run))
        m, l = base.evaluar(self.p)
        self.assertEqual(l['lectura'], lectura, (bloque, l['dudas'], l['infracciones']))
        self.assertEqual(l['infracciones'], {})
        self.assertEqual([b['texto'] for b in m['avisos_nuevos']], [] if lectura == 'VALIDO' else [texto])      # el texto original, entero
        self.assertEqual(l['dudas'], {} if lectura == 'VALIDO' else {'aviso_nuevo': [texto]})
        self.assertIs(l['detiene_la_tanda'], lectura != 'VALIDO')

    def test_los_seis_casos_de_la_ficha(self):
        # 1, el episodio normal, lo comprueba setUp
        for n, bloque, lectura in (
                (2, fechado('rango'), 'VALIDO'),
                (3, f'{W}{NOMBRE}Tower range temperature sensor calibration is out of range.', 'SIN_RESOLVER'),
                (4, fechado('rango') + f'\n{C}Sensor failure, heat balance calculation failed.', 'SIN_RESOLVER'),
                (5, fechado('rango') + f'\n{C}Water flow rate = 300.00', 'SIN_RESOLVER'),
                (6, f'{W}{NOMBRE}Unknown tower diagnostic.', 'SIN_RESOLVER')):
            with self.subTest(n):
                self.lee(bloque, lectura)

    def test_todas_las_familias_y_sus_recurrencias(self):
        for k in FAMILIAS:
            for i, bloque in enumerate((fechado(k), fechado(k, '01/01', '23:45 - 24:00'), fechado(k, '01/04', '05:03 - 05:07'), recurrente(k),
                                        recurrente(k, 1200, False), fechado(k) + '\n' + fechado(k, '01/03') + '\n' + recurrente(k))):
                with self.subTest(k=k, i=i):
                    self.err.write_bytes(self.limpio)
                    avisar(self.p, bloque)
                    m, l = base.evaluar(self.p)
                    self.assertEqual((l['lectura'], m['avisos_nuevos'], l['dudas']), ('VALIDO', [], {}))

    def test_una_linea_desconocida_en_cualquier_sitio(self):
        extra = f'{C}Sensor failure, heat balance calculation failed.'
        for k in FAMILIAS:
            lineas = fechado(k).split('\n')
            for i in range(1, len(lineas) + 1):
                with self.subTest(k=k, i=i):
                    self.lee('\n'.join([*lineas[:i], extra, *lineas[i:]]), 'SIN_RESOLVER')
            with self.subTest(k=k, i='recurrente'):
                self.lee(recurrente(k) + f'\n{R}Sensor failure.', 'SIN_RESOLVER')

    def test_casi_iguales(self):
        rango, resumen = fechado('rango'), recurrente('rango')
        for i, bloque in enumerate((
                rango.replace('at 0.94.', 'at 0.94. Check the sensor.'), rango.replace('at 0.94.', 'at ********.'), rango.replace('at 0.94.', 'at NaN.'),
                rango.replace('Tower range', 'Tower outlet range'), rango.replace('1.11 to 22.22', '1.11 to 99.99'),
                rango.replace('VariableSpeed', 'SingleSpeed'), rango.replace('** Warning **', '** Severe  **', 1).replace('Severe ', 'Warning2'),
                rango.replace('...Range temperatures', '...Approach temperatures'), rango.replace('may not adversely', 'may adversely'),
                rango + '\n' + rango.split('\n')[-1], fechado('wb') + '\n' + C + ESPERABLE, rango.replace('RUN PERIOD 1', 'RUN PERIOD 2'),
                resumen.replace('error continues...', 'error continues... and the model is unstable'), resumen.replace('0 times.', 'several times.'),
                resumen.replace('   *************  ** W', '   ** W'), '\n'.join(resumen.split('\n')[:1]),
                resumen.replace('Tower range', 'Generator range'))):
            with self.subTest(i=i):
                self.lee(bloque, 'SIN_RESOLVER')

    def test_el_caudal_sigue_en_la_regla_general(self):
        agua = fechado('rango').replace('Tower range temperature', 'Water flow rate ratio').replace('Range temperatures', 'Water flow rate ratios')
        for dia in ('01/01', '01/02', '01/04'):
            with self.subTest(dia):
                self.lee(agua.replace('01/02', dia), 'SIN_RESOLVER')

    def test_una_infraccion_manda_sobre_el_aviso(self):
        texto = self.insertar(fechado('wb') + f'\n{C}Sensor failure.')
        r = obj(self.run / 'records.json')
        r['cierres'][30]['zone'] = 1.0
        s.guardar(self.run / 'records.json', r)
        s.sellar(self.p)
        _, l = base.evaluar(self.p)
        self.assertEqual((l['lectura'], l['dudas']), ('NO_VALIDO', {'aviso_nuevo': [texto]}))


class SimHVAC(Preparado):
    """La regla no cambia. Lo que no conoce debajo de su cabecera deja de perderse."""
    CONOCIDAS = ('The solution for one or more of the Air Loop HVAC systems did not appear to converge',
                 'The solution for one or more plant systems did not appear to converge',
                 'Air System Named = CRAH did not converge for mass flow rate', 'Check values should be zero. Most Recent values listed first.',
                 'Demand-to-Supply interface mass flow rate check value iteration history trace: 0.000000,-1.476024,',
                 'Supply-to-demand interface deck 1 energy check value iteration history trace: 18329.483525,1.0E-005,',
                 '...use Output:Diagnostics,DisplayExtraWarnings; to show more details on each max iteration exceeded.')

    def con(self, *lineas):
        paso = 4 * 30 + 1
        p = self.armar(iteraciones={(paso, 1): 21})
        bloque = base.fechada(195, paso, 1, obj(p / 'run/s/records.json')['pasos'][paso - 1]['subpasos'])
        avisar(p, '\n'.join([bloque, *('   **   ~~~   ** ' + x for x in lineas)]))
        return p

    def test_continuaciones_conocidas(self):
        m, l = self.espera(self.con(*self.CONOCIDAS), 'VALIDO')
        self.assertEqual((m['avisos_nuevos'], m['simhvac']['incidencias']), ([], 1))

    def test_continuacion_desconocida(self):
        m, l = self.espera(self.con(self.CONOCIDAS[0], 'Sensor failure, heat balance calculation failed.'), 'SIN_RESOLVER', 'aviso_nuevo')
        self.assertIn('** ~~~ ** Sensor failure, heat balance calculation failed.', ' '.join(str(l['dudas']['aviso_nuevo']).split()))
        self.assertEqual((m['simhvac']['incidencias'], m['simhvac']['motivo']), (1, None))


if __name__ == '__main__':
    unittest.main(verbosity=2)
