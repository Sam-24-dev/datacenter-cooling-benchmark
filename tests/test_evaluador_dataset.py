"""Lectura de episodios, etiquetas por hora, tamanos, SimHVAC y casos negativos."""
import json
import math
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from comun import RUN, obj
from apoyo_dataset import calor
from apoyo_transferencia import avisar
import apoyo_transferencia as f8
import evaluar_d as d
import motor as sim
import plan_acciones as pa
import sintetico as s
import rutas
import transferencia as tr

PLANTA = dict(RunPeriod={'r': dict(use_weather_file_daylight_saving_period='No')})
PILOTOS = ('C1', 'C2', 'C3', 'T1', 'T2', 'T3')
TAMANOS = dict(SGP=RUN, GYE=rutas.PREVIA / 'T1/run/s')        # las dos corridas sinteticas de base


def evaluar(p):
    with tempfile.TemporaryDirectory(prefix='g7-f9-') as x:
        return d.evaluar(p, Path(x) / 'o')


class Excepciones(unittest.TestCase):
    def test_las_excepciones_solo_son_de_los_pilotos(self):
        self.assertEqual(set(d.NO_APLICA), set(PILOTOS))
        for n in PILOTOS:
            self.assertTrue(set(d.NO_APLICA[n]) <= {'ensayo', 'cierres', 'curvas', 'prefijo'})
            self.assertTrue(all(d.NO_APLICA[n].values()))
        m = dict(episodio='D195_SGP', controles={c: True for c in d.HEREDADOS + d.PROPIOS}, no_aplica={}, fallos={},
                 simhvac=dict(motivo=None, afectadas=[]), avisos_nuevos=[], horas=[{'causas': [], 'termicas': [], 'torre': []}],
                 dias=3, dominio='subpaso', energia_25_fin_J=0)
        self.assertEqual(d.lectura_de(m)['lectura'], 'VALIDO')
        for c in m['controles']:
            self.assertEqual(d.lectura_de(dict(m, controles={k: v for k, v in m['controles'].items() if k != c}))['lectura'],
                             'SIN_RESOLVER', c)


class Tamanos(unittest.TestCase):
    def test_los_54_y_su_ocurrencia_repetida(self):
        c1, t1 = (d.tamanos(TAMANOS[n]) for n in ('SGP', 'GYE'))
        self.assertEqual((len(c1), len(t1)), (54, 54))
        self.assertEqual(len([k for k in c1 if k[-1] == 2]), 1)
        for n, r in (('SGP', c1), ('GYE', t1)):
            self.assertTrue(d.comparar_tamanos(d.tamanos(TAMANOS[n]), r))
        with self.assertRaises(ValueError):      # y cada clima exige su propia referencia
            d.comparar_tamanos(t1, c1)

    def test_alterado_ausente_de_mas_y_no_finito(self):
        r = d.tamanos(RUN)
        repetida, = [k for k in r if k[-1] == 2]
        for k in (next(iter(r)), repetida):
            self.assertTrue(d.comparar_tamanos({**r, k: r[k] * (1 + 9e-7)}, r))
            for malo in (r[k] * (1 + 1.1e-6), r[k] * (1 - 1.1e-6), math.nan, math.inf, None):
                with self.assertRaises(ValueError):
                    d.comparar_tamanos({**r, k: malo}, r)
            with self.assertRaises(ValueError):
                d.comparar_tamanos({q: v for q, v in r.items() if q != k}, r)
        with self.assertRaises(ValueError):
            d.comparar_tamanos({**r, (*repetida[:-1], 3): r[repetida]}, r)
        cero = {**r, repetida: 0.0}
        self.assertTrue(d.comparar_tamanos(cero, cero))
        with self.assertRaises(ValueError):
            d.comparar_tamanos({**cero, repetida: 1e-300}, cero)

    def test_referencia_cambiada_se_rechaza(self):
        run, sql, err = RUN, *(s.sha(RUN / 'output' / n) for n in ('eplusout.sql', 'eplusout.err'))
        with mock.patch.dict(d.REFERENCIAS, SGP=(run, sql, err)):
            self.assertEqual(d.referencia('SGP'), run)
        for malo in ((run, '0' * 64, err), (run, sql, '0' * 64)):
            with mock.patch.dict(d.REFERENCIAS, SGP=malo), self.assertRaises(d.ev.Rechazo):
                d.referencia('SGP')


