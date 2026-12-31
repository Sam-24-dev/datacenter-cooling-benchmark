"""control_c.py en el motor simulado: inicio, Earth y calendario, causalidad, proteccion y regresion."""
import unittest

from comun import G7, U, earth, obj
import control_c
import estados as es
import motor as sim
import rbc

SENALES = obj(G7 / 'signals.json')
INICIAL = [900.0, 400.0, 11.0, 5.6]
U66 = earth(66)


def correr(u=U66, controlador=None, fisica=sim.fisica_fija, T=4, dias=3, dia_inicial=66, **kw):
    contrato = es.Contrato(U, controlador or rbc.RBC(U), T=T, horas=24 * dias)
    m = sim.Motor(T, dias=dias, dia_inicial=dia_inicial, fisica=fisica, **{k: kw[k] for k in kw if k == 'malo'})
    ctl = control_c.Controlador(m, contrato, u, SENALES, dia_inicial)
    m.correr(ctl, **{k: kw[k] for k in kw if k != 'malo'})
    return m, ctl.registro()


def termica(m):
    """Zona, IT y condensador responden a la carga aplicada en el paso."""
    v = sim.fisica_fija(m)
    v.update(zone=17.0 + 16 * m.carga, inlet=18.0 + 12 * m.carga, cond_out=29.0 + 14 * m.carga)
    return v


def sin_latencia(registro):
    return dict(registro, decisiones=[{k: v for k, v in d.items() if k != 'latencia_ms'}
                                      for d in registro['decisiones']])


class Inicio(unittest.TestCase):
    def test_calentamiento_llega_a_las_iniciales_antes_del_primer_paso_real(self):
        m, r = correr()
        self.assertEqual(r['pasos'][0]['aplicadas'], INICIAL)
        self.assertEqual(r['estado_inicial'], INICIAL)
        self.assertEqual(r['tomados_iniciales'], [])
        self.assertTrue(r['warmup'] and all(x == U66[0] for x in r['warmup']))
        self.assertEqual([p['aplicadas'] for p in r['pasos'][:4]], [INICIAL] * 4)      # hora 1 retenida, no nativa
        self.assertEqual(len(r['pasos']), 288)


def caliente_en_el_calentamiento(*llamadas):
    """Zona 31 en esos pasos (1..) del calentamiento; P_1 la ve en el paso siguiente."""
    cuenta = [0]

    def fisica(m):
        v = sim.fisica_fija(m)
        if m.warm:
            cuenta[0] += 1
            if cuenta[0] in llamadas:
                v['zone'] = 31.0
        return v

    return fisica


class CalentamientoConProteccion(unittest.TestCase):
    def test_llega_a_las_iniciales_y_empieza_en_normal(self):
        _, r = correr(fisica=caliente_en_el_calentamiento(10))
        self.assertEqual((r['estado_inicial'], r['tomados_iniciales']), (INICIAL, []))
        self.assertEqual((r['pasos'][0]['sup'], r['pasos'][0]['tomados'], r['pasos'][0]['aplicadas']),
                         ('NORMAL', [], INICIAL))

    def test_registra_zona_maxima_y_proteccion_de_cada_paso(self):
        _, r = correr(fisica=caliente_en_el_calentamiento(10, 60))
        filas = r['calentamiento']
        self.assertEqual(len(filas), len(r['warmup']))
        self.assertEqual([i + 1 for i, f in enumerate(filas) if f['proteccion']], [11, 61])
        self.assertEqual(max(f['zona_max'] for f in filas), 31.0)
        self.assertEqual(filas[9]['zona_max'], 31.0)
        self.assertEqual({f['zona_max'] for i, f in enumerate(filas) if i not in (9, 59)}, {23.0})

    def test_cada_ensayo_usa_sus_consignas(self):
        meta = lambda n: control_c.controlador('lazo_abierto', U, n).meta
        self.assertEqual(meta('C1'), [900, 400, 15.5, 8.0])
        self.assertEqual(meta('C2'), [900, 400, 15.5, 10])
        self.assertIsInstance(control_c.controlador('rbc', U, 'C3'), rbc.RBC)


