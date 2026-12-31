"""Regresion con evidencia PRIVADA: solo lectura sobre los seis pilotos reales. Necesita G7_LAB (docs/REPRODUCIBILIDAD.md).

Sin esa carpeta no se ejecuta, y scripts/verificar.py la declara NOT_RUN. Escribe unicamente en directorios temporales.
"""
import functools
import json
import os
import random
import re
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

if not os.environ.get('G7_LAB'):
    raise unittest.SkipTest('necesita G7_LAB con evidencia del laboratorio')
sys.path[:0] = [str(Path(__file__).resolve().parents[2] / x) for x in ('src/g7', 'scripts')]

import derivar_planta           # noqa: E402
import dominio as dm            # noqa: E402
import evaluar_c as ev          # noqa: E402
import evaluar_d as d           # noqa: E402
import evaluate_r1              # noqa: E402
import preparar_episodio        # noqa: E402
import rutas                    # noqa: E402
import transferencia as tr      # noqa: E402
import trayectoria              # noqa: E402

PILOTOS = rutas.PREVIA
GJ = dict(C1=516.5445, T1=517.4501, T2=511.5744, T3=512.5386)      # horas 25-72, seis componentes
CONSIGNA = ('CRAH_Fan_S', 'CT_Pump_S', 'CRAH_T_S', 'Chiller_T_S')
ACTUADOR = ('CRAH_Fan', 'CT_Pump', 'CRAH_T', 'Chiller_T')


def evaluar(p):
    with tempfile.TemporaryDirectory(prefix='g7-f9-') as x:
        return d.evaluar(p, Path(x) / 'o')


class Piloto(unittest.TestCase):
    def leer(self, n, no_aplica):
        m, l = evaluar(PILOTOS / n)
        self.assertEqual((l['lectura'], l['infracciones'], l['dudas'], l['horas_por_causa']), ('VALIDO', {}, {}, {}), n)
        self.assertEqual(set(l['no_aplica']), no_aplica)
        self.assertEqual({c for c in d.HEREDADOS + d.PROPIOS if m['controles'].get(c) is True},
                         set(d.HEREDADOS + d.PROPIOS) - no_aplica)
        self.assertEqual(l['torre'], {'FUERA_DE_DOMINIO': 288})
        self.assertEqual((m['simhvac']['incidencias'], m['simhvac']['motivo']), (0, None))
        if n in GJ:
            self.assertAlmostEqual(l['energia_25_fin_J'] / 1e9, GJ[n], delta=5e-5)
        return m

    SIN_F9 = {'ensayo', 'cierres', 'curvas'}

    def test_c1(self): self.leer('C1', self.SIN_F9)
    def test_t1(self): self.leer('T1', self.SIN_F9)
    def test_t2(self): self.leer('T2', self.SIN_F9)
    def test_t3(self): self.leer('T3', self.SIN_F9)

    def agua_a_10(self, n):
        self.leer(n, self.SIN_F9 | {'prefijo'})
        db = d.ev.conectar(d.ev.salida(PILOTOS / n / 'run/s') / 'eplusout.sql')
        try:
            fuera, = db.execute("select count(*) from ReportData join ReportDataDictionary using(ReportDataDictionaryIndex) "
                                "where Name='Chiller Evaporator Outlet Temperature' and Value>10").fetchone()
        finally:
            db.close()
        self.assertGreater(fuera, 0)      # hay pasos a 10,000000000000002 y leer() ya exigio cero exclusiones

    def test_c2(self): self.agua_a_10('C2')
    def test_c3(self): self.agua_a_10('C3')


class MedicionGuardada(unittest.TestCase):
    """Lo publicado recalcula, campo a campo, la medicion que guardo el laboratorio."""

    def recalcular(self, n):
        p = PILOTOS / n
        with tempfile.TemporaryDirectory(prefix='g7-medicion-') as x:
            v = Path(x) / 'validacion'
            m = tr.medir(PILOTOS, n, validacion=v) if n[0] == 'T' else ev.medir(p, ev.perfil(ev.obj(p / 'ensayo.json')), validacion=v)
            self.assertEqual({f.name: ev.sha(f) for f in v.iterdir()}, {f.name: ev.sha(f) for f in (p / 'validacion').iterdir()})
        self.assertEqual(ev.distintos(ev.obj(p / 'medicion.json'), json.loads(json.dumps(m))), [])

    def test_c1(self): self.recalcular('C1')
    def test_c2(self): self.recalcular('C2')
    def test_c3(self): self.recalcular('C3')
    def test_t1(self): self.recalcular('T1')
    def test_t2(self): self.recalcular('T2')
    def test_t3(self): self.recalcular('T3')


