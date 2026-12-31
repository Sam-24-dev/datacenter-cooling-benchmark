"""Curvas y torre leidas de la planta (aqui, la sintetica) y contrato de variables contra las senales y el codigo."""
import math
import unittest

from comun import A, G7, RUN, obj
import control_c as cc
import dominio as dm
import estados as es
import evaluar_c as ev
import evaluate_r1

PLANTA = obj(RUN / 'plant.epJSON')
VARIABLES = obj(A / 'src/contrato/variables.json')
LIM = dm.limites(PLANTA)
AGUA, COND = 7.0, 29.0


def torre():
    t, = [v for k, v in evaluate_r1.tamanos(RUN).items()
          if k[0] == 'CoolingTower:VariableSpeed' and k[2] == 'Design Water Flow Rate']
    return dm.Torre(PLANTA, t)


class Curvas(unittest.TestCase):
    def test_limites_de_la_planta(self):
        self.assertEqual(LIM, {
            'CAPFT': {'x': ('consigna_agua', 5, 10), 'y': ('cond_in', 17.78, 46.11)},
            'EIRFT': {'x': ('evap_out', 5, 10), 'y': ('cond_in', 17.78, 46.11)},
            'EIRFPLR': {'x': ('plr', 0.1, 1)}})

    def test_limites_inclusivos_y_tolerancia_de_1e_6(self):
        f = lambda e=AGUA, c=COND, p=0.25, a=AGUA: dm.causas([[e, c, p]], a, LIM)
        for bien in (dict(e=10.000000000000002), dict(e=10 + 9e-7), dict(e=5 - 9e-7), dict(c=17.78), dict(c=46.11),
                     dict(p=0.1), dict(p=1 + 9e-7), dict(a=10.000000000000002)):
            self.assertEqual(f(**bien), set(), bien)
        self.assertEqual(f(e=10 + 2e-6), {'dominio:EIRFT.x'})
        self.assertEqual(f(a=10 + 2e-6), {'dominio:CAPFT.x'})
        self.assertEqual(f(e=5 - 2e-6), {'dominio:EIRFT.x'})
        self.assertEqual(f(c=17.7), {'dominio:CAPFT.y', 'dominio:EIRFT.y'})
        self.assertEqual(f(c=46.2), {'dominio:CAPFT.y', 'dominio:EIRFT.y'})
        self.assertEqual(f(p=0.09), {'dominio:EIRFPLR.x'})
        self.assertEqual(f(p=1.1, e=11), {'dominio:EIRFPLR.x', 'dominio:EIRFT.x'})

    def test_un_solo_subpaso_fuera_basta(self):
        self.assertEqual(dm.causas([[7, 29, .25], [10.5, 29, .25], [7, 29, .25]], AGUA, LIM), {'dominio:EIRFT.x'})

    def test_parada_no_evalua_y_lo_que_falta_es_desconocido(self):
        self.assertEqual(dm.causas([[14.0, 12.0, 0.0]], AGUA, LIM), set())
        for malo in ([], None, [[None, 29, .25]], [[7, math.nan, .25]], [[7, 29, None]]):
            self.assertEqual(dm.causas(malo, AGUA, LIM), {'dominio_desconocido'})
        self.assertEqual(dm.causas([[7, 29, .25]], None, LIM), {'dominio_desconocido'})


class Torre(unittest.TestCase):
    def test_relaciones_y_celdas(self):
        t = torre()
        for caudal, celdas, relacion in ((300, 1, 0.186), (400, 1, 0.248), (2400, 2, 0.744)):
            x = t.paso(caudal, 30.0)
            self.assertEqual((x['celdas'], x['dominio']), (celdas, 'FUERA_DE_DOMINIO'))
            self.assertAlmostEqual(x['relacion'], relacion, delta=0.0035 if caudal == 2400 else 0.001)
        self.assertAlmostEqual(t.relacion_diseno, 1.00904, delta=1e-5)

    def test_la_envolvente_queda_fuera_y_la_emergencia_dentro(self):
        t = torre()
        for tibio in (18, 30, 41):
            r = [t.paso(c, tibio) for c in range(300, 2401)]
            self.assertEqual({x['dominio'] for x in r}, {'FUERA_DE_DOMINIO'}, tibio)
        # hallazgo: con 42 C o mas a la entrada, los ultimos kg/s antes de 2400 rozan el 0,75 y no se acreditan
        roza = [c for c in range(300, 2401) if t.paso(c, 45)['dominio'] != 'FUERA_DE_DOMINIO']
        self.assertEqual((roza, t.paso(2400, 45)['dominio']), ([2397, 2398, 2399, 2400], 'DOMINIO_NO_COMPROBADO'))
        self.assertEqual(t.paso(3245, 30)['dominio'], 'EN_DOMINIO')
        cambio = [c for c in range(300, 2400) if t.paso(c, 30)['celdas'] != t.paso(c + 1, 30)['celdas']]
        self.assertEqual(len(cambio), 1)
        self.assertAlmostEqual(cambio[0], 537.8, delta=2)

    def test_lo_que_no_se_puede_comprobar(self):
        t = torre()
        borde = 0.75 * 2 * t.calibrado * dm.densidad(30) / 2
        self.assertEqual({t.paso(*x)['dominio'] for x in ((None, 30), (300, None), (math.nan, 30), (borde, 30))},
                         {'DOMINIO_NO_COMPROBADO'})


class Variables(unittest.TestCase):

    def test_unidad_y_agregacion_contra_el_diccionario_del_sql(self):
        db = ev.conectar(ev.salida(RUN) / 'eplusout.sql')
        dd = {(r['Name'].casefold(), (r['KeyValue'] or '').casefold()): (r['Units'] or '', r['Type'])
              for r in db.execute("select * from ReportDataDictionary where ReportingFrequency='Zone Timestep'")}
        db.close()
        filas = [v for v in VARIABLES if v['fuente']]
        senal = {s['code']: s for s in cc.senales(obj(G7 / 'signals.json'))}
        self.assertGreater(len(filas), 20)
        for v in filas:
            s = senal[v['fuente']]
            unidad, tipo = dd[s['name'].casefold(), s['key'].casefold()]
            self.assertEqual((v['unidad_motor'], v['tipo_motor']), (unidad, tipo), v['variable'])

    def test_lo_que_ve_el_controlador_esta_en_el_contrato_y_nada_mas(self):
        entrada = {v['variable'] for v in VARIABLES if v['uso'] == 'entrada'}
        self.assertEqual(entrada, set(es.PERMITIDAS))
        prohibidas = {v['variable'] for v in VARIABLES if v['uso'] == 'prohibida'}
        self.assertEqual(prohibidas & set(es.PERMITIDAS), set())
        self.assertLessEqual({'utilizacion', 'rh_exterior', 'fecha', 'hora_del_dia', 'clima', 'episodio'}, prohibidas)


if __name__ == '__main__':
    unittest.main(verbosity=2)
