"""Plan congelado, cuotas, rampas, extremos, regeneracion y particion por identificadores."""
import hashlib
import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from comun import G7, U, obj
import estados as es
import plan_acciones as pa

CORTES = [(900, 1100, 1300, 1500), (300, 500, 1200, 2400), (11, 12.5, 14, 15.5), (5.6, 7, 8.5, 10)]
# seccion 5, escrita aqui aparte: primeros dias de cada bloque y de su copia
PRUEBA = '5/183 21/199 37/215 53/231 73/251 105/293 109/297 113/301 149/337 173/361'
VALIDACION = '9/187 13/191 25/203 45/223 93/281 117/305 121/309 133/321 141/329 153/341'
CALIBRACION_Y_PILOTOS = ((1, 3), (66, 3), (129, 3), (157, 3))


def plan():
    return obj(pa.PLAN)


def en_banda(j, x):
    a, b, c, d = CORTES[j]
    return 0 if a <= x < b else 1 if b <= x < c else 2 if c <= x <= d else None


class Plan(unittest.TestCase):
    def test_cuotas_estratos_y_extremos(self):
        p = plan()
        self.assertTrue(pa.comprobar(p))
        dias = p['dias']
        tipos = [d['tipo'] for d in dias]
        self.assertEqual([tipos.count(t) for t in ('rbc', 'aleatorio_4h', 'aleatorio_24h')], [48, 60, 59])
        for v in range(1, 7):
            self.assertEqual(sum(d.get('variante') == f'R{v}' for d in dias), 8)
        for tipo, cuentas in (('aleatorio_4h', [[120] * 3] * 4), ('aleatorio_24h', [[20, 20, 19]] * 4)):
            filas = [o for d in dias if d['tipo'] == tipo for o in d['objetivos']]
            self.assertEqual([[sum(en_banda(j, o[j]) == b for o in filas) for b in range(3)] for j in range(4)], cuentas)
        largos = [d['objetivos'][0][1] for d in dias if d['tipo'] == 'aleatorio_24h']
        self.assertEqual((largos.count(300), largos.count(2400)), (10, 10))

    def test_calendario_168_y_4008(self):
        p = plan()
        self.assertEqual(len(p['dias']), 167)
        self.assertEqual(sum(24 * n for _, n in pa.TRAMOS), 4608)
        self.assertEqual(sum(24 * (n - 1) for _, n in pa.TRAMOS), 4008)
        self.assertEqual([d['dia_del_anio'] for d in p['dias']], sorted({d['dia_del_anio'] for d in p['dias']}))

    def test_orden_de_ejecucion(self):
        e = plan()['episodios']
        self.assertEqual(len(e), 50)
        self.assertEqual([x['nombre'] for x in e[:6]],
                         ['D001_SGP', 'D001_GYE', 'D057_SGP', 'D057_GYE', 'D017_SGP', 'D017_GYE'])
        resto = [x['dia_inicial'] for x in e[4::2]]
        self.assertEqual(resto, sorted(resto))
        self.assertEqual({x['clima'] for x in e[::2]}, {'SGP'})
        for i in range(0, 50, 2):       # plan comun a los dos climas
            a, b = (pa.ensayo_de(plan(), x['nombre']) for x in e[i:i + 2])
            self.assertEqual((a['politica'], a['dias']), (b['politica'], b['dias']))
            self.assertEqual(len(a['politica']), a['dias'] - 1)

    def test_rampas_y_envolvente_de_la_trayectoria_ordenada(self):
        """Lo que se ordenaria de verdad, con la rampa: los dias RBC se dejan quietos porque dependen de lo medido."""
        import politicas
        alcanzados = {300: 0, 2400: 0}
        for d0, n in pa.TRAMOS:
            dias = pa.politica(plan(), d0)
            pol, x, antes = politicas.Episodio(U, dias), es.por_canal(U['inicial']), None
            for h in range(2, 24 * n + 1):
                previo = list(x)
                if h > 24 and dias[(h - 1) // 24 - 1]['tipo'] == 'rbc':
                    continue
                x = es.limitar(pol.decidir([None] * (h - 1), x)[0], x, U)
                for a, b, paso, c in zip(x, previo, (100, 100, .5, .5), CORTES):
                    self.assertLessEqual(abs(a - b), paso + 1e-9)
                    self.assertTrue(c[0] <= a <= c[3])
                if h % 24 == 0 and h > 24 and dias[h // 24 - 2]['tipo'] == 'aleatorio_24h':
                    pedido = dias[h // 24 - 2]['objetivos'][0][1]
                    if pedido in alcanzados:
                        alcanzados[pedido] += x[1] == pedido
        self.assertGreater(alcanzados[300], 0)       # pedir un extremo no es alcanzarlo; el recuento va al informe
        print('extremos alcanzados al final del dia, de 10 pedidos:', alcanzados)

    def test_un_plan_tocado_no_pasa(self):
        for cambio in (lambda p: p['dias'][0].update(p['dias'][1]), lambda p: p['dias'].pop(),
                       lambda p: p['generador'].update(semilla=1), lambda p: p['episodios'].reverse(),
                       lambda p: next(d for d in p['dias'] if d['tipo'] == 'rbc').update(variante='R9'),
                       lambda p: next(d for d in p['dias'] if d['tipo'] == 'aleatorio_24h'
                                      and d['objetivos'][0][1] == 2400)['objetivos'][0].__setitem__(1, 2399.0),
                       lambda p: next(d for d in p['dias'] if d['tipo'] == 'aleatorio_4h')['objetivos'][0]
                       .__setitem__(0, 1600.0)):
            p = plan()
            cambio(p)
            with self.assertRaises(ValueError):
                pa.comprobar(p)

    def test_bandas_incluyen_el_piso_y_la_ultima_el_techo(self):
        for j, (canal, c) in enumerate(zip(pa.CANALES, CORTES)):
            self.assertEqual([pa.banda(canal, x) for x in c], [0, 1, 2, 2])
            self.assertEqual((pa.banda(canal, c[0] - 1e-9), pa.banda(canal, c[3] + 1e-9)), (None, None))


class Congelado(unittest.TestCase):
    def test_huella_declarada_y_forma_canonica(self):
        data = pa.PLAN.read_bytes()
        declarada = (pa.PLAN.with_suffix('.sha256')).read_text().split()[0]
        self.assertEqual(hashlib.sha256(data).hexdigest(), declarada)
        self.assertEqual(pa.texto(json.loads(data)), data)
        self.assertEqual(json.loads(data)['generador']['numpy'], '2.4.6')

    def test_otra_generacion_da_la_misma_huella(self):
        if not importlib.util.find_spec('numpy'):
            self.skipTest('sin NumPy')
        with tempfile.TemporaryDirectory(prefix='g7-f9-') as d:
            r = subprocess.run([sys.executable, '-B', str(G7 / 'plan_acciones.py'), '--generar', str(Path(d) / 'otro.json')],
                               text=True, capture_output=True, cwd=d, timeout=100)
            self.assertEqual(r.returncode, 0, r.stderr)
            otro, congelado = obj(Path(d) / 'otro.json'), obj(pa.PLAN)
            if otro['generador'] == congelado['generador']:        # mismas versiones: los mismos bytes
                self.assertEqual((Path(d) / 'otro.json').read_bytes(), pa.PLAN.read_bytes())
            for x in (otro, congelado):
                del x['generador']['numpy'], x['generador']['python']        # las instaladas pueden ser otras
            self.assertEqual(otro, congelado)


class Particion(unittest.TestCase):
    def test_mapa_con_las_listas_del_protocolo(self):
        m = pa.mapa()
        for lista, parte in ((PRUEBA, 'prueba'), (VALIDACION, 'validacion')):
            for par in lista.split():
                a, copia = map(int, par.split('/'))
                self.assertEqual({m[t][1] for t in pa.horas(a, 4)}, {parte}, a)
                self.assertEqual({m[t][1] for t in pa.horas(copia, 3)}, {parte}, copia)
                self.assertLessEqual({m[t][0] for t in pa.horas(copia, 3)}, set(pa.horas(a, 4)))     # copia de su bloque

    def test_ninguna_hora_ni_copia_cruza(self):
        r = pa.comprobar_particion(pa.mapa(), [*pa.TRAMOS, *CALIBRACION_Y_PILOTOS])
        self.assertEqual(r['horas'], 4608)       # calibracion y pilotos caen dentro de los tramos o se suman
        print(r)

    def test_una_hora_cruzada_se_detecta(self):
        m = pa.mapa()
        t = pa.horas(57, 1)[5]
        reservada = next(i for i, (o, p) in enumerate(m) if p == 'prueba')
        copia = next(i for i, (o, p) in enumerate(m) if p == 'entrenamiento' and o != i and i != t)
        for malo in ({t: (m[t][0], 'prueba')}, {t: m[reservada]}, {t: (reservada, 'entrenamiento')},
                     {t: (copia, 'entrenamiento')}):        # apunta a otra copia, no a un origen
            x = list(m)
            for i, v in malo.items():
                x[i] = v
            with self.assertRaises(ValueError):
                pa.comprobar_particion(x, pa.TRAMOS)
        with self.assertRaises(ValueError):
            pa.comprobar_particion(m, [(5, 4)])


if __name__ == '__main__':
    unittest.main(verbosity=2)