class Acreditacion(unittest.TestCase):
    """La via con que el laboratorio cree un ensayo anterior: recalcularlo y comprobar que los siguientes lo anclan."""

    def test_c1_c2_c3(self):
        previos = {}
        for n in ev.ENSAYOS:
            previos[n] = ev.acreditar(PILOTOS, n, previos)

    def test_t3_y_todo_lo_que_ancla(self):
        self.assertEqual(tr.acreditar(PILOTOS, 'T3')[1]['lectura'], 'ACEPTADO')


class Torre(unittest.TestCase):
    def test_una_celda_reproduce_la_energia_medida(self):
        """La relacion sin recortar y una celda explican el ventilador medido en T1; con dos celdas, no."""
        P = ev.perfil(ev.obj(PILOTOS / 'T1' / 'ensayo.json'))
        todas = ev.series(PILOTOS / 'T1' / 'run/s')
        s = lambda c: [v for _, v in ev.puntos(todas, P['senales'], c)]
        diseno, = [v for k, v in evaluate_r1.tamanos(PILOTOS / 'T1/run/s').items()
                   if k[0] == 'CoolingTower:VariableSpeed' and k[2] == 'Design Water Flow Rate']
        t, w, o, i, e, q = dm.Torre(ev.obj(PILOTOS / 'T1/plant.epJSON'), diseno), s('wetbulb'), s('condenser'), s('cond_out'), s('tower'), s('pump_flow')
        potencia, = [v for k, v in evaluate_r1.tamanos(PILOTOS / 'T1' / 'run/s').items() if k[2] == 'Fan Power at Design Air Flow Rate']
        sub = [p['subpasos'] for p in ev.obj(PILOTOS / 'T1' / 'run/s/records.json')['pasos']]

        def errores(celdas):
            out = []
            for k in range(96, 288):
                if sub[k] != 1:
                    continue
                r = q[k] / celdas / (t.calibrado * dm.densidad(i[k]) / 2)
                lo, hi = 0.2, 1.0
                for _ in range(60):
                    m = (lo + hi) / 2
                    lo, hi = (m, hi) if dm.york(w[k], max(i[k] - o[k], 1.11), r / m) > o[k] - w[k] else (lo, m)
                if 0.201 < lo < 0.999:
                    out.append(abs(lo ** 3 * potencia * celdas / 2 * 900 / e[k] - 1))
            return out
        self.assertLess(max(errores(1)), 0.03)
        self.assertGreater(len(errores(1)), 150)
        self.assertGreater(min(errores(2)), 0.5)


