"""Avisos y recurrencias comparados con C1, sin clasificar por palabras."""
import shutil
import tempfile
import unittest
from pathlib import Path

from comun import obj
import apoyo_transferencia as f8
import motor as sim
import sintetico as s
import test_transferencia_caudal as c2
import transferencia as tr

setUpModule = f8.tres_ensayos

DOS_CIRCUITOS = ('   ** Warning ** Chiller:Electric:EIR "TEST" - Condenser and evaporator circuits\n'
                 '   **   ~~~   ** Condenser water flow rate is below minimum.')
AGUA = f'   ** Warning ** {c2.TORRE}Water flow rate ratio is outside model boundaries at 9.00E-002.'
AGUA_RECURRENTE = c2.recurrencia(3).replace('Tower approach temperature', 'Water flow rate ratio')
UBICACION = '   ** Warning ** Weather file location will be used rather than entered (IDF) Location object.'
FECHADO = UBICACION + '\n   **   ~~~   **  Occurrence info = RUN PERIOD 1, 03/07 05:00 - 05:15'


class Base(c2.Base):
    ANTES_C1 = ()

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='g7-f8-'))
        previo = tr.C1
        cls.addClassCleanup(lambda: (setattr(tr, 'C1', previo), shutil.rmtree(cls.tmp)))
        f8.c1_sintetico(cls.tmp, cls.AVISOS_C1, cls.ANTES_C1)

    def correr(self, nombre='T2', avisos=(), antes=(), base=None, fisica=sim.fisica_fija, tocar=None):
        """(lectura, medicion) de un ensayo con avisos despues y antes de la marca."""
        base = base or Path(tempfile.mkdtemp(dir=self.tmp))
        p = s.armar(base / nombre, nombre, base=base, fisica=fisica)
        for bloque in avisos:
            f8.avisar(p, bloque)
        for bloque in antes:
            f8.avisar(p, bloque, antes=True)
        if tocar:
            err = p / 'run/s/output/eplusout.err'
            err.write_text(tocar(err.read_text()))
            s.sellar(p)
        return f8.evaluar(base, nombre), obj(p / 'medicion.json')

    def es(self, l, lectura, *motivos):
        self.assertEqual((l['lectura'], list(l['motivos'])), (lectura, list(motivos)))

    def t1_y_t3(self, **avisos):
        """T1, T3 con el T1 real como control, y T3 como si T1 hubiera dado CONTROL_OK."""
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        l1, _ = self.correr('T1', base=base, **avisos)
        l3, m3 = self.correr('T3', base=base, **avisos)
        return l1, l3, tr.lectura_de('T3', m3, 'CONTROL_OK')


