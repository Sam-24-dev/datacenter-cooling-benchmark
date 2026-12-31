"""Senales del cierre, prefijo, politica por dia, variantes R1-R6, causalidad y replica de los pilotos."""
import json
import unittest
import unittest.mock

from comun import U, earth
from apoyo_dataset import A4, A24, ESCALERA, R, calor, correr, variable
import estados as es
import motor as sim
import rbc

EMERGENCIA = [2000.0, 5000.0, 10.0, 5.6]
SEIS = [[1000, 300, 12, 6], [1200, 700, 13, 7], [1400, 1300, 15, 9], [1000, 300, 12, 6], [1450, 2400, 11, 10], [900, 400, 14, 8]]


def sin_latencia(ds):
    return [{k: v for k, v in d.items() if k != 'latencia_ms'} for d in ds]


class Cierre(unittest.TestCase):
    def test_senales_nuevas_medidas_aparte(self):
        _, r = correr([R('R1')], fisica=variable)
        self.assertEqual(len(r['cierres']), 48)
        for h in (1, 2, 24, 25, 48):
            filas, c = r['pasos'][4 * h - 4:4 * h], r['cierres'][h - 1]
            for n in ('outdoor', 'wetbulb', 'zone', 'inlet', 'cond_out'):
                self.assertAlmostEqual(c[n], sum(p['api'][n] for p in filas) / 4, delta=1e-12, msg=(h, n))
            self.assertAlmostEqual(c['cpu_W'], sum(p['api']['cpu'] for p in filas) / 3600, delta=1e-6)
            self.assertEqual(c['sup'], ['NORMAL'] * 4)
            self.assertEqual(c['intervenidos'], [])
            for j in range(4):
                self.assertAlmostEqual(c['aplicada'][j], sum(p['aplicadas'][j] for p in filas) / 4, delta=1e-12)

    def test_desfase_it_con_el_suministro_del_paso_anterior(self):
        _, r = correr([R('R1')], fisica=variable)
        p = r['pasos']
        self.assertIsNone(r['cierres'][0]['desfase_it'])        # el primer paso no tiene suministro previo
        for h in (2, 25, 48):
            esperado = sum(p[i]['api']['inlet'] - p[i - 1]['api']['supply'] for i in range(4 * h - 4, 4 * h)) / 4
            mismo = sum(p[i]['api']['inlet'] - p[i]['api']['supply'] for i in range(4 * h - 4, 4 * h)) / 4
            self.assertAlmostEqual(r['cierres'][h - 1]['desfase_it'], esperado, delta=1e-12)
            self.assertNotAlmostEqual(esperado, mismo, places=3)

    def test_consignas_del_cierre_son_las_de_su_hora(self):
        _, r = correr([A24(1500, 2400, 11, 10)], fisica=variable)
        por_hora = {d['hora']: d for d in r['decisiones']}
        for h in range(2, 49):
            c = r['cierres'][h - 1]
            self.assertEqual((c['propuesta'], c['limitada']), (por_hora[h]['propuesta'], por_hora[h]['final']), h)
        self.assertEqual(r['cierres'][0]['limitada'], [900, 400, 11, 5.6])
        c = r['cierres'][24]
        self.assertEqual((c['propuesta'], c['limitada']), ([1500, 2400, 11, 10], [1000, 500, 15, 8.5]))

    def test_proteccion_y_recuperacion_quedan_en_el_cierre(self):
        _, r = correr([A24(900, 400, 15.5, 8)], fisica=calor(2, 3, 1))
        c = r['cierres'][24 + 2]
        self.assertEqual(c['sup'], ['NORMAL', 'PROTECCION', 'RECUPERACION', 'RECUPERACION'])
        self.assertEqual(c['intervenidos'], [0, 1, 2, 3])
        filas = r['pasos'][96 + 8:96 + 12]
        self.assertEqual(filas[1]['aplicadas'], EMERGENCIA)
        self.assertEqual([p['intervenidos'] for p in filas], [[], [0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(r['cierres'][-1]['intervenidos'], [])

    def test_argumentos_de_las_curvas_por_subpaso(self):
        _, r = correr([R('R1')], fisica=variable)
        for p in r['pasos']:
            self.assertEqual(len(p['curvas']), p['subpasos'])
        self.assertEqual(r['pasos'][-1]['curvas'][0], [r['pasos'][-1]['aplicadas'][3], 29.0, 0.25])


class Prefijo(unittest.TestCase):
    def test_24_horas_comunes_con_cualquier_politica(self):
        for dias in ([R('R6')], [A24(1500, 2400, 11, 10)], [A4(*SEIS), R('R2')]):
            _, r = correr(dias, fisica=variable)
            self.assertEqual([c['limitada'] for c in r['cierres'][:24]], ESCALERA)
            for h in range(24):
                for p in r['pasos'][4 * h:4 * h + 4]:
                    for a, b, tol in zip(p['aplicadas'], ESCALERA[h], (1e-4, 1e-4, 1e-7, 1e-7)):
                        self.assertLessEqual(abs(a - b), tol)
            self.assertEqual({d['politica'] for d in r['decisiones'][:23]}, {'prefijo'})
            self.assertNotEqual(r['decisiones'][23]['politica'], 'prefijo')       # la de la hora 25


class PoliticaPorDia(unittest.TestCase):
    def test_objetivos_de_4_y_24_horas_y_variante(self):
        _, r = correr([A4(*SEIS), A24(1111, 2222, 13.3, 7.7), R('R5')])
        d = {x['hora']: x for x in r['decisiones']}
        for h in range(25, 49):
            self.assertEqual((d[h]['propuesta'], d[h]['politica']), (SEIS[(h - 25) // 4], 'aleatorio_4h'), h)
        for h in range(49, 73):
            self.assertEqual((d[h]['propuesta'], d[h]['politica']), ([1111, 2222, 13.3, 7.7], 'aleatorio_24h'))
        self.assertEqual({d[h]['politica'] for h in range(73, 97)}, {'R5'})
        self.assertEqual(len(r['pasos']), 4 * 24 * 4)

    def test_rampa_y_envolvente_en_cada_cambio(self):
        _, r = correr([A4(*SEIS), A24(3000, 100, 20, 3)])
        for d in r['decisiones']:
            for x, y, paso, (lo, hi) in zip(d['final'], d['previa'], (100, 100, 0.5, 0.5),
                                            ((900, 1500), (300, 2400), (11, 15.5), (5.6, 10))):
                self.assertLessEqual(abs(x - y), paso + 1e-9)
                self.assertTrue(lo <= x <= hi)

    def test_al_cambiar_de_politica_no_se_reinicia_nada(self):
        _, r = correr([A24(1500, 2400, 11, 10), R('R1')])
        d = {x['hora']: x for x in r['decisiones']}
        self.assertEqual(d[49]['previa'], d[48]['final'])
        self.assertEqual([p['dia'] for p in r['pasos'][::96]], [1, 2, 3])
        self.assertEqual(d[48]['final'][1], 2400)      # 400 + 20 rampas de 100
        self.assertEqual(d[49]['final'][1], 2400)      # salto de 8: R1 no toca la condensacion

    def test_una_recuperacion_pendiente_pasa_al_dia_siguiente(self):
        _, r = correr([A24(900, 400, 15.5, 8), R('R1')], fisica=calor(2, 24, 3))
        self.assertEqual([p['sup'] for p in r['pasos'][191:194]], ['PROTECCION', 'RECUPERACION', 'RECUPERACION'])
        self.assertEqual(r['cierres'][48]['intervenidos'], [0, 1, 2, 3])

    def test_el_rbc_solo_recibe_dos_cierres(self):
        vistos = []

        class Espia(rbc.RBC):
            def decidir(self, cierres, consigna):
                vistos.append(len(cierres))
                return super().decidir(cierres, consigna)
        with unittest.mock.patch.object(rbc, 'RBC', Espia):
            correr([R('R3')])
        self.assertEqual(vistos, [2] * 24)

    def test_plan_incompleto_se_rechaza(self):
        for malo in (dict(tipo='aleatorio_4h', objetivos=[[900, 400, 15.5, 8]]), dict(tipo='rbc', variante='R7'),
                     dict(tipo='aleatorio_24h', objetivos=[[900, 400, 15.5]])):
            with self.assertRaises((ValueError, KeyError)):
                correr([malo])


def cierre(**k):
    c = dict(zone=25.0, inlet=25.8, rh_inlet=40.0, dew=9.0, supply=13.25, set_air=13.0, cond_in=29.0, cond_out=37.0,
             secondary_W=100000.0)
    return dict(c, **k)


class Variantes(unittest.TestCase):
    BASE = [1200, 1000, 13.0, 7.0]

    def delta(self, v, *cierres, consigna=None):
        consigna = consigna or self.BASE
        p, _ = rbc.RBC(U, v).decidir(list(cierres), list(consigna))
        return [round(a - b, 6) for a, b in zip(p, consigna)]

    def test_salto_de_condensacion(self):
        for v, limite in (('R1', 8), ('R4', 8), ('R2', 10), ('R5', 10)):
            for salto, d in ((limite + 0.51, 50), (limite + 0.5, 0), (limite, 0), (limite - 0.5, 0), (limite - 0.51, -50)):
                self.assertEqual(self.delta(v, cierre(cond_out=29 + salto))[1], d, (v, salto))

    def test_r3_y_r6_proponen_300_con_cualquier_salto_y_caudal(self):
        for v in ('R3', 'R6'):
            for salto in (3, 8, 14):
                for cond in (300, 320, 400, 1000, 2400):
                    consigna = [1200, cond, 13, 7]
                    p, _ = rbc.RBC(U, v).decidir([cierre(cond_out=29 + salto)], list(consigna))
                    self.assertEqual(p[1], 300, (v, salto, cond))
                    p, info = rbc.RBC(U, v).decidir([cierre(inlet=27, cond_out=29 + salto)], list(consigna))
                    self.assertEqual((p[1], info['seguridad']), (cond, True), 'con seguridad se retiene')

    def test_r3_y_r6_bajan_a_300_a_razon_de_la_rampa_comun(self):
        def horas(v, desde, **medida):
            consigna, n = [900, desde, 15.5, 8], 0
            while consigna[1] != 300:
                propuesta, _ = rbc.RBC(U, v).decidir([cierre(**medida)], list(consigna))
                nueva = es.limitar(propuesta, consigna, U)
                self.assertLessEqual(abs(nueva[1] - consigna[1]), 100)
                if nueva[1] == consigna[1]:
                    return None
                consigna, n = nueva, n + 1
            return n
        for v in ('R3', 'R6'):
            self.assertEqual((horas(v, 400), horas(v, 2400)), (1, 21), v)
            self.assertEqual([horas(v, x, inlet=27) for x in (400, 2400)], [None, None], v)

    def test_r3_y_r6_en_el_episodio_completo(self):
        """Con el adaptador: de 400 a 300 en la hora 25, y de 2400 a 300 en 21 horas del dia siguiente."""
        for v in ('R3', 'R6'):
            _, r = correr([R(v)])
            d = {x['hora']: x for x in r['decisiones']}
            self.assertEqual((d[24]['final'][1], d[25]['propuesta'][1], d[25]['final'][1]), (400, 300, 300), v)
            _, r = correr([A24(900, 2400, 15.5, 8), R(v)])
            d = {x['hora']: x for x in r['decisiones']}
            self.assertEqual([d[h]['final'][1] for h in (48, 49, 68, 69, 70)], [2400, 2300, 400, 300, 300], v)

    def test_relajacion_y_solo_ella(self):
        c = cierre(zone=26.0, inlet=25.0, supply=13.1, secondary_W=5e4)
        for v, x in (('R1', .25), ('R2', .25), ('R3', .25), ('R4', .5), ('R5', .5), ('R6', .5)):
            self.assertEqual(self.delta(v, c, c)[2:], [x, x], v)
            self.assertEqual(self.delta(v, cierre(rh_inlet=49.0))[2], .25, v)          # humedad no es relajacion
            self.assertEqual(self.delta(v, cierre(inlet=27.0))[2:], [-.5, -.5], v)
        propios = {k for x in U['variantes'].values() for k in x}
        self.assertEqual(propios, {'cond_salto', 'cond_objetivo', 'air_subir', 'water_subir'})

    def test_frontera_de_la_bomba_comun(self):
        self.assertEqual(U['rbc']['secundaria_diseno_W'], 118972.69276657389)
        self.assertEqual(U['rbc']['water_bomba_fraccion'] * U['rbc']['secundaria_diseno_W'], 71383.61565994433)
        for v in U['variantes']:
            p = rbc.RBC(U, v).p
            self.assertEqual((p['secundaria_diseno_W'], p['water_bomba_fraccion']), (118972.69276657389, 0.6))


class Causalidad(unittest.TestCase):
    DIAS = [A4(*SEIS), R('R4')]
    PERMITIDAS = {'zone', 'supply', 'inlet', 'cond_in', 'cond_out', 'rh_inlet', 'dew', 'outdoor', 'wetbulb', 'cpu', 'cpu_W',
                  'secondary_W', 'set_air', 'desfase_it', 'sup', 'intervenidos', 'propuesta', 'limitada', 'aplicada'}

    def espiar(self, **k):
        """Todo lo que recibe la politica en cada decision, y las decisiones."""
        entradas = []
        import politicas

        class Espia(politicas.Episodio):
            def decidir(self, cierres, consigna):
                entradas.append(json.dumps([cierres, consigna], sort_keys=True))
                return super().decidir(cierres, consigna)
        with unittest.mock.patch.object(politicas, 'Episodio', Espia):
            _, r = correr(self.DIAS, **k)
        return entradas, sin_latencia(r['decisiones']), r

    def test_la_vista_es_la_lista_cerrada_del_protocolo(self):
        entradas, _, r = self.espiar(fisica=variable)
        for e in entradas:
            for c in json.loads(e)[0]:
                self.assertEqual(set(c), self.PERMITIDAS)
        self.assertIn('rh_zone', r['cierres'][0])       # se audita, no se entrega

    def test_alterar_senales_prohibidas_no_cambia_entrada_ni_decision(self):
        class Otro(sim.Motor):
            def get_variable_value(self, st, h):
                name, key = self.handles[h - 1]
                if name == 'Zone Air Relative Humidity' or key in ('DataCenter Equipment_SCH', 'Charge_Set', 'Charge_Def_Set'):
                    return 77.0
                return super().get_variable_value(st, h)

            def get_meter_value(self, st, h):       # facility y agua; la CPU no se toca
                return super().get_meter_value(st, h) if self.handles[h - 1][1].startswith('ITE') else 9e9
        a, b = self.espiar(fisica=variable), self.espiar(fisica=variable, clase=Otro)
        self.assertEqual(a[:2], b[:2])
        self.assertNotEqual(a[2]['pasos'][5]['api'], b[2]['pasos'][5]['api'])

    def test_la_fecha_no_entra(self):
        u = earth(66, 3)
        self.assertEqual(self.espiar(fisica=variable, u=u)[:2], self.espiar(fisica=variable, u=u, dia_inicial=255)[:2])

    def test_alterar_lo_posterior_al_corte_no_cambia_lo_anterior(self):
        for corte in (24, 30, 49, 60):          # cierre de la hora `corte`: decide corte + 1
            def futuro(m, corte=corte):
                v = variable(m)
                if not m.warm and m.d * 24 + m.h + 1 > corte:
                    v.update(zone=28.9, inlet=27.4, rh_inlet=52.0, cond_out=45.0, wetbulb=29.0)
                return v
            u = earth(66, 3)
            otra = u[:corte + 1] + [0.05] * (71 - corte)
            a, b = self.espiar(fisica=variable, u=u), self.espiar(fisica=futuro, u=otra)
            self.assertEqual(a[0][:corte], b[0][:corte])            # decisiones de las horas 2 a corte + 1
            self.assertEqual(a[1][:corte], b[1][:corte])
            self.assertNotEqual(a[0][corte], b[0][corte])

    def test_el_controlador_no_puede_alterar_los_cierres(self):
        import politicas

        class Sucio(politicas.Episodio):
            def decidir(self, cierres, consigna):
                r = super().decidir(cierres, consigna)
                for c in cierres:
                    c['zone'] = -1
                    c['aplicada'][0] = -1
                return r
        limpio = correr(self.DIAS, fisica=variable)[1]
        with unittest.mock.patch.object(politicas, 'Episodio', Sucio):
            sucio = correr(self.DIAS, fisica=variable)[1]
        self.assertEqual(limpio['cierres'], sucio['cierres'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