class Episodio(unittest.TestCase):
    """Episodios completos del plan real, con el adaptador publicado sobre el motor simulado."""

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(prefix='g7-f9-')))

    def armar(self, nombre='D195_SGP', **k):
        """Lo arma y usa como referencia de avisos su propia corrida limpia (tamanos sinteticos)."""
        p = s.armar(self.base / nombre, nombre, ensayo=pa.ensayo_de(obj(pa.PLAN), nombre), **k)
        run = self.base / 'ref' / nombre
        (run / 'output').mkdir(parents=True)
        for n in ('eplusout.sql', 'eplusout.err'):
            (run / 'output' / n).write_bytes((p / 'run/s/output' / n).read_bytes())
        s.guardar(run / 'effective.json', dict(output='output'))
        clima = nombre[-3:]
        self.enterContext(mock.patch.dict(d.REFERENCIAS, {
            clima: (run, s.sha(run / 'output/eplusout.sql'), s.sha(run / 'output/eplusout.err'))}))
        return p

    def tocar(self, p, rel, cambio):
        x = obj(p / rel)
        cambio(x)
        s.guardar(p / rel, x)
        s.sellar(p)

    def sql(self, p, *orden):
        db = sqlite3.connect(p / 'run/s/output/eplusout.sql')
        self.assertGreater(db.execute(*orden).rowcount, 0)
        db.commit()
        db.close()
        s.sellar(p)

    def espera(self, p, lectura, *controles):
        m, l = evaluar(p)
        self.assertEqual(l['lectura'], lectura, (l['infracciones'], l['dudas']))
        for c in controles:
            self.assertIn(c, l['infracciones'] if lectura == 'NO_VALIDO' else l['dudas'])
        self.assertEqual(l['detiene_la_tanda'], lectura != 'VALIDO')
        return m, l

    def causas(self, m):
        return {f['hora']: f['causas'] for f in m['horas'] if f['causas']}

    def test_normal_en_los_dos_climas(self):
        m, l = self.espera(self.armar(), 'VALIDO')
        self.assertEqual((l['dudas'], l['no_aplica'], self.causas(m), m['dominio']), ({}, {}, {}, 'subpaso'))
        self.assertEqual([f['hora'] for f in m['horas']], list(range(1, 73)))
        self.assertEqual({f['politica'] for f in m['horas'][:24]}, {'prefijo'})
        self.assertNotIn('utiliz', json.dumps(m['horas']))
        m, l = self.espera(self.armar('D195_GYE'), 'VALIDO')
        self.assertEqual(m['clima'], 'GYE')

    def largo(self, nombre):
        """Dias 57-72: el episodio mas largo, con el cambio de hora del 9 de marzo, hasta las muestras."""
        import muestras as mu
        e = pa.ensayo_de(obj(pa.PLAN), nombre)
        m, l = self.espera(self.armar(nombre), 'VALIDO')
        self.assertEqual((len(m['horas']), self.causas(m)), (384, {}))
        de_dia = {'aleatorio_4h': 'aleatorio_4h', 'aleatorio_24h': 'aleatorio_24h'}
        esperada = ['prefijo'] * 24 + [de_dia.get(x['tipo'], x.get('variante')) for x in e['politica'] for _ in range(24)]
        self.assertEqual([f['politica'] for f in m['horas']], esperada)
        r = mu.construir([(m, l)])
        self.assertEqual(len(r['muestras']), 360)
        self.assertEqual(sum(f['horas'] for f in mu.cobertura(r['muestras'])['celdas']), 360 * 4)

    def test_16_dias_singapur(self): self.largo('D057_SGP')
    def test_16_dias_guayaquil(self): self.largo('D057_GYE')

    def test_proteccion_e_infraccion_termica_se_etiquetan_y_no_invalidan(self):
        m, l = self.espera(self.armar(fisica=calor(2, 5, 2, base=sim.fisica_fija)), 'VALIDO')
        causas = self.causas(m)
        self.assertEqual(causas[29], ['intervencion', 'proteccion', 'recuperacion'])
        self.assertEqual(set(causas) - {29}, {h for h in range(30, 30 + len(causas) - 1)})
        self.assertIn('zona', m['horas'][28]['termicas'])
        self.assertNotIn(28, causas)

    def test_infraccion_termica_sola_no_excluye(self):
        def tibio(m):
            return dict(sim.fisica_fija(m), inlet=27.5, rh_inlet=51.0) if m.d == 1 and m.h == 9 else sim.fisica_fija(m)
        m, l = self.espera(self.armar(fisica=tibio), 'VALIDO')
        self.assertEqual((m['horas'][33]['termicas'], self.causas(m)), (['it', 'hr'], {}))

    def test_dominio_de_curvas_por_paso(self):
        def fuera(m):
            v = sim.fisica_fija(m)
            if m.d == 1 and (m.h, m.k) in ((3, 2), (7, 4)):
                v.update(evap_out=10.5) if m.h == 3 else v.update(cond_in=17.0)
            if m.d == 1 and m.h == 12:
                v.update(evap_out=10 + 9e-7)
            return v
        m, l = self.espera(self.armar(fisica=fuera), 'VALIDO')
        self.assertEqual(self.causas(m), {28: ['dominio:EIRFT.x'], 32: ['dominio:CAPFT.y', 'dominio:EIRFT.y']})

    def test_tamano_alterado_y_ausente_en_el_sql(self):
        p = self.armar()
        self.sql(p, 'update ComponentSizes set Value=Value*(1+2e-6) where ComponentSizesIndex=(select max(ComponentSizesIndex) '
                    "from ComponentSizes where CompName='CHILLED WATER LOOP SETPOINT OPERATION SCHEME' "
                    "and Description='Design Water Flow Rate')")
        self.espera(p, 'NO_VALIDO', 'tamanos')
        self.sql(p, 'delete from ComponentSizes where ComponentSizesIndex=7')
        self.espera(p, 'NO_VALIDO', 'tamanos')

    def test_hora_desplazada(self):
        p = self.armar()

        def desplazar(r):
            api = [x['api'] for x in r['pasos']]
            for x, y in zip(r['pasos'], api[4:] + api[:4]):
                x['api'] = y
        self.tocar(p, 'run/s/records.json', desplazar)
        self.espera(p, 'NO_VALIDO', 'contrato', 'cierres')

    def test_fuga_de_futuro_y_politica_cambiada(self):
        """Una decision que usa el cierre de h+1 no sale de repetir con lo cerrado hasta h."""
        import rbc
        nombre = next(e['nombre'] for e in obj(pa.PLAN)['episodios'] if e['dias'] <= 5
                      and any(x['tipo'] == 'rbc' for x in pa.politica(obj(pa.PLAN), e['dia_inicial'])))
        p = self.armar(nombre)

        def adelantar(r):
            i = next(i for i, x in enumerate(r['decisiones']) if x['politica'].startswith('R'))
            r['decisiones'][i]['propuesta'] = r['decisiones'][i + 1]['propuesta']
        self.assertTrue(rbc)
        self.tocar(p, 'run/s/records.json', adelantar)
        self.espera(p, 'NO_VALIDO', 'causalidad')

    def test_incompleto(self):
        p = self.armar()
        entero = (p / 'run/s/records.json').read_bytes()
        self.tocar(p, 'run/s/records.json', lambda r: r['pasos'].pop())
        self.espera(p, 'NO_VALIDO')
        (p / 'run/s/records.json').write_bytes(entero[:-1000])
        s.sellar(p)
        self.espera(p, 'SIN_RESOLVER', 'registro')
        (p / 'run/s/records.json').unlink()
        s.sellar(p)
        self.espera(p, 'SIN_RESOLVER', 'registro')

    def test_evidencia_ausente_no_es_infraccion(self):
        p = self.armar()
        (p / 'S_run/receipt.json').unlink()
        self.espera(p, 'SIN_RESOLVER', 'salidas', 'cadena')

    def test_intervencion_que_incumple_el_contrato(self):
        p = self.armar(fisica=calor(2, 5, 2, base=sim.fisica_fija))
        entero = (p / 'run/s/records.json').read_bytes()

        def otra(r):
            i = next(i for i, x in enumerate(r['pasos']) if x['sup'] == 'RECUPERACION')
            r['pasos'][i]['accion'][0] = 0.5
        self.tocar(p, 'run/s/records.json', otra)
        self.espera(p, 'NO_VALIDO', 'consignas')
        (p / 'run/s/records.json').write_bytes(entero)

        def sin_causa(r):
            i = next(i for i, x in enumerate(r['pasos']) if x['sup'] == 'PROTECCION')
            r['pasos'][i - 1]['zona_max'] = 29.9
            r['pasos'][i - 1]['api']['zone'] = 29.9
        self.tocar(p, 'run/s/records.json', sin_causa)
        self.espera(p, 'NO_VALIDO', 'intervenciones')

    def test_registro_de_cierres_y_curvas_obligatorio_en_el_dataset(self):
        p = self.armar()
        entero = (p / 'run/s/records.json').read_bytes()
        for cambio, control, lectura in (
                (lambda r: r.pop('cierres'), 'cierres', 'SIN_RESOLVER'),
                (lambda r: r['cierres'][30].update(zone=1.0), 'cierres', 'NO_VALIDO'),
                (lambda r: r['pasos'][5].pop('curvas'), 'curvas', 'SIN_RESOLVER'),
                (lambda r: r['pasos'][1]['curvas'].pop(), 'curvas', 'NO_VALIDO')):
            (p / 'run/s/records.json').write_bytes(entero)
            self.tocar(p, 'run/s/records.json', cambio)
            self.espera(p, lectura, control)

    def test_otro_plan(self):
        p = self.armar()
        self.tocar(p, 'ensayo.json', lambda e: e['politica'].reverse())
        self.espera(p, 'NO_VALIDO', 'ensayo', 'cadena')

    def test_avisos(self):
        p = self.armar()
        # la torre tiene su propia regla (seccion 9): no es un aviso nuevo
        avisar(p, '   ** Warning ** CoolingTower:VariableSpeed "TORRE" - Tower range temperature is outside model boundaries at 0.5.')
        self.espera(p, 'VALIDO')
        avisar(p, '   ** Warning ** Plant loop exceeding upper temperature limit, PlantLoop="X"')
        _, l = self.espera(p, 'SIN_RESOLVER', 'aviso_nuevo')
        self.assertIn('Plant loop', str(l['dudas']['aviso_nuevo']))
        avisar(p, '   ** Severe  ** Algo grave')
        self.espera(p, 'NO_VALIDO', 'severe')

    # --- SimHVAC con episodio completo ---
    def con_incidencias(self, *pasos, **k):
        """Incidencias en el primer subpaso de esos pasos (desde 1), con su aviso fechado."""
        p = self.armar(iteraciones={(i, 1): 21 for i in pasos}, **k)
        filas = obj(p / 'run/s/records.json')['pasos']
        for i in pasos:
            avisar(p, fechada(195, i, 1, filas[i - 1]['subpasos']))
        return p

    def test_simhvac_tres_horas_si_y_cuatro_no(self):
        m, l = self.espera(self.con_incidencias(4 * 30 + 1, 4 * 71 + 1), 'VALIDO')      # horas 31 (y 32) y 72, la ultima
        self.assertEqual(self.causas(m), {31: ['simhvac'], 32: ['simhvac_siguiente'], 72: ['simhvac']})
        self.assertAlmostEqual(m['simhvac']['porcentaje'], 100 * 3 / 72)
        self.assertEqual(m['simhvac']['respuestas_afectadas'], 3)

    def test_simhvac_cuatro_horas(self):
        _, l = self.espera(self.con_incidencias(4 * 9 + 2, 4 * 30 + 1), 'SIN_RESOLVER', 'simhvac')
        self.assertEqual((l['simhvac']['afectadas'], l['simhvac']['respuestas_afectadas']), ([10, 11, 31, 32], 2))

    def test_simhvac_sin_aviso_o_sin_fecha(self):
        p = self.armar(iteraciones={(130, 1): 21})
        self.espera(p, 'SIN_RESOLVER', 'simhvac')
        avisar(p, '   ** Warning ** SimHVAC: Maximum iterations (20) exceeded for all HVAC loops, at some time')
        self.espera(p, 'SIN_RESOLVER', 'simhvac')


