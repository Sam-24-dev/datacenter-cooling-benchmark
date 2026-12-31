"""Cada regla del RBC v1, conflictos, prioridad, memoria de dos cierres, rampa, limites y repetibilidad."""
import unittest

from comun import U
import estados as es
import rbc

BASE = [1200, 1000, 13.0, 7.0]                     # ventilador, condensacion, suministro, agua


def cierre(**cambios):
    """Cierre sin ninguna regla activa: salto 8, zona 25, IT 26 (<26.5 y no < 25.5), suministro 0.25 sobre consigna."""
    c = dict(zone=25.0, inlet=25.8, rh_inlet=40.0, dew=9.0, supply=13.25, set_air=13.0, cond_in=29.0, cond_out=37.0,
             secondary_W=100000.0, rh_zone=45.0, zona_max=25.0)
    c.update(cambios)
    return c


def delta(*cierres, consigna=BASE):
    propuesta, info = rbc.RBC(U).decidir(list(cierres), list(consigna))
    return [round(p - c, 6) for p, c in zip(propuesta, consigna)], info['seguridad']


class Reglas(unittest.TestCase):
    def test_sin_reglas_activas_no_cambia(self):
        self.assertEqual(delta(cierre(), cierre()), ([0, 0, 0, 0], False))

    def test_1_seguridad_por_cada_disparador(self):
        for c in (cierre(zone=28.5), cierre(inlet=26.5)):
            self.assertEqual(delta(c), ([100, 0, -0.5, -0.5], True), c)
        # zona + subida de la ultima hora >= 29
        self.assertEqual(delta(cierre(zone=26.0), cierre(zone=27.5))[1], True)
        self.assertEqual(delta(cierre(zone=27.0), cierre(zone=27.5))[1], False)
        self.assertEqual(delta(cierre(zone=29.5), cierre(zone=28.4))[1], False)    # bajada: max(0, subida)
        self.assertEqual(delta(cierre(zone=28.49, inlet=26.49))[1], False)        # sin cierre previo no hay subida

    def test_1_bloquea_toda_relajacion(self):
        frio = dict(cond_in=29.0, cond_out=34.0)                   # salto 5: pediria bajar condensacion
        c = cierre(inlet=27.0, zone=23.0, rh_inlet=60.0, supply=13.0, secondary_W=1000.0, **frio)
        self.assertEqual(delta(c, c), ([100, 0, -0.5, -0.5], True))
        self.assertEqual(delta(cierre(inlet=27.0, cond_out=40.0))[0], [100, 50, -0.5, -0.5])   # subir si

    def test_2_humedad(self):
        h = cierre(rh_inlet=49.0, zone=26.0, inlet=25.8)
        self.assertEqual(delta(h)[0], [0, 0, 0.25, 0])
        self.assertEqual(delta(cierre(rh_inlet=49.0, zone=27.0))[0], [0, 0, 0, 0])      # zona < 27
        self.assertEqual(delta(cierre(rh_inlet=49.0, inlet=26.0))[0], [0, 0, 0, 0])     # IT < 26
        self.assertEqual(delta(cierre(rh_inlet=48.9))[0], [0, 0, 0, 0])
        relaja = cierre(rh_inlet=49.0, supply=13.0, secondary_W=1000.0)                  # pediria subir el agua
        self.assertEqual(delta(relaja, relaja)[0][3], 0)
        caliente = cierre(rh_inlet=49.0, supply=13.5)                                    # enfriar el agua si
        self.assertEqual(delta(caliente)[0][3], -0.5)

    def test_3_ventilador(self):
        self.assertEqual(delta(cierre(zone=27.01, inlet=25.0))[0][0], 100)
        self.assertEqual(delta(cierre(zone=27.0, inlet=25.0))[0][0], 0)
        f = cierre(zone=23.9)
        self.assertEqual(delta(f)[0][0], 0)                                       # un solo cierre
        self.assertEqual(delta(cierre(), f)[0][0], 0)
        self.assertEqual(delta(f, cierre())[0][0], 0)
        self.assertEqual(delta(f, f)[0][0], -50)

    def test_4_suministro_dos_cierres(self):
        ok = cierre(zone=26.9, inlet=25.4)
        self.assertEqual(delta(ok, ok)[0][2], 0.25)
        for par in ((ok,), (cierre(), ok), (ok, cierre()), (ok, cierre(zone=27.0, inlet=25.4))):
            self.assertEqual(delta(*par)[0][2], 0, par)

    def test_5_agua(self):
        self.assertEqual(delta(cierre(supply=13.31))[0][3], -0.5)
        self.assertEqual(delta(cierre(supply=13.3))[0][3], 0)
        ok = cierre(supply=13.1, secondary_W=0.59 * 118972.69276657389)
        self.assertEqual(delta(ok, ok)[0][3], 0.25)
        caro = cierre(supply=13.1, secondary_W=0.60 * 118972.69276657389)
        lejos = cierre(supply=12.8)                                      # 0.2 por debajo: no esta "a menos de 0.2"
        for par in ((ok,), (caro, ok), (ok, caro), (cierre(), ok), (lejos, ok)):
            self.assertEqual(delta(*par)[0][3], 0, par)

    def test_6_condensacion(self):
        for salto, d in ((8.51, 50), (8.5, 0), (8.0, 0), (7.5, 0), (7.49, -50), (0.0, -50)):
            self.assertEqual(delta(cierre(cond_in=29.0, cond_out=29.0 + salto))[0][1], d, salto)

    def test_un_cambio_por_canal(self):
        """Zona 29, humedad y suministro lejos disparan varias reglas: un solo paso por canal."""
        c = cierre(zone=29.0, rh_inlet=60.0, supply=20.0)
        self.assertEqual(delta(c, c)[0], [100, 0, -0.5, -0.5])

    def test_solo_usa_cierres_medidos(self):
        a, b = cierre(zone=23.0), cierre(zone=23.0, cpu_J=1.0)
        self.assertEqual(delta(a, a), delta(b, b))

    def test_repetible_y_sin_estado(self):
        historia = [cierre(zone=z, inlet=i) for z, i in ((23, 24), (23.5, 25), (28.6, 26), (27.2, 25), (23, 24), (23, 24))]
        r = rbc.RBC(U)
        a = [r.decidir(historia[:n], BASE) for n in range(1, 7)]
        b = [rbc.RBC(U).decidir(historia[:n], BASE) for n in range(1, 7)]
        self.assertEqual(a, b)
        self.assertEqual(a, [r.decidir(historia[:n], BASE) for n in range(1, 7)])

    def test_rampa_y_envolvente_sobre_la_propuesta(self):
        topes = [1500, 300, 11.0, 5.6]
        c = cierre(zone=29.0, set_air=11.0, supply=11.0, cond_out=29.0)
        propuesta, _ = rbc.RBC(U).decidir([c], topes)
        self.assertEqual(es.limitar(propuesta, topes, U), topes)


if __name__ == '__main__':
    unittest.main(verbosity=2)