class DatosReales(unittest.TestCase):
    """Solo lectura sobre C1, C2 y C3 historicos."""

    @classmethod
    def setUpClass(cls):
        cls.t = {}
        for n in ('C1', 'C2', 'C3'):
            P = ev.perfil(ev.obj(PILOTOS / n / 'ensayo.json'))
            cls.t[n] = tr.medidas(ev.obj(PILOTOS / n / 'medicion.json'), PILOTOS / n / 'run/s', P)

    def test_11_pasos_de_torre_por_periodo(self):
        cuenta = {n: [[len(t['dominio_torre'][p][k]) for k in ('wb', 'approach', 'rango')]
                      for p in ('fuera_1_24', 'fuera_25_72')] for n, t in self.t.items()}
        self.assertEqual(cuenta, {'C1': [[5, 5, 0], [0, 0, 0]], 'C2': [[0, 0, 0], [1, 3, 6]],
                                  'C3': [[0, 0, 0], [1, 3, 3]]})

    def test_11_periodos_y_recuentos_del_motor(self):
        for n, previo, evaluable in (('C1', ['approach', 'wb'], []), ('C2', [], ['approach', 'rango', 'wb']),
                                     ('C3', [], ['approach', 'rango', 'wb'])):
            torre = self.t[n]['torre']
            self.assertEqual((torre['1-24'], torre['25-72'], torre['sin_situar']), (previo, evaluable, {}), n)
        cuenta = {n: {k: (v['fechados'] + v['recurrentes'], v['calculados']) for k, v in t['torre']['recuento'].items()}
                  for n, t in self.t.items()}
        self.assertEqual(cuenta['C1'], dict(wb=(5, 5), approach=(5, 5), rango=(0, 0)))
        self.assertEqual(cuenta['C2'], dict(wb=(1, 1), approach=(3, 3), rango=(7, 6)))
        self.assertEqual(cuenta['C3'], dict(wb=(1, 1), approach=(3, 3), rango=(2, 3)))

    def test_11_bomba_enfriadora_y_consigna(self):
        for n, t in self.t.items():
            for tramo in ('1-24', '25-72'):
                self.assertEqual({k: t['caudal'][tramo][k] for k in ('falta', 'exceso', 'enfriadora_distinta')},
                                 dict(falta=[], exceso=[], enfriadora_distinta=[]), (n, tramo))
                self.assertLessEqual(t['caudal'][tramo]['desvio_max'], 1e-4)

    def test_11_c2_y_c3_tienen_los_mismos_bloques(self):
        b = {n: {tr.normal(x) for x in tr.bloques(PILOTOS / n / 'run/s')} for n in ('C1', 'C2', 'C3')}
        self.assertGreater(len(b['C2']), 50)
        self.assertEqual(b['C2'], b['C3'])
        self.assertTrue(all('CoolingTower' in x for x in b['C1'] ^ b['C2']), b['C1'] ^ b['C2'])
        c1, c2, c3 = (PILOTOS / n / 'run/s' for n in ('C1', 'C2', 'C3'))
        P = ev.perfil(ev.obj(PILOTOS / 'C2/ensayo.json'))
        self.assertEqual(tr.novedades(c3, P, c1, c2)['otros'], [])
        self.assertEqual(tr.novedades(c2, P, c1, c1)['otros'], [])

    def test_tamanos_con_ocurrencia(self):
        tabla, fuera = tr.comparar_tamanos(PILOTOS / 'C1/run/s', PILOTOS / 'C1/run/s', 0)
        self.assertEqual((len(tabla), fuera), (54, []))
        self.assertEqual(len({tuple(f[:4]) for f in tabla}), 53)
        self.assertEqual(len({tuple(f[:5]) for f in tabla}), 54)
        self.assertEqual(Counter(f[4] for f in tabla), {1: 53, 2: 1})


@functools.cache
def programa_p1():
    planta = ev.obj(rutas.RUN_R1 / ev.obj(rutas.RUN_R1 / 'effective.json')['building'])
    return [x['program_line'] for x in planta['EnergyManagementSystem:Program']['P_1']['lines']]


def p1_de_la_planta(estado, accion, zona=23.0):
    """Interpreta el programa P_1 tal como esta en la planta de R1."""
    lineas = programa_p1()
    v = dict(zip(('CRAH_Fan_Now', 'CT_Pump_Now', 'CRAH_T_Now', 'Chiller_T_Now'), estado))
    v.update(zip(CONSIGNA, accion), Zone_Air_Now=zona)
    ejecutar = True
    for linea in lineas:
        if linea.startswith('IF '):
            ejecutar = v['Zone_Air_Now'] > float(linea.split('>')[1])
        elif linea == 'ENDIF':
            ejecutar = True
        elif ejecutar:
            nombre, expr = re.match(r'SET (\w+)\s*=\s*(.+)', linea).groups()
            m = re.match(r'@(Max|Min) (\S+) (\S+)$', expr)
            if m:
                f = max if m[1] == 'Max' else min
                v[nombre] = f(eval(m[2], {'__builtins__': {}}, v), eval(m[3], {'__builtins__': {}}, v))
            else:
                v[nombre] = eval(expr, {'__builtins__': {}}, v)
    return [v[a] for a in ACTUADOR]