def fechada(dia_inicial, paso, sub, n):
    """El aviso del motor para el subpaso `sub` de `n` (0: el intento completo descartado) del paso `paso`."""
    import datetime
    dia, resto = divmod(paso - 1, 96)
    f = datetime.date(2025, 1, 1) + datetime.timedelta(dia_inicial - 1 + dia)
    ini, fin = (15 * resto, 15 * resto + 15) if not sub else (15 * (resto + (sub - 1) / n), 15 * (resto + sub / n))
    hm = lambda x: f'{int(x // 60):02d}:{int(x % 60 + 0.5):02d}'
    return (f'   ** Warning ** SimHVAC: Maximum iterations (20) exceeded for all HVAC loops, at RUN PERIOD 1, '
            f'{f:%m/%d} {hm(ini)} - {hm(fin)}')


class SimHVAC(unittest.TestCase):
    """La conciliacion, sola: contador por subpaso del SQL contra los avisos."""

    def caso(self, contadores, avisos, recurrentes=0, warmup=0, dias=1, dia_inicial=195):
        """`contadores`: {paso: [iteraciones de cada subpaso]}; los demas pasos, uno de 3."""
        with tempfile.TemporaryDirectory(prefix='g7-f9-') as x:
            run = Path(x)
            (run / 'output').mkdir()
            s.guardar(run / 'effective.json', dict(output='output'))
            db = sqlite3.connect(run / 'output/eplusout.sql')
            db.executescript('create table ReportDataDictionary(ReportDataDictionaryIndex,Name,ReportingFrequency);'
                             'create table Time(TimeIndex,SimulationDays,Hour,Minute,WarmupFlag);'
                             'create table ReportData(TimeIndex,ReportDataDictionaryIndex,Value);'
                             "insert into ReportDataDictionary values(1,'HVAC System Solver Iteration Count','HVAC System Timestep')")
            n = 0
            for i in range(1, 96 * dias + 1):
                v = contadores.get(i, [3])
                for j, y in enumerate(v, 1):
                    n += 1
                    m = math.floor(15 * ((i - 1) % 96 + j / len(v)) + 0.5)
                    db.execute('insert into Time values(?,?,?,?,0)', (n, (i - 1) // 96 + 1, m // 60, m % 60))
                    db.execute('insert into ReportData values(?,1,?)', (n, y))
            db.commit()
            db.close()
            texto = [fechada(dia_inicial, *a) for a in avisos]
            if recurrentes:
                texto += ['   *************  ** Warning ** SimHVAC: Exceeding Maximum iterations for all HVAC loops, during RUN PERIOD 1 continues',
                          f'   *************  **   ~~~   **   This error occurred {recurrentes} total times;',
                          f'   *************  **   ~~~   **   during Warmup {warmup} times;',
                          '   *************  **   ~~~   **   during Sizing 0 times.']
            (run / 'output/eplusout.err').write_text('\n'.join(texto) + '\n')
            return d.simhvac(run, dict(T=4, dias=dias, dia_inicial=dia_inicial), PLANTA)

    def test_medianoche_y_fin_de_hora(self):
        r = self.caso({96: [21]}, [(96, 1, 1)], dias=2)
        self.assertEqual((r['horas'], r['motivo'], d.afectadas(r['horas'], 48)), ([24], None, [24, 25]))
        self.assertEqual(self.caso({4: [21]}, [(4, 1, 1)])['horas'], [1])      # (0:45, 1:00] es de la hora 1
        self.assertEqual(self.caso({5: [21]}, [(5, 1, 1)])['horas'], [2])
        self.assertEqual(d.afectadas([24], 24), [24])
        self.assertEqual(d.afectadas([5, 6, 6], 24), [5, 6, 7])                 # sin duplicar

    def test_veinte_no_es_incidencia(self):
        self.assertEqual(self.caso({9: [20]}, [])['incidencias'], 0)
        self.assertIsNotNone(self.caso({9: [21]}, [])['motivo'])

    def test_intento_completo_descartado(self):
        r = self.caso({10: [3, 3]}, [(10, 0, 2)])          # solo aviso el intento de 15 min, que no esta en el SQL
        self.assertEqual((r['horas'], r['motivo']), ([3], None))
        r = self.caso({10: [21, 3, 25]}, [(10, 0, 3), (10, 1, 3), (10, 3, 3)])
        self.assertEqual((r['horas'], r['incidencias'], r['motivo']), ([3], 3, None))

    def test_no_concilia(self):
        for c, a, k in (({10: [21]}, [], {}), ({}, [(10, 1, 1)], {}), ({10: [21]}, [(11, 1, 1)], {}),
                        ({10: [21], 20: [21]}, [(10, 1, 1)], {}), ({10: [21]}, [(10, 1, 1), (10, 1, 1)], {}),
                        ({10: [21]}, [(10, 1, 1)], dict(recurrentes=1)),
                        ({10: [21]}, [(10, 1, 1)], dict(dia_inicial=196, avisos_de=195))):
            k = dict(k)
            if k.pop('avisos_de', None):
                with mock.patch(__name__ + '.fechada', lambda _, *x, f=fechada: f(195, *x)):
                    self.assertIsNotNone(self.caso(c, a, **k)['motivo'])
            else:
                self.assertIsNotNone(self.caso(c, a, **k)['motivo'], (c, a, k))

    CATORCE = {i: [21] for i in range(1, 15)}
    AVISOS = [(i, 1, 1) for i in range(1, 15)]

    def test_recurrencias(self):
        r = self.caso({**self.CATORCE, 40: [30], 50: [30]}, self.AVISOS, 2)
        self.assertEqual((r['horas'], r['motivo'], r['incidencias']), ([1, 2, 3, 4, 10, 13], None, 16))
        for total in (1, 3):
            self.assertIsNotNone(self.caso({**self.CATORCE, 40: [30], 50: [30]}, self.AVISOS, total)['motivo'])
        self.assertIsNotNone(self.caso({**self.CATORCE, 40: [30]}, self.AVISOS, 1, warmup=1)['motivo'])

    def test_recurrencia_que_pudo_ser_de_varias_horas(self):
        partidos = {**self.CATORCE, 40: [3, 3], 60: [3, 3]}
        self.assertIsNotNone(self.caso(partidos, self.AVISOS, 1)['motivo'])          # ¿hora 10 u hora 15?
        r = self.caso(partidos, self.AVISOS, 2)
        self.assertEqual((r['horas'][-2:], r['motivo']), ([10, 15], None))           # las dos
        r = self.caso({**self.CATORCE, 40: [21, 3], 60: [3, 21]}, self.AVISOS, 3)     # sobra una, pero ambas horas ya cuentan
        self.assertEqual((r['horas'][-2:], r['motivo']), ([10, 15], None))

    def test_cinco_por_ciento_justo_y_superado(self):
        self.assertFalse(d.excede(6, 120))       # 5 % exacto
        self.assertTrue(d.excede(7, 120))
        self.assertFalse(d.excede(3, 72))
        self.assertTrue(d.excede(4, 72))
        self.assertFalse(d.excede(12, 240))


class Controles(unittest.TestCase):
    """Controles sueltos sobre el registro de un T1 sintetico."""

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.multiple(tr, HEREDADOS=(), LANZABLES=tr.ENSAYOS, C1=tr.C1))
        base = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix='g7-f9-')))
        f8.c1_sintetico(base)
        p = s.armar(base / 'T1', 'T1', base=base)
        cls.e, cls.reg = obj(p / 'ensayo.json'), obj(p / 'run/s/records.json')

    def test_tolerancias_de_la_consigna(self):
        _, rep = d.repetir(self.reg, self.e)
        self.assertTrue(d.consigna_limitada(self.reg, rep))
        for j, tol in enumerate((1e-4, 1e-4, 1e-7, 1e-7)):
            for clave in ('aplicadas', 'estado'):
                for f, bien in ((0.5, True), (2, False)):
                    r = json.loads(json.dumps(self.reg))
                    r['pasos'][150][clave][j] += f * tol
                    if bien:
                        self.assertTrue(d.consigna_limitada(r, rep))
                    else:
                        with self.assertRaises(ValueError):
                            d.consigna_limitada(r, rep)
        rep[150]['intervenidos'] = [0, 1, 2, 3]      # esos se verifican contra la accion del supervisor
        self.assertTrue(d.consigna_limitada(r, rep))

    def test_prefijo(self):
        self.assertTrue(d.prefijo(self.reg))
        for h, k, j, x in ((5, 'propuesta', 1, 500), (5, 'final', 2, 12.9), (24, 'final', 0, 950), (2, 'final', 3, 6.0)):
            r = json.loads(json.dumps(self.reg))
            r['decisiones'][h - 2][k][j] = x
            with self.assertRaises(ValueError):
                d.prefijo(r)

    def test_precedencia(self):
        base = dict(episodio='x', no_aplica={}, controles={c: True for c in d.HEREDADOS + d.PROPIOS}, fallos={}, dias=3,
                    simhvac=dict(motivo='sin fecha', afectadas=[]), avisos_nuevos=[], dominio='', energia_25_fin_J=0,
                    horas=[{'causas': [], 'termicas': [], 'torre': []}])
        self.assertEqual(d.lectura_de(base)['lectura'], 'SIN_RESOLVER')
        peor = dict(base, controles={**base['controles'], 'tamanos': False}, fallos={'tamanos': 'ValueError: x'})
        self.assertEqual(d.lectura_de(peor)['lectura'], 'NO_VALIDO')
        duda = dict(peor, fallos={'tamanos': 'FileNotFoundError: x'})
        self.assertEqual(d.lectura_de(duda)['lectura'], 'SIN_RESOLVER')


if __name__ == '__main__':
    unittest.main(verbosity=2)
