"""Replica de P_1, barrido de recuperacion, reactivacion, ventana invertida, rampa y envolvente."""
import unittest

from comun import U
import estados as es
import trayectoria as tr

FAN, COND, AIR, WATER = range(4)
EMERG = [2000.0, 5000.0, 10.0, 5.6]


def p1_de_la_planta(estado, accion, zona=23.0):
    """Lo que hace P_1, el programa de consignas de la planta, escrito aparte de trayectoria.py. El texto original del programa
    es de terceros: la comparacion contra el esta en tests/privadas."""
    if zona > 30:
        return list(EMERG)
    pasos, pisos, techos = (100, 100, 0.5, 0.5), (500, 300, 11, 5.6), (2000, 5000, 22, 10)
    salida = []
    for x, a, d, lo, hi in zip(estado, accion, pasos, pisos, techos):
        bajo, alto = max(x - d, lo), min(x + d, hi)
        salida.append((alto - bajo) * a + bajo)
    return salida


class Constante:
    def __init__(self, valor):
        self.valor = list(valor)

    def decidir(self, cierres, consigna):
        return list(self.valor), {}


def medida(zona=23.0):
    return dict(zone=zona, rh_zone=45.0, inlet=22.0, rh_inlet=44.0, dew=9.0, supply=11.0, cond_in=29.0,
                cond_out=37.0, secondary=1e7, zona_max=zona)


def correr(contrato, pasos, proteger=(), estado=None):
    """Lazo cerrado con la replica: devuelve [(aplicada, registro)]. `proteger` = pasos (1..) con zona > 30."""
    estado = list(estado or [900.0, 400.0, 11.0, 5.6])
    accion = contrato.accion_para(estado)
    out = []
    for i in range(1, pasos + 1):
        estado = p1_de_la_planta(estado, accion, 31.0 if i in proteger else 23.0)
        r = contrato.paso(estado, estado, medida())
        accion = r['accion']
        out.append((list(estado), r))
    return out


class Replica(unittest.TestCase):
    def test_tr_aplicar_igual_a_p1(self):
        for estado in ([900, 400, 11, 5.6], [2000, 5000, 10, 5.6], [0, 0, 10.7, 10], [1555.5, 437, 15.5, 7.1]):
            for x in (0.0, 0.25, 1.0):
                self.assertEqual(p1_de_la_planta(estado, [x] * 4),
                                 [tr.aplicar(j, estado[j], x) for j in range(4)], (estado, x))
        self.assertEqual(p1_de_la_planta([900, 400, 11, 5.6], [0.5] * 4, zona=30.01), EMERG)

    def test_desde_10_accion_cero_da_11_exactos(self):
        self.assertEqual(es.accion_recortada(AIR, 10.0, 11.0), 0.0)
        self.assertEqual(tr.aplicar(AIR, 10.0, 0.0), 11)
        self.assertEqual(es.accion_recortada(AIR, 10.5, 15.0), 0.0)     # ventana nula

    def test_ventana_invertida_o_nula_accion_cero(self):
        for j, s in ((FAN, 0.0), (FAN, 400.0), (COND, 0.0), (COND, 200.0), (AIR, 10.0)):
            self.assertEqual(es.accion_recortada(j, s, 1000.0), 0.0, (j, s))

    def test_accion_recortada_igual_a_la_del_controlador_anterior_dentro_de_la_ventana(self):
        for j, s, obj_ in ((FAN, 900.0, 950.0), (COND, 400.0, 381.3), (AIR, 11.25, 11.375), (WATER, 5.85, 5.975)):
            self.assertEqual(es.accion_recortada(j, s, obj_), tr.accion(j, s, obj_))
        self.assertEqual(es.accion_recortada(FAN, 900.0, 5000.0), 1.0)
        self.assertEqual(es.accion_recortada(FAN, 900.0, 0.0), 0.0)