class Earth(unittest.TestCase):
    def test_fronteras_de_dia_y_ultima_hora(self):
        _, r = correr()
        escrito = {(H, k): v for H, k, v in r['earth']}
        self.assertEqual(len(r['earth']), 288)
        for H in (23, 24, 25, 48, 49):
            self.assertEqual([escrito[H, k] for k in (1, 2, 3)], [U66[H - 1]] * 3, H)
            self.assertEqual(escrito[H, 4], U66[H], H)                  # u[h+1] en el 4.o subpaso
        self.assertEqual([escrito[72, k] for k in (1, 2, 3, 4)], [U66[71]] * 4)
        self.assertEqual([(p['dia'], p['h'], p['k']) for p in r['pasos'][94:98]],
                         [(1, 24, 3), (1, 24, 4), (2, 1, 1), (2, 1, 2)])

    def test_paso_omitido_duplicado_o_dia_equivocado_se_rechaza(self):
        with self.assertRaises(ValueError):
            correr(omitir=(5, 2))
        with self.assertRaises(ValueError):
            correr(duplicar=(5, 2))
        contrato = es.Contrato(U, rbc.RBC(U), T=4, horas=72)
        m = sim.Motor(4, dias=3, dia_inicial=67)
        with self.assertRaisesRegex(ValueError, 'secuencia'):
            m.correr(control_c.Controlador(m, contrato, U66, SENALES, 66))

    def test_handle_invalido(self):
        with self.assertRaises(ValueError):
            correr(malo='ITE_Set')


class Causalidad(unittest.TestCase):
    def test_cambiar_el_futuro_de_earth_no_altera_decisiones_previas(self):
        X = 40
        otro = U66[:X - 1] + [0.05] * (72 - X + 1)
        a, b = correr(fisica=termica)[1], correr(u=otro, fisica=termica)[1]
        previas = lambda r: [(d['hora'], d['final']) for d in r['decisiones'] if d['hora'] <= X]
        self.assertEqual(previas(a), previas(b))
        self.assertEqual([p['aplicadas'] for p in a['pasos'][:4 * (X - 1)]],
                         [p['aplicadas'] for p in b['pasos'][:4 * (X - 1)]])
        self.assertNotEqual([d['final'] for d in a['decisiones']], [d['final'] for d in b['decisiones']])

    def test_el_controlador_no_recibe_earth_ni_ite(self):
        vistos = set()

        class Espia(rbc.RBC):
            def decidir(self, cierres, consigna):
                vistos.update(k for c in cierres for k in c)
                return super().decidir(cierres, consigna)

        correr(controlador=Espia(U))
        self.assertIn('cpu', vistos)
        self.assertEqual(vistos & {'util', 'ite_set', 'earth', 'ite'}, set())

    def test_repetibilidad_exacta(self):
        self.assertEqual(sin_latencia(correr(fisica=termica)[1]), sin_latencia(correr(fisica=termica)[1]))


class Proteccion(unittest.TestCase):
    def test_no_aborta_se_registra_y_recupera(self):
        def caliente(m):
            v = sim.fisica_fija(m)
            if not m.warm and m.d == 1 and (m.h, m.k) == (2, 1):
                v['zone'] = 31.0
            return v

        _, r = correr(controlador=es.LazoAbierto(U, 'C1'), fisica=caliente)
        estados = [p['sup'] for p in r['pasos']]
        i = 24 * 4 + 2 * 4 + 1               # indice del paso siguiente: P_1 ve la zona del anterior
        self.assertEqual(estados[i], 'PROTECCION')
        self.assertEqual(r['pasos'][i]['aplicadas'], [2000.0, 5000.0, 10.0, 5.6])
        self.assertEqual(estados.count('PROTECCION'), 1)
        self.assertEqual(estados[i + 1], 'RECUPERACION')
        self.assertEqual(estados[-1], 'NORMAL')
        self.assertEqual(r['pasos'][i + 46]['aplicadas'][1], 400.0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