class ProgramaDeConsignas(unittest.TestCase):
    def test_la_replica_publicada_coincide_con_el_programa_de_la_planta(self):
        azar = random.Random(7)
        for _ in range(2000):
            estado = [azar.uniform(a, b) for a, b in ((500, 2000), (300, 5000), (11, 22), (5.6, 10))]
            accion = [azar.random() for _ in range(4)]
            for zona in (23.0, 30.0, 30.1):
                esperado = p1_de_la_planta(estado, accion, zona)
                if zona <= 30:
                    for j in range(4):
                        self.assertAlmostEqual(trayectoria.aplicar(j, estado[j], accion[j]), esperado[j], delta=1e-9)
                else:
                    self.assertEqual(list(esperado), [2000, 5000, 10, 5.6])


class Avisos(unittest.TestCase):
    """Los avisos que el motor escribio de verdad los reconoce el evaluador."""

    def test_todo_aviso_de_torre_conservado_se_reconoce(self):
        """Cuenta aparte, por lineas: cada cabecera de torre de los pilotos es un aviso conocido."""
        for n in ('C1', 'C2', 'C3', 'T1', 'T2', 'T3'):
            run = PILOTOS / n / 'run/s'
            cabeceras = [x for x in (run / 'output/eplusout.err').read_text().splitlines() if 'Warning ** CoolingTower' in x]
            hallados = [tr.categoria(b) for b in tr.bloques(run) if 'CoolingTower' in b[0]]
            self.assertEqual([('wb' if 'wet-bulb' in x else 'approach' if 'approach' in x else 'rango') for x in cabeceras], hallados, n)

    def test_cada_clima_contra_su_referencia(self):
        for clima, n in (('SGP', 'C1'), ('GYE', 'T1')):
            run = d.referencia(clima)
            self.assertEqual(run, PILOTOS / n / 'run/s')
            self.assertEqual(d.avisos_nuevos(run, dict(dia_inicial=66, dias=3), run), [])

    def test_todo_aviso_simhvac_conservado_se_reconoce(self):
        """Los .err de las corridas de diagnostico, si estan en <G7_LAB>/avisos."""
        errs = sorted((rutas.LAB / 'avisos').rglob('eplusout.err'))
        if not errs:
            self.skipTest('necesita los .err de diagnostico en <G7_LAB>/avisos')
        n = 0
        for f in errs:
            with mock.patch.object(tr.ev, 'salida', lambda x: x):
                bloques = [b for b in tr.bloques(f.parent) if 'SimHVAC' in ' '.join(b)]
            self.assertEqual(len(bloques), f.read_text(errors='replace').count('** Warning ** SimHVAC'))
            self.assertTrue(all(map(d.de_simhvac, bloques)), f)
            n += len(bloques)
        self.assertEqual(n, 45)


class Planta(unittest.TestCase):
    def test_la_planta_reconstruida_es_la_de_los_pilotos(self):
        """Los originales, en <G7_LAB>/fuentes."""
        fuentes = rutas.LAB / 'fuentes'
        if not fuentes.is_dir():
            self.skipTest('necesita los originales en <G7_LAB>/fuentes')
        for n, dia in (('C1', 66), ('C2', 129), ('C3', 129), ('T1', 66), ('T2', 66), ('T3', 66)):
            self.assertEqual(derivar_planta.construir(fuentes, dia)[0], (PILOTOS / n / 'plant.epJSON').read_bytes(), n)
            hecho = preparar_episodio.archivos(n, fuentes)
            for x in ('ensayo.json', 'earth.json'):
                self.assertEqual(hecho[x], (PILOTOS / n / x).read_bytes(), (n, x))

    def test_la_planta_de_dimensionamiento_es_la_efectiva_con_otra_sangria(self):
        """El laboratorio guardo dos serializaciones del mismo JSON: la preparada (2 espacios) y la que leyo el motor (4)."""
        efectiva = (rutas.RUN_R1 / ev.obj(rutas.RUN_R1 / 'effective.json')['building']).read_bytes()
        planta = json.loads(efectiva)
        self.assertEqual(json.dumps(planta, indent=4).encode(), efectiva)
        self.assertEqual(derivar_planta.huella(json.dumps(planta, indent=2).encode()), derivar_planta.CONOCIDAS[None])
        self.assertEqual(planta['Schedule:Constant']['ITE_Set']['hourly_value'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
