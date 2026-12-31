"""Tolerancia de caudal del supervisor en el inicio de `consignas` y en `etapas`."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from comun import obj
import evaluar_c as ev
import apoyo_transferencia as f8
import motor as sim
import sintetico as s
import trayectoria
import transferencia as tr

setUpModule = f8.tres_ensayos

FIN_CALENTAMIENTO = 400.0000005693523      # caudal real de T1 al terminar el calentamiento
PASOS = (1, 97, 150)
FAN, COND, AIR, WATER = range(4)
APLICAR = trayectoria.aplicar


def sesgo(n, canal, desvio):
    """P_1 que en el paso real `n` entrega `desvio` de mas en un canal: igual en el motor simulado y en la replica.
    Solo asi se aislan los dos controles: con la replica real (1e-7) ese desvio no pasaria nunca."""
    estado = dict(paso=0)

    def aplicar(j, previo, accion):
        x = APLICAR(j, previo, accion)
        if j == 0:
            estado['paso'] += 1
        return x + desvio if (estado['paso'], j) == (n, canal) else x
    return aplicar


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='g7-f8-'))
        previo = tr.C1
        cls.addClassCleanup(lambda: (setattr(tr, 'C1', previo), shutil.rmtree(cls.tmp)))
        f8.c1_sintetico(cls.tmp)

    def nueva(self):
        return Path(tempfile.mkdtemp(dir=self.tmp))

    def con_calentamiento(self, base, nombre, bomba=FIN_CALENTAMIENTO):
        """Ensayo sintetico cuya bomba termina el calentamiento en `bomba`."""
        def fisica(m):
            v = sim.fisica_fija(m)
            if m.warm:
                v['pump_flow'] = bomba
            return v
        p = s.armar(base / nombre, nombre, base=base, fisica=fisica)
        return f8.evaluar(base, nombre), obj(p / 'medicion.json'), obj(p / 'run/s/records.json')

    def sesgado(self, nombre, n, canal, desvio):
        """Lectura con el P_1 sesgado; el contador de pasos arranca en el periodo real y en cada relectura."""
        base = self.nueva()
        real = sim.Motor._ems
        falso = sesgo(n, canal, desvio)

        def ems(m):
            with mock.patch.object(trayectoria, 'aplicar', APLICAR if m.warm or m.kind != 3 else falso):
                real(m)

        with mock.patch.object(sim.Motor, '_ems', ems):
            p = s.armar(base / nombre, nombre, base=base)
        relectura = ev.relectura

        def releer(reg, ensayo):
            if ensayo['nombre'] != nombre:
                return relectura(reg, ensayo)
            with mock.patch.object(trayectoria, 'aplicar', sesgo(n, canal, desvio)):
                return relectura(reg, ensayo)

        with mock.patch.object(ev, 'relectura', releer):
            l = f8.evaluar(base, nombre)
        aplicada = obj(p / 'run/s/records.json')['pasos'][n - 1]['aplicadas'][canal]
        return l, aplicada


class CalentamientoDesviado(Base):
    def test_2_y_3_t1_control_ok_y_t3_aceptado(self):
        base = self.nueva()
        l1, m1, reg1 = self.con_calentamiento(base, 'T1')
        self.assertEqual(reg1['estado_inicial'][COND], FIN_CALENTAMIENTO)
        self.assertEqual({p['aplicadas'][COND] for p in reg1['pasos']}, {FIN_CALENTAMIENTO})
        self.assertEqual((l1['lectura'], l1['motivos']), ('CONTROL_OK', {}), m1['fallos'])
        l3, m3, reg3 = self.con_calentamiento(base, 'T3')
        caudal = [p['aplicadas'][COND] for p in reg3['pasos']]
        self.assertEqual((set(caudal[:96]), caudal[96], set(caudal[97:])),
                         ({FIN_CALENTAMIENTO}, 300.0000005693523, {300.0}))
        self.assertEqual((l3['lectura'], l3['motivos']), ('ACEPTADO', {}), m3['fallos'])


class Limites(Base):
    def probar(self, canal, desvio, esperado):
        pedido = {FAN: 900, COND: 400, AIR: 15.5, WATER: 8.0}[canal]
        inicio = ev.es.por_canal(ev.UMBRALES['inicial'])[canal]
        for n in PASOS:
            with self.subTest(paso=n, canal=canal, desvio=desvio):
                l, aplicada = self.sesgado('T1', n, canal, desvio)
                self.assertAlmostEqual(aplicada - (inicio if n == 1 else pedido), desvio, delta=5e-8)
                self.assertEqual(l['lectura'], esperado, l['motivos'])
                if esperado == 'SIN_RESOLVER':
                    self.assertEqual(list(l['motivos'])[0], 'consignas' if n == 1 else 'etapas', l['motivos'])
                    if n == 1:
                        self.assertIn('paso 1: inicio', l['motivos']['consignas'])

    def test_4_condensacion_0_00009_pasa(self):
        self.probar(COND, 0.00009, 'CONTROL_OK')

    def test_4_ventilador_0_00009_pasa(self):
        self.probar(FAN, 0.00009, 'CONTROL_OK')

    def test_4_condensacion_0_0002_para(self):
        self.probar(COND, 0.0002, 'SIN_RESOLVER')

    def test_4_ventilador_0_0002_para(self):
        self.probar(FAN, 0.0002, 'SIN_RESOLVER')

    def a_300(self, canal):
        for n in PASOS[1:]:
            for desvio, esperado in ((0.00009, 'ACEPTADO'), (0.0002, 'SIN_RESOLVER')):
                with self.subTest(paso=n, desvio=desvio):
                    l, _ = self.sesgado('T2', n, canal, desvio)
                    self.assertEqual(l['lectura'], esperado, l['motivos'])

    def test_4_a_300_condensacion(self):
        self.a_300(COND)

    def test_4_a_300_ventilador(self):
        self.a_300(FAN)

    def test_5_suministro_una_millonesima_para(self):
        self.probar(AIR, 0.000001, 'SIN_RESOLVER')

    def test_5_agua_una_millonesima_para(self):
        self.probar(WATER, 0.000001, 'SIN_RESOLVER')

    def test_4_la_replica_de_p1_sigue_en_1e_7(self):
        """Con la replica real, un desvio registrado que la accion no explica sigue parando, aunque sea de 0,00009."""
        reg = obj(tr.C1 / 'run/s/records.json')
        ensayo = obj(tr.C1 / 'ensayo.json')
        self.assertTrue(ev.relectura(reg, ensayo))
        for n in PASOS:
            for canal in (FAN, COND):
                mal = copy.deepcopy(reg)
                mal['pasos'][n - 1]['aplicadas'][canal] += 0.00009
                with self.assertRaisesRegex(ValueError, f'^paso {n}: aplicada a .* de la replica de P_1'):
                    ev.relectura(mal, ensayo)


class SinMarca(Base):
    def test_7_por_fase_sin_la_marca_todo_es_posterior(self):
        base = self.nueva()
        shutil.copytree(tr.C1 / 'run', base / 'run')
        err = base / 'run/s/output/eplusout.err'
        con = tr.por_fase(base / 'run/s')
        self.assertEqual({simulando for simulando, _, _ in con}, {False, True})
        err.write_text('\n'.join(x for x in err.read_text().split('\n') if tr.MARCA not in x))
        sin = tr.por_fase(base / 'run/s')
        self.assertEqual({simulando for simulando, _, _ in sin}, {True})
        self.assertEqual([b for _, _, b in sin], [b for _, _, b in con if b[0].strip('* ') != tr.MARCA])


if __name__ == '__main__':
    unittest.main(verbosity=2)
