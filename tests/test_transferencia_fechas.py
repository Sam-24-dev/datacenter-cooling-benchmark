"""Fase de los avisos (A1), fecha del literal (A2), dias del episodio (A3) y huellas (B7)."""
import re
import unittest

import apoyo_transferencia as f8
import test_transferencia_caudal as c2
import test_transferencia_avisos as c3

setUpModule = f8.tres_ensayos


def agua(fecha):
    return c2.TORRE_CAUDAL.replace('03/08', fecha)


class PrevioEnC1(c3.Base):
    ANTES_C1 = (c3.UBICACION,)

    def test_1_antes_en_la_referencia_y_despues_en_el_ensayo(self):
        for n in ('T1', 'T2'):
            self.es(self.correr(n, avisos=[c3.UBICACION])[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_1_antes_en_los_dos(self):
        self.es(self.correr('T1', antes=[c3.UBICACION])[0], 'CONTROL_OK')
        self.es(self.correr('T2', antes=[c3.UBICACION])[0], 'ACEPTADO')


class PosteriorEnC1(c3.Base):
    AVISOS_C1 = (c3.UBICACION,)

    def test_1_despues_en_los_dos(self):
        self.es(self.correr('T1', avisos=[c3.UBICACION])[0], 'CONTROL_OK')
        self.es(self.correr('T2', avisos=[c3.UBICACION])[0], 'ACEPTADO')

    def test_1_despues_en_la_referencia_y_antes_en_el_ensayo(self):
        self.es(self.correr('T2', antes=[c3.UBICACION])[0], 'SIN_RESOLVER', 'aviso_nuevo')


class Literal(c3.Base):
    def test_2_fecha_del_texto_literal(self):
        for fecha, lectura, motivo in (('03/07', 'SIN_RESOLVER', 'aviso_relevante'),
                                       ('03/08', 'DESCARTADO', 'aviso_caudal'),
                                       ('03/09', 'DESCARTADO', 'aviso_caudal'),
                                       ('03/10', 'SIN_RESOLVER', 'aviso_relevante')):
            with self.subTest(fecha):
                self.es(self.correr(avisos=[agua(fecha)])[0], lectura, motivo)
        self.es(self.correr(avisos=[c3.AGUA])[0], 'SIN_RESOLVER', 'aviso_relevante')

    def test_3_recurrencia_literal(self):
        self.es(self.correr(avisos=[c3.AGUA_RECURRENTE])[0], 'SIN_RESOLVER', 'aviso_relevante')
        l, _ = self.correr(avisos=[agua('03/08'), c3.AGUA_RECURRENTE])
        self.es(l, 'DESCARTADO', 'aviso_caudal')
        self.assertEqual(list(l['dudas']), ['aviso_relevante'])

    def test_3_en_t1_nunca_descarta(self):
        for avisos in ([agua('03/08')], [c3.AGUA_RECURRENTE], [agua('03/08'), c3.AGUA_RECURRENTE]):
            self.assertEqual(self.correr('T1', avisos=avisos)[0]['lectura'], 'SIN_RESOLVER')

    def test_4_aproximacion_con_fecha_ajena_al_episodio(self):
        for n, fecha in (('T2', '03/10'), ('T1', '03/06')):
            self.es(self.correr(n, avisos=[c2.aproximacion(fecha)])[0], 'SIN_RESOLVER', 'torre_sin_situar')


class TorreAjena(c3.Base):
    AVISOS_C1 = (c2.aproximacion('03/07'),)

    def test_4_la_fecha_ajena_no_se_tapa_con_otra_del_episodio(self):
        for ajeno in (c2.aproximacion('03/10'),
                      re.sub(r' Occurrence info = .*', '', c2.aproximacion('03/07'))):       # sin fecha ni recurrencia
            l, _ = self.correr(avisos=[c2.aproximacion('03/07'), ajeno])
            self.es(l, 'SIN_RESOLVER', 'torre_sin_situar')


if __name__ == '__main__':
    unittest.main(verbosity=2)
