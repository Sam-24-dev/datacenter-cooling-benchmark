"""Ventanas, mascaras, descartes, cuotas y soporte, con tablas sinteticas."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from comun import G7
import estados as es
import muestras as mu
import plan_acciones as pa

W = 15000013.354752


def episodio(nombre='D057_SGP', dias=3, dia_inicial=57, consigna=lambda h: [900, 400, 15.5, 8], cpu=lambda h: 0.5,
             causas=None, termicas=None):
    """(medicion, lectura) con lo justo: cada hora lleva su numero en todas las senales para rastrear fugas."""
    causas, filas = causas or {}, []
    for h in range(1, 24 * dias + 1):
        suyas = causas.get(h, [])
        tomada = bool(set(suyas) & {'proteccion', 'recuperacion', 'intervencion'})
        c = {k: 1000.0 * dia_inicial + h for k in es.PERMITIDAS}
        c.update(cpu_W=cpu(h) * W, sup=['PROTECCION' if tomada else 'NORMAL'] * 4, intervenidos=[0, 1, 2, 3] if tomada else [],
                 limitada=list(consigna(h)), propuesta=list(consigna(h)), aplicada=list(consigna(h)))
        filas.append(dict(hora=h, politica='aleatorio_4h' if h > 24 else 'prefijo', cierre=c, torre=[],
                          respuesta=dict(it=[-float(h)] * 4), causas=sorted(suyas), termicas=(termicas or {}).get(h, [])))
    m = dict(episodio=nombre, clima=nombre[-3:], dia_inicial=dia_inicial, dias=dias, huella='h-' + nombre, horas=filas)
    return m, dict(episodio=nombre, lectura='VALIDO')


def destinos(r):
    return {x['hora_decision']: x['destino'] for x in r['exposiciones']}


class Ventanas(unittest.TestCase):
    def test_entrada_hasta_h_y_respuesta_de_la_siguiente(self):
        e = episodio(consigna=lambda h: [900 + h, 400, 15.5, 8])
        r = mu.construir([e])
        self.assertEqual([x['hora_decision'] for x in r['muestras']], list(range(24, 72)))
        for x in r['muestras']:
            h, y = x['hora_decision'], mu.entrada_de(e[0], x)
            self.assertEqual((x['hora_respuesta'], x['respuesta']['it']), (h + 1, [-float(h + 1)] * 4))
            self.assertEqual([p['cierre']['zone'] - 57000 for p in y['historial']], list(range(h - 23, h + 1)))
            self.assertEqual(y['candidata'], [900 + h + 1, 400, 15.5, 8])
            self.assertEqual(set(y), {'historial', 'candidata'})
            for p in y['historial']:
                self.assertEqual(set(p['cierre']), set(es.PERMITIDAS))

    def test_lo_posterior_al_cierre_no_cambia_la_entrada(self):
        m, l = episodio()
        x = next(x for x in mu.construir([(m, l)])['muestras'] if x['hora_decision'] == 40)
        antes = json.dumps(mu.entrada_de(m, x))
        otro = copy.deepcopy(m)
        for f in otro['horas'][40:]:
            f['cierre'].update(zone=-1.0, cpu_W=0.9 * W, sup=['PROTECCION'] * 4)
            f['respuesta'], f['causas'] = {}, ['simhvac']
        self.assertEqual(json.dumps(mu.entrada_de(otro, x)), antes)

    def test_nunca_cruza_episodios(self):
        a, b = episodio(), episodio('D077_SGP', dia_inicial=77)
        r = mu.construir([a, b])
        self.assertEqual(len(r['muestras']), 96)
        for x in r['muestras']:
            m = a[0] if x['episodio'] == 'D057_SGP' else b[0]
            y = mu.entrada_de(m, x)
            self.assertEqual({p['cierre']['zone'] // 1000 for p in y['historial']}, {m['dia_inicial']})
            with self.assertRaises(ValueError):
                mu.entrada_de(b[0] if m is a[0] else a[0], x)
        with self.assertRaises(ValueError):
            mu.construir([a, a])

    def test_particion_y_lectura(self):
        for dia in (5, 9):          # prueba y validacion
            with self.assertRaises(ValueError):
                mu.construir([episodio(f'D{dia:03d}_SGP', dia_inicial=dia)])
        m, l = episodio()
        for mala in ('NO_VALIDO', 'SIN_RESOLVER'):
            with self.assertRaises(ValueError):
                mu.construir([(m, dict(l, lectura=mala))])

    def test_exclusion_conocida_al_cierre_se_enmascara(self):
        e = episodio(causas={40: ['intervencion', 'proteccion']})
        r = mu.construir([e])
        d = destinos(r)
        self.assertEqual({h for h, x in d.items() if x != 'muestra'}, {39})       # solo se pierde como respuesta
        x = next(x for x in r['muestras'] if x['hora_decision'] == 45)
        h = mu.entrada_de(e[0], x)['historial']
        self.assertEqual([i for i, p in enumerate(h) if p['mascara']], [40 - 22])         # la posicion se conserva
        self.assertIsNone(h[18]['cierre'])
        self.assertEqual((len(h), x['horas_enmascaradas']), (24, 1))
        self.assertIsNone(next(x for x in r['muestras'] if x['hora_decision'] == 40)['cambios'])

    def test_exclusion_conocida_despues_descarta_la_ventana(self):
        for causa in ('simhvac', 'simhvac_siguiente', 'dominio:EIRFT.x', 'dominio_desconocido'):
            r = mu.construir([episodio(causas={40: [causa]})])
            d = destinos(r)
            self.assertEqual({h for h, x in d.items() if x == 'respuesta_excluida'}, {39})
            self.assertEqual({h for h, x in d.items() if x == 'ventana_perdida'}, set(range(40, 64)))
            self.assertEqual(next(x for x in r['exposiciones'] if x['hora_decision'] == 50)['motivos_de_la_ventana'], [causa])
        r = mu.construir([episodio(causas={10: ['simhvac']})])      # tambien en el prefijo
        self.assertEqual({h for h, x in destinos(r).items() if x == 'ventana_perdida'}, set(range(24, 34)))
        r = mu.construir([episodio(causas={40: ['intervencion', 'simhvac']})])      # las dos cosas: manda descartar
        self.assertEqual(destinos(r)[45], 'ventana_perdida')

    def test_infraccion_termica_sola_se_conserva(self):
        r = mu.construir([episodio(termicas={40: ['it']})])
        self.assertEqual(len(r['muestras']), 48)
        self.assertEqual([x['hora_respuesta'] for x in r['muestras'] if x['termicas']], [40])


class Cobertura(unittest.TestCase):
    def test_niveles_y_bandas_en_sus_bordes(self):
        self.assertEqual([mu.nivel(x * W) for x in (0, .39999, .57001, 1)], [0, 0, 2, 2])
        self.assertEqual([mu.nivel(.40 * W), mu.nivel(.56999 * W), mu.nivel(.57 * W)], [1, 1, 2])
        self.assertEqual(mu.bandas([900, 500, 14, 10]), [0, 1, 2, 2])
        self.assertEqual(mu.bandas([1500, 2400, 15.5, 5.6]), [2, 2, 2, 0])
        self.assertEqual(mu.cambios([900, 400, 11, 8], [900.00009, 400.0002, 11 - 2e-7, 8 + 9e-8]), [0, 1, -1, 0])

    def muestra(self, clima='SGP', dia=1, nivel=0, b=(0, 0, 0, 0), cambios=(1, -1, 0, 0), e300=False):
        return dict(destino='muestra', auditoria=dict(clima=clima, dia_de_origen=dia), nivel=nivel, bandas=list(b),
                    cambios=list(cambios) if cambios else None, extremo_300=e300)

    def test_cuotas_justas_y_por_debajo(self):
        def cumple(n, dias):
            x = [self.muestra(c, i % dias, e300=i < 12) for c in pa.CLIMAS for i in range(n)]
            return mu.cobertura(x)
        c = cumple(24, 3)
        celda = lambda c, clima: next(f for f in c['celdas'] if (f['clima'], f['canal'], f['banda'], f['nivel'])
                                      == (clima, 'fan', 0, 0))
        self.assertEqual((celda(c, 'SGP')['horas'], celda(c, 'SGP')['dias'], celda(c, 'SGP')['cumple']), (24, 3, True))
        self.assertNotIn(('fan', 0, 0), c['mascaras']['celdas'])
        self.assertNotIn(('fan', 1, 0), c['mascaras']['sentidos'])
        self.assertIn(('fan', -1, 0), c['mascaras']['sentidos'])
        self.assertNotIn((0,), c['mascaras']['extremo_300'])
        self.assertEqual(len(c['celdas']), 72)
        for n, dias in ((23, 3), (24, 2)):
            self.assertIn(('fan', 0, 0), cumple(n, dias)['mascaras']['celdas'])
        self.assertIn(('fan', 1, 0), cumple(11, 3)['mascaras']['sentidos'])
        self.assertIn((0,), cumple(11, 3)['mascaras']['extremo_300'])

    def test_un_clima_deficitario_enmascara_los_dos(self):
        x = [self.muestra('SGP', i % 3, e300=True) for i in range(30)] + [self.muestra('GYE', i % 3) for i in range(5)]
        m = mu.cobertura(x)['mascaras']
        self.assertIn(('fan', 0, 0), m['celdas'])
        self.assertIn(('fan', 1, 0), m['sentidos'])
        self.assertIn((0,), m['extremo_300'])

    def test_soporte_conjunto_de_los_dos_climas_con_dias_de_origen(self):
        s = lambda *x: mu.cobertura([self.muestra(*y) for y in x])['soporte']
        self.assertEqual(s(('SGP', 1), ('SGP', 1), ('SGP', 1), ('GYE', 2), ('GYE', 2)), [(0, 0, 0, 0, 0)])
        self.assertEqual(s(*[('SGP', 1)] * 3, *[('GYE', 1)] * 3), [])       # el mismo dia en los dos climas es uno
        self.assertEqual(s(('SGP', 1), ('SGP', 1), ('GYE', 2), ('GYE', 2)), [])

    def test_solo_cuentan_muestras_utilizables(self):
        with self.assertRaises(ValueError):
            mu.cobertura([dict(self.muestra(), destino='ventana_perdida')])
        r = mu.construir([episodio(causas={40: ['simhvac']})])
        c = mu.cobertura(r['muestras'])
        self.assertEqual(sum(f['horas'] for f in c['celdas'] if f['canal'] == 'fan'), 48 - 25)

    def test_cambio_solo_entre_horas_normales_consecutivas(self):
        sube = lambda h: [900 + 5 * h, 400, 15.5, 8]
        c = mu.cobertura(mu.construir([episodio(consigna=sube, causas={40: ['intervencion']})])['muestras'])
        n = sum(f['cambios'] for f in c['sentidos'] if (f['clima'], f['canal'], f['signo']) == ('SGP', 'fan', 1))
        self.assertEqual(n, 46)          # 48 menos el que llega a la hora 40 y el que sale de ella

    def test_dia_de_origen_del_mapa(self):
        m = pa.mapa()
        x = mu.construir([episodio('D157_SGP', dia_inicial=157)])['muestras'][0]
        self.assertEqual(x['auditoria']['dia_de_origen'], m[156 * 24 + 24][0] // 24)

    def test_elegible(self):
        a = [self.muestra(c, i % 3, cambios=(1, -1, 0, 0), e300=c == 'SGP') for c in pa.CLIMAS for i in range(24)]
        c = json.loads(json.dumps(mu.cobertura(a)))       # como quedaria en disco
        p, q = [1000, 450, 12, 6], [950, 480, 12, 6]
        self.assertTrue(mu.elegible(c, p, q, 0))
        self.assertFalse(mu.elegible(c, p, q, 1))                       # sin soporte en ese nivel
        self.assertFalse(mu.elegible(c, [1000, 600, 12, 6], q, 0))      # banda sin soporte
        self.assertFalse(mu.elegible(c, p, [1050, 480, 12, 6], 0))      # bajada de aire sin cuota
        self.assertFalse(mu.elegible(c, [1000, 300, 12, 6], q, 0))      # 300 falta en Guayaquil

    def test_publicacion_con_motivos(self):
        r = mu.construir([episodio(causas={40: ['intervencion', 'proteccion'], 50: ['simhvac']}, termicas={40: ['zona']})])
        filas = [f for f in mu.publicacion(r['exposiciones']) if f['canal'] == 'cond']
        self.assertEqual(sum(f['exposiciones'] for f in filas), 48)
        self.assertEqual(sum(f['intervenciones'] for f in filas), 1)
        self.assertEqual(sum(f['infracciones_termicas'] for f in filas), 1)
        self.assertEqual(sum(f.get('motivo:simhvac', 0) for f in filas), 1)
        self.assertEqual(sum(f['muestra'] + f.get('ventana_perdida', 0) + f.get('respuesta_excluida', 0) for f in filas), 48)


class Aislamiento(unittest.TestCase):
    def test_la_utilizacion_no_se_lee(self):
        texto = (G7 / 'muestras.py').read_text(encoding='utf8')
        for prohibido in ('auditoria_utilizacion', 'earth.json', 'Earth_hourly'):
            self.assertNotIn(prohibido, texto)
        with tempfile.TemporaryDirectory(prefix='g7-f9-') as d:
            d = Path(d)
            m, l = episodio()
            (d / 'medicion.json').write_text(json.dumps(m))
            (d / 'lectura.json').write_text(json.dumps(l))
            (d / 'auditoria_utilizacion.json').mkdir()        # si la abriera, fallaria
            r = subprocess.run([sys.executable, '-I', '-B', str(G7 / 'muestras.py'), str(d / 'x.json'),
                                str(d / 'medicion.json')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(json.loads((d / 'x.json').read_text())['muestras']), 48)


if __name__ == '__main__':
    unittest.main(verbosity=2)