class Relevantes(Base):
    def test_1_b5_dos_circuitos_en_t1_y_t3(self):
        l1, l3, solo = self.t1_y_t3(avisos=[DOS_CIRCUITOS])
        self.assertEqual([x['lectura'] for x in (l1, l3, solo)], ['SIN_RESOLVER'] * 3)
        self.es(l1, 'SIN_RESOLVER', 'aviso_relevante')
        aviso, = l1['motivos']['aviso_relevante']
        self.assertEqual((aviso['texto'], aviso['veces']), ([x.strip() for x in DOS_CIRCUITOS.split('\n')], 1))

    def test_1_b5_dos_circuitos_solo_en_t2(self):
        self.es(self.correr(avisos=[DOS_CIRCUITOS])[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_2_b6_caudal_de_aire_de_la_torre(self):
        for aviso in (AGUA.replace('Water', 'Air'),
                      f'   ** Warning ** {c2.TORRE}Design Air Flow Rate was autosized to 12.00.'):
            for donde in ('avisos', 'antes'):
                self.es(self.correr(**{donde: [aviso]})[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_3_textos_literales(self):
        """Con la adenda solo descarta el fechado en las horas 25-72; la recurrencia sola ya no."""
        self.es(self.correr('T2', avisos=[c2.TORRE_CAUDAL])[0], 'DESCARTADO', 'aviso_caudal')
        self.es(self.correr('T1', avisos=[c2.TORRE_CAUDAL])[0], 'SIN_RESOLVER', 'aviso_caudal')
        self.es(self.correr('T2', avisos=[AGUA_RECURRENTE])[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_3_una_palabra_cambiada(self):
        agua = c2.TORRE_CAUDAL
        for aviso in (agua.replace('Water', 'Air'), AGUA_RECURRENTE.replace('Water', 'Air'),
                      agua.replace('ratio is', 'ratio was'), agua.replace('VariableSpeed', 'SingleSpeed'),
                      agua.replace('E-002.', 'E-002. Check the pump.'),
                      agua.replace('** W', '*************  ** W', 1)):
            self.es(self.correr(avisos=[aviso])[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_4_previo_en_t1_y_t3(self):
        l1, l3, _ = self.t1_y_t3(antes=[UBICACION])
        self.es(l1, 'CONTROL_OK')
        self.es(l3, 'ACEPTADO')

    def test_4_previo_solo_en_t2_o_solo_en_t3(self):
        self.es(self.correr(antes=[UBICACION])[0], 'SIN_RESOLVER', 'aviso_nuevo')
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        self.es(self.correr('T1', base=base)[0], 'CONTROL_OK')
        self.es(self.correr('T3', antes=[UBICACION], base=base)[0], 'SIN_RESOLVER', 'aviso_nuevo')

    def test_4_el_mismo_despues_de_la_marca_para_t1(self):
        self.es(self.correr('T1', avisos=[UBICACION])[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_6_bloque_conocido_una_vez_mas(self):
        lineas = (tr.C1 / 'run/s/output/eplusout.err').read_text().split('\n')
        for marca, donde, *motivos in (
                ('ZoneAirDistribution', 'antes', 'aviso_nuevo'),            # previo, sin "flow"
                ('SizeFan', 'antes', 'aviso_relevante'),                    # previo, con "flow"
                ('ZoneAirDistribution', 'avisos', 'aviso_relevante'),       # en C1 solo sale antes de la marca
                ('COMMERCIAL-COAL', 'avisos', 'aviso_relevante')):          # posterior
            i = next(i for i, x in enumerate(lineas) if marca in x)
            while '~~~' in lineas[i]:
                i -= 1
            j = i + 1
            while '~~~' in lineas[j]:
                j += 1
            l, _ = self.correr(**{donde: ['\n'.join(lineas[i:j])]})
            self.es(l, 'SIN_RESOLVER', *motivos)
            aviso, = l['motivos'][motivos[0]]
            otra_fase = (marca, donde) == ('ZoneAirDistribution', 'avisos')
            self.assertEqual((aviso['veces'], aviso['en_la_referencia']), (1, 0) if otra_fase else (2, 1), marca)

    def test_7_sin_la_marca_todo_es_relevante(self):
        sin = lambda t: ''.join(x for x in t.splitlines(True) if x.strip('* \n') != 'Beginning Simulation')
        self.es(self.correr('T1', antes=[UBICACION])[0], 'CONTROL_OK')
        self.es(self.correr('T1', antes=[UBICACION], tocar=sin)[0], 'SIN_RESOLVER', 'aviso_relevante')
        # sin marca no se sabe que salio antes: ni los bloques previos de C1 quedan justificados (adenda, A1)
        self.es(self.correr('T1', tocar=sin)[0], 'SIN_RESOLVER', 'aviso_relevante')


class FechadoEnTodos(Base):
    ANTES_C1 = (FECHADO,)

    def test_5_con_fecha_en_c1_y_en_los_tres(self):
        l1, l3, solo = self.t1_y_t3(antes=[FECHADO])
        for l in (l1, self.correr(antes=[FECHADO])[0], solo):
            self.es(l, 'SIN_RESOLVER', 'aviso_relevante')
        self.assertEqual(l3['lectura'], 'SIN_RESOLVER')


def bulbo(fecha):
    return (f'   ** Warning ** {c2.TORRE}Inlet air wet-bulb temperature is outside model boundaries at 29.45.\n'
            f'   **   ~~~   **  ...Valid range = -34.40 to 29.44. Occurrence info = RUN PERIOD 1, {fecha} 11:45 - 12:00')


class Torre(Base):
    AVISOS_C1 = (c2.aproximacion('03/07'),)

    def test_8_una_recurrencia_sin_explicar(self):
        l, _ = self.correr(avisos=[c2.aproximacion('03/07'), c2.recurrencia(1)])
        self.es(l, 'SIN_RESOLVER', 'torre_sin_situar')

    def test_8_las_que_explica_el_calculo_no_paran(self):
        """Dos pasos calculados en 1-24 y uno fechado: queda sitio para una recurrencia, no para dos."""
        rec = lambda n: c2.recurrencia(n).replace('Tower approach', 'Inlet air wet-bulb')
        calor = c2.fisica(lambda n: n in (50, 51), wetbulb=29.5)
        l, m = self.correr('T1', fisica=calor, avisos=[bulbo('03/07'), rec(1)])
        self.assertEqual(m['transferencia']['torre']['recuento']['wb'], dict(fechados=1, recurrentes=1, calculados=2))
        self.es(l, 'CONTROL_OK')
        l, _ = self.correr('T1', fisica=calor, avisos=[bulbo('03/07'), rec(2)])
        self.es(l, 'SIN_RESOLVER', 'torre_sin_situar')

    def test_recuento_junto_al_de_su_control(self):
        l, _ = self.correr(avisos=[c2.aproximacion('03/07')])
        self.es(l, 'ACEPTADO')
        uno = dict(fechados=1, recurrentes=0, calculados=0)
        self.assertEqual(l['recuento_torre']['approach'], dict(ensayo=uno, control=uno))
        l1, l3, _ = self.t1_y_t3()
        self.assertIsNone(l1['recuento_torre'])
        cero = dict(uno, fechados=0)
        self.assertEqual(l3['recuento_torre'], {k: dict(ensayo=cero, control=cero) for k in tr.DOMINIO})

    def test_categoria_de_torre_que_ademas_habla_de_caudal(self):
        l, _ = self.correr(avisos=[c2.aproximacion('03/07') + '\n   **   ~~~   **  ...Water flow rate = 300.00'])
        self.es(l, 'SIN_RESOLVER', 'aviso_relevante')


if __name__ == '__main__':
    unittest.main(verbosity=2)