class Barrido(unittest.TestCase):
    def test_todo_estado_alcanzable_tiene_accion_y_sale(self):
        """Caudales 0..2000 / 0..5000 (el leido puede ser menor que el pedido), suministro 10..22, agua 5.6..10."""
        rejillas = ([0, 1, 250, 399, 400, 500, 900, 1500, 1500.5, 1999.9, 2000],
                    [0, 1, 199, 200, 300, 400, 2400, 2401, 4999, 5000],
                    [10, 10.25, 10.5, 10.75, 11, 15.5, 22], [5.6, 5.9, 10])
        limites = ((500, 2000), (300, 5000), (11, 22), (5.6, 10))
        for j, rejilla in enumerate(rejillas):
            for s in rejilla:
                for objetivo in (limites[j][0], limites[j][1]):
                    x = es.accion_recortada(j, float(s), float(objetivo))
                    self.assertTrue(0 <= x <= 1)
                    estado = [900.0, 400.0, 11.0, 5.6]
                    estado[j] = float(s)
                    despues = p1_de_la_planta(estado, [x] * 4)[j]
                    self.assertTrue(limites[j][0] - 1e-9 <= despues <= limites[j][1] + 1e-9, (j, s, objetivo, despues))

    def test_recuperacion_suministro_1_caudal_5_condensacion_46(self):
        c = es.Contrato(U, Constante([900, 400, 11, 5.6]), T=4, horas=72)
        traza = correr(c, 72, proteger={5})
        self.assertEqual(traza[4][0], EMERG)
        self.assertEqual(traza[4][1]['sup'], 'PROTECCION')
        despues = [a for a, _ in traza[5:]]
        self.assertEqual(despues[0][AIR], 11.0)                                     # 1 subpaso
        self.assertEqual([a[FAN] for a in despues[:6]], [1900, 1800, 1700, 1600, 1500, 1500])   # 5
        self.assertEqual([a[COND] for a in despues].index(400.0), 45)               # 46
        self.assertEqual([a[COND] for a in despues[:3]], [4900, 4800, 4700])
        self.assertTrue(all(a[COND] == 400 for a in despues[45:]))
        self.assertTrue(all(a[WATER] == 5.6 for a in despues))
        self.assertEqual({r['sup'] for _, r in traza[5:50]}, {'RECUPERACION'})

    def test_canales_vuelven_en_la_decision_horaria_y_condensacion_al_llegar(self):
        c = es.Contrato(U, Constante([1000, 2400, 12, 6]), T=4, horas=72)
        # decisiones normales hasta la hora 3, proteccion en el primer paso de la hora 4 (paso 13)
        traza = correr(c, 60, proteger={13})
        ordinaria = traza[11][1]['consigna'][COND]
        tomados = [r['tomados'] for _, r in traza]
        self.assertEqual(tomados[12], [0, 1, 2, 3])
        # tras la proteccion: ventilador en 1500 en el paso 18, fin de la hora 5 = paso 20
        self.assertEqual([tomados[i] for i in (17, 18)], [[0, 1, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(tomados[19], [1])
        for _, r in traza[13:19]:
            self.assertEqual(r['consigna'][COND], ordinaria)
        llega = next(i for i, (a, _) in enumerate(traza) if i > 12 and abs(a[COND] - ordinaria) < 1e-9)
        self.assertEqual(tomados[llega], [])
        self.assertNotIn(1, tomados[llega])
        self.assertEqual(traza[-1][1]['sup'], 'NORMAL')

    def test_reactivacion_reinicia_y_conserva_la_ultima_ordinaria(self):
        c = es.Contrato(U, Constante([900, 400, 11, 5.6]), T=4, horas=72)
        traza = correr(c, 80, proteger={5, 21})
        self.assertEqual(traza[19][1]['tomados'], [1])            # ya habia devuelto fan, aire y agua
        self.assertEqual(traza[20][0], EMERG)
        self.assertEqual(traza[20][1]['tomados'], [0, 1, 2, 3])
        despues = [a[COND] for a, _ in traza[21:]]
        self.assertEqual(despues.index(400.0), 45)

    def test_estado_leido_menor_que_el_pedido(self):
        """Bomba apagada: lee 0, ventana invertida, accion 0; se da por llegada y vuelve."""
        c = es.Contrato(U, Constante([900, 400, 11, 5.6]), T=4, horas=72)
        r = c.paso(list(EMERG), list(EMERG), medida())
        self.assertEqual(r['sup'], 'PROTECCION')
        r = c.paso([1900, 4900, 11, 5.6], [1900, 0.0, 11, 5.6], medida())
        self.assertNotIn(1, r['tomados'])


INICIAL = [900.0, 400.0, 11.0, 5.6]


def calentar(proteger=(), pasos=288):
    """Calentamiento con la replica desde el arranque de la planta. Devuelve (contrato, estado final, accion, aplicadas)."""
    c = es.Contrato(U, Constante(INICIAL), T=4, horas=72)
    estado, accion, aplicadas = [500.0, 300.0, 11.0, 5.6], [0.0] * 4, []
    for i in range(1, pasos + 1):
        estado = p1_de_la_planta(estado, accion, 31.0 if i in proteger else 23.0)
        aplicadas.append(estado)
        accion = c.calentamiento(estado, estado, (i - 1) % 4 + 1)
    return c, estado, accion, aplicadas


def llego(estado):
    return all(abs(a - b) <= 1e-4 for a, b in zip(estado, INICIAL))


class Calentamiento(unittest.TestCase):
    def test_una_proteccion_en_cada_uno_de_los_288_pasos(self):
        llegan, en_1500 = [], []
        for paso in range(1, 289):
            c, estado, _, _ = calentar({paso})
            if llego(estado):
                llegan.append(paso)
            if estado == [1500.0, 400.0, 11.0, 5.6]:
                en_1500.append(paso)
        print(f'\nterminan en las iniciales: {len(llegan)}/288; terminan en 1500/400/11/5.6: {len(en_1500)}')
        self.assertEqual(en_1500, [])
        self.assertEqual(llegan, list(range(1, 243)))

    def test_varias_protecciones_y_ninguna(self):
        for proteger, bien in (((), True), ((1, 2, 3), True), ((5, 50, 200), True), ((10, 242), True),
                               ((5, 243), False), ((100, 288), False)):
            _, estado, _, aplicadas = calentar(set(proteger))
            self.assertEqual(llego(estado), bien, (proteger, estado))
            self.assertEqual(sum(a == EMERG for a in aplicadas), len(proteger), proteger)

    def test_tras_una_proteccion_se_ordenan_las_iniciales_con_toda_la_ventana(self):
        _, _, _, aplicadas = calentar({100})
        despues = aplicadas[100:]
        self.assertEqual(despues[0][AIR], 11.0)
        self.assertEqual([a[FAN] for a in despues[:12]], [1900, 1800, 1700, 1600, 1500, 1400, 1300, 1200, 1100,
                                                          1000, 900, 900])
        self.assertEqual([a[COND] for a in despues].index(400.0), 45)

    def test_el_periodo_real_empieza_en_normal_sin_canales_tomados(self):
        for proteger in ((), (100,), (280,)):
            c, estado, accion, _ = calentar(set(proteger))
            self.assertEqual((c.tomado, c.consigna), (set(), INICIAL), proteger)
            aplicada = p1_de_la_planta(estado, accion)
            r = c.paso(aplicada, aplicada, medida())
            self.assertEqual((r['sup'], r['tomados'], r['consigna']), ('NORMAL', [], INICIAL), proteger)


class Limites(unittest.TestCase):
    def test_rampa_y_envolvente(self):
        self.assertEqual(es.limitar([2000, 5000, 20, 12], [900, 400, 11, 5.6], U), [1000, 500, 11.5, 6.1])
        self.assertEqual(es.limitar([0, 0, 0, 0], [900, 300, 11, 5.6], U), [900, 300, 11, 5.6])
        self.assertEqual(es.limitar([1550, 2450, 15.7, 10.2], [1500, 2400, 15.5, 9.8], U), [1500, 2400, 15.5, 10])
        self.assertEqual(es.limitar([800, 250, 10.5, 5.1], [950, 350, 11.25, 6], U), [900, 300, 11, 5.6])

    def test_lazo_abierto_llega_por_la_rampa(self):
        c = es.Contrato(U, es.LazoAbierto(U, 'C2'), T=4, horas=72)
        traza = correr(c, 72 * 4)
        horas = [traza[4 * h + 3][0] for h in range(72)]
        self.assertEqual(horas[0], [900, 400, 11, 5.6])              # hora 1: las iniciales, sin hora nativa
        self.assertEqual([x[AIR] for x in horas[1:11]], [11.5, 12, 12.5, 13, 13.5, 14, 14.5, 15, 15.5, 15.5])
        for x, esperado in zip(horas[1:11], [6.1, 6.6, 7.1, 7.6, 8.1, 8.6, 9.1, 9.6, 10, 10]):
            self.assertAlmostEqual(x[WATER], esperado)
        self.assertEqual({(x[FAN], x[COND]) for x in horas}, {(900, 400)})
        self.assertEqual(len(c.decisiones), 71)                     # la hora 72 no decide otra


if __name__ == '__main__':
    unittest.main(verbosity=2)
