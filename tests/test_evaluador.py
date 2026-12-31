"""Lector de varios dias, cada control de validez, cada lectura posible y la contabilidad por estado."""
import copy
import datetime
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from comun import U, earth, obj
import estados as es
import evaluar_c as ev
import motor as sim
import sintetico as s
from test_supervisor import medida, p1_de_la_planta

EV = range(24, 72)


def sql(p, statement):
    db = sqlite3.connect(p / 'run/s/output/eplusout.sql')
    db.execute(statement)
    db.commit()
    db.close()


def caliente(m):
    v = sim.fisica_fija(m)
    if not m.warm and m.d == 1 and (m.h, m.k) == (2, 1):
        v['zone'] = 31.0
    return v


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='g7-c-'))
        cls.bueno = s.armar(cls.tmp / 'C1', 'C1')
        cls.m = ev.medir(cls.bueno, ev.perfil(obj(cls.bueno / 'ensayo.json')))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def copia(self):
        destino = Path(tempfile.mkdtemp(dir=self.tmp)) / 'C1'
        shutil.copytree(self.bueno, destino)
        shutil.rmtree(destino / 'validacion')
        return destino

    def medir(self, p):
        return ev.medir(p, ev.perfil(obj(p / 'ensayo.json')))


class VariosDias(Base):
    def test_tres_dias_validos_y_admisibles(self):
        self.assertEqual(self.m['fallos'], {})
        self.assertTrue(all(self.m['controles'][c] for c in ev.VALIDEZ))
        recibo = obj(self.bueno / 'validacion/receipt.json')
        self.assertNotIn(b'\r', (self.bueno / 'validacion/receipt.json').read_bytes())     # su huella debe ser igual en Windows
        self.assertEqual((recibo['API_SQL'], recibo['readbacks_SQL']), (15 * 288, 12 * 288))
        self.assertEqual((len(self.m['horas']['it']), len(self.m['pasos']['sup'])), (72, 288))
        lectura, fallos, info = ev.admisibilidad(self.m, U)
        self.assertEqual((lectura, fallos), ('ENVOLVENTE_ADMISIBLE', {}))
        self.assertEqual(info['activaciones_ems'], 0)
        self.assertEqual(set(info['energia_J_48h']), set(ev.COMPONENTES))
        self.assertEqual(info['por_estado']['NORMAL']['pasos'], 192)
        self.assertGreaterEqual(info['latencia_ms']['max'], 0)

    def test_c1_llega_a_8_por_la_rampa(self):
        pasos = obj(self.bueno / 'run/s/records.json')['pasos']
        agua = [p['aplicadas'][3] for p in pasos[3::4]]
        for x, esperado in zip(agua, [5.6, 6.1, 6.6, 7.1, 7.6, 8.0, 8.0]):
            self.assertAlmostEqual(x, esperado)
        self.assertAlmostEqual(max(agua), 8.0)
        self.assertEqual({(p['aplicadas'][0], p['aplicadas'][1]) for p in pasos}, {(900, 400)})

    def test_informa_bomba_secundaria_y_exceso_de_suministro(self):
        diseno = U['rbc']['secundaria_diseno_W']
        m = copy.deepcopy(self.m)
        energia = [0.5 * diseno * 900] * 288
        energia[0] = 2 * diseno * 900                       # previa: no cuenta
        energia[100:108] = [0.96 * diseno * 900] * 8        # 2 h al 95 % o mas
        energia[200] = 1.01 * diseno * 900
        m['pasos']['energia']['secondary'] = energia
        m['horas']['supply'] = list(m['horas']['set_air'])
        m['horas']['supply'][10] += 3.0                     # previa: no cuenta
        m['horas']['supply'][30] += 0.2
        lectura, fallos, info = ev.admisibilidad(m, U)
        self.assertEqual((lectura, fallos), ('ENVOLVENTE_ADMISIBLE', {}))     # solo informa
        bomba = info['bomba_secundaria']
        self.assertAlmostEqual(bomba['max_fraccion'], 1.01)
        self.assertAlmostEqual(bomba['max_W'], 1.01 * diseno)
        self.assertEqual((bomba['diseno_W'], bomba['horas_95_o_mas']), (diseno, 2.25))
        self.assertAlmostEqual(info['exceso_suministro_max_C'], 0.2)

    def test_lector_rechaza_otro_calendario(self):
        out = self.bueno / 'run/s/output'
        db = sqlite3.connect((out / 'eplusout.sql').as_uri() + '?mode=ro&immutable=1', uri=True)
        db.row_factory = sqlite3.Row
        dd = [dict(r) for r in db.execute("select * from ReportDataDictionary where ReportingFrequency!='Daily'")]
        db.close()
        planta = obj(self.bueno / 'plant.epJSON')
        cal = ev.calendario(66, 3, planta)
        self.assertEqual(cal, [(3, 7, 'friday', 0), (3, 8, 'saturday', 0), (3, 9, 'sunday', 1)])
        ubicacion = ev.perfil(obj(self.bueno / 'ensayo.json'))['ubicacion']
        ev.lector.stream(out / 'eplusout.eso', dd, cal, ubicacion)
        for malo in (ev.calendario(65, 3, planta), ev.calendario(66, 2, planta),
                     cal[:1] + [(3, 8, 'monday', 0)] + cal[2:], cal[:2] + [(3, 9, 'sunday', 0)]):
            with self.assertRaises((ValueError, IndexError)):
                ev.lector.stream(out / 'eplusout.eso', dd, malo, ubicacion)


class Verano(Base):
    """El Dst de cada fecha sale de las reglas de la planta y se exige en SQL, ESO, MTR y eio."""

    def planta(self):
        return obj(self.bueno / 'plant.epJSON')

    def test_fechas_de_2025_y_dst_de_cada_ventana(self):
        planta = self.planta()
        self.assertEqual(ev.verano(planta), (datetime.date(2025, 3, 9), datetime.date(2025, 11, 2)))
        dst = lambda dia, dias: [x[3] for x in ev.calendario(dia, dias, planta)]
        self.assertEqual(dst(1, 1), [0])
        self.assertEqual(dst(66, 3), [0, 0, 1])
        self.assertEqual(dst(129, 3), [1, 1, 1])
        self.assertEqual(dst(306, 2), [1, 0])            # 2 y 3 de noviembre

    def test_regla_desconocida_falla(self):
        def con(**cambios):
            planta = copy.deepcopy(self.planta())
            planta['RunPeriodControl:DaylightSavingTime']['RunPeriodControl:DaylightSavingTime 1'].update(cambios)
            return planta

        for mala in ('Last Sunday in October', '3/9', 'March 9', '6th Sunday in March', '5th Sunday in April',
                     '1st Sunday in Smarch'):
            with self.assertRaises(ValueError, msg=mala):
                ev.verano(con(start_date=mala))
        with self.assertRaises(ValueError):                  # hemisferio sur
            ev.verano(con(start_date='1st Sunday in November', end_date='2nd Sunday in March'))
        with self.assertRaises(ValueError):
            ev.verano(con(otra_clave='x'))
        dos = self.planta()
        dos['RunPeriodControl:DaylightSavingTime']['otra'] = {}
        clima = self.planta()
        clima['RunPeriod']['Run Period 1']['use_weather_file_daylight_saving_period'] = 'Yes'
        for planta in (dos, clima):
            with self.assertRaises(ValueError):
                ev.verano(planta)
        sin = self.planta()
        del sin['RunPeriodControl:DaylightSavingTime']
        self.assertIsNone(ev.verano(sin))
        self.assertEqual([x[3] for x in ev.calendario(129, 3, sin)], [0, 0, 0])

    def rechazado(self, mutar, patron):
        p = self.copia()
        mutar(p / 'run/s/output')
        s.sellar(p)
        m = self.medir(p)
        self.assertFalse(m['controles']['contrato'], m['fallos'])
        self.assertRegex(m['fallos']['contrato'], patron)
        self.assertEqual(ev.lectura_de({'C1': m}, 'C1')['lectura'], 'NO_VALIDO')

    def test_dst_cambiado_en_un_solo_dia_en_el_sql(self):
        for dia, dst in ((2, 1), (3, 0)):
            self.rechazado(lambda out: sql(out.parents[2], f'update Time set Dst={dst} where SimulationDays={dia}'),
                           'Dst del SQL')

    def test_dst_cambiado_en_un_solo_dia_en_el_eso_y_en_el_mtr(self):
        for nombre in ('eplusout.eso', 'eplusout.mtr'):
            self.rechazado(lambda out: (out / nombre).write_text(
                (out / nombre).read_text().replace(',3,9, 1,', ',3,9, 0,')), 'stream timestamp')

    def test_dst_cambiado_en_un_solo_dia_en_el_eio(self):
        for viejo, nuevo in (('03/09,11/02', '03/10,11/02'), ('03/09,11/02', '03/09,11/01'),
                             ('Daylight Saving,Yes', 'Daylight Saving,No'),
                             ('Environment:Daylight Saving', 'Environment:Otra')):
            self.rechazado(lambda out: (out / 'eplusout.eio').write_text(
                (out / 'eplusout.eio').read_text().replace(viejo, nuevo)), 'eio')


class Calentamiento(Base):
    def test_proteccion_en_el_calentamiento_es_valida_y_se_informa(self):
        cuenta = [0]

        def fisica(m):
            v = sim.fisica_fija(m)
            if m.warm:
                cuenta[0] += 1
                if cuenta[0] == 10:
                    v['zone'] = 31.0
            return v

        p = s.armar(Path(tempfile.mkdtemp(dir=self.tmp)) / 'C1', 'C1', fisica=fisica)
        m = self.medir(p)
        self.assertEqual(m['fallos'], {})
        esperado = dict(pasos=192, protecciones=1, pasos_con_proteccion=[11], zona_max=31.0)
        self.assertEqual(m['calentamiento'], esperado)
        lectura = ev.lectura_de({'C1': m}, 'C1')
        self.assertEqual((lectura['lectura'], lectura['calentamiento']), ('ENVOLVENTE_ADMISIBLE', esperado))

    def test_no_llegar_sigue_siendo_no_valido(self):
        cuenta = [0]

        def fisica(m):
            v = sim.fisica_fija(m)
            if m.warm:
                cuenta[0] += 1
                if cuenta[0] == 180:
                    v['zone'] = 31.0
            return v

        p = s.armar(Path(tempfile.mkdtemp(dir=self.tmp)) / 'C1', 'C1', fisica=fisica)
        m = self.medir(p)
        lectura = ev.lectura_de({'C1': m}, 'C1')
        self.assertEqual(lectura['lectura'], 'NO_VALIDO')
        self.assertRegex(m['fallos']['consignas'], 'calentamiento no llego')
        self.assertEqual(lectura['calentamiento']['pasos_con_proteccion'], [181])


class DesfaseDeEarth(Base):
    def test_c2_con_dst_1_no_desplaza_earth_ni_hora_ni_dia(self):
        p = s.armar(Path(tempfile.mkdtemp(dir=self.tmp)) / 'C2', 'C2')
        m = self.medir(p)
        self.assertEqual(m['fallos'], {})
        db = sqlite3.connect((p / 'run/s/output/eplusout.sql').as_uri() + '?mode=ro&immutable=1', uri=True)
        self.assertEqual(db.execute('select distinct Dst from Time').fetchall(), [(1,)])
        agua = [x['aplicadas'][3] for x in obj(p / 'run/s/records.json')['pasos']]
        self.assertAlmostEqual(max(agua), 10.0)                 # C2 sigue en 10 C
        db.close()
        reg = obj(p / 'run/s/records.json')
        u = earth(129)
        self.assertEqual(reg['earth'], [[H, k, u[min(H + (k == 4), 72) - 1]] for H in range(1, 73)
                                        for k in range(1, 5)])
        self.assertEqual([(x['dia'], x['h']) for x in reg['pasos'][::4]],
                         [(d, h) for d in (1, 2, 3) for h in range(1, 25)])
        for x in reg['earth']:                                  # una hora de desfase: rechazado
            x[2] = u[min(x[0] + 1 + (x[1] == 4), 72) - 1]
        s.guardar(p / 'run/s/records.json', reg)
        s.sellar(p)
        shutil.rmtree(p / 'validacion')
        self.assertFalse(self.medir(p)['controles']['utilizacion'])


class Validez(Base):
    def no_valido(self, control, mutar, resellar=True):
        p = self.copia()
        mutar(p)
        if resellar:
            s.sellar(p)
        m = self.medir(p)
        self.assertFalse(m['controles'][control], (control, m['fallos']))
        self.assertEqual(ev.lectura_de({'C1': m}, 'C1')['lectura'], 'NO_VALIDO')
        return m

    def registro(self, fn):
        def mutar(p):
            r = obj(p / 'run/s/records.json')
            fn(r)
            s.guardar(p / 'run/s/records.json', r)
        return mutar

    def test_earth_con_un_paso_adelantado(self):
        def adelantar(r):
            v = [x[2] for x in r['earth']]
            for x, nuevo in zip(r['earth'], v[1:] + v[-1:]):
                x[2] = nuevo
        self.no_valido('utilizacion', self.registro(adelantar))

    def test_accion_decision_o_consigna_alteradas(self):
        self.no_valido('consignas', self.registro(lambda r: r['pasos'][100]['accion'].__setitem__(0, 0.75)))
        self.no_valido('consignas', self.registro(lambda r: r['decisiones'][30]['final'].__setitem__(2, 11.0)))
        self.no_valido('consignas', self.registro(lambda r: r['pasos'][100]['aplicadas'].__setitem__(0, 950.0)))
        self.no_valido('consignas', self.registro(lambda r: r['pasos'][100].update(sup='PROTECCION')))
        self.no_valido('consignas', self.registro(lambda r: r.update(tomados_iniciales=[1])))

    def test_cobertura_contrato_y_tamanos(self):
        self.no_valido('cobertura', lambda p: sql(
            p, "delete from ReportData where TimeIndex in (select TimeIndex from Time where SimulationDays=2 "
               "and Hour=1 and Minute=15 and Interval=15)"))
        self.no_valido('contrato', lambda p: (p / 'run/s/output/eplusout.eso').write_text(
            (p / 'run/s/output/eplusout.eso').read_text().replace('2,2,3,8, 0,', '2,2,3,9, 0,', 1)))
        self.no_valido('tamanos_completos', lambda p: sql(
            p, "delete from ComponentSizes where CompType='PlantLoop'"))
        self.no_valido('tamanos_completos', lambda p: sql(
            p, "update ComponentSizes set Value=Value*1.01 where CompName='CHILLED WATER LOOP SECONDARY PUMP' "
               "and Description='Design Power Consumption'"))

    def test_severe_salidas_y_cadena(self):
        self.no_valido('severe', lambda p: (p / 'run/s/output/eplusout.err').open('a').write('   ** Severe  ** x\n'))
        self.no_valido('salidas', lambda p: s.guardar(p / 'run/s.exit.json', dict(exit_code=1)))
        self.no_valido('cadena', lambda p: (p / 'run/s/result.json').open('a').write(' '), resellar=False)

    def test_simhvac_zona_y_caudal_ya_no_invalidan(self):
        self.assertEqual(set(ev.VALIDEZ) & {'simhvac', 'zona', 'caudal'}, set())


class Admisibilidad(Base):
    def caso(self, criterio, horas, mutar):
        m = copy.deepcopy(self.m)
        mutar(m)
        lectura, fallos, info = ev.admisibilidad(m, U)
        esperado = ('ENVOLVENTE_A_REVISAR', {criterio: horas}) if horas else ('ENVOLVENTE_ADMISIBLE', {})
        self.assertEqual((lectura, fallos), esperado, criterio)
        return info

    def hora(self, serie, i, valor):
        return lambda m: m['horas'][serie].__setitem__(i, valor)

    def test_cada_criterio_en_las_48_h_y_no_antes(self):
        for serie, malo, criterio in (('it', 27.01, 'it'), ('it', 17.99, 'it'), ('rh_inlet', 50.1, 'hr'),
                                      ('dew', 15.1, 'rocio'), ('dew', -9.1, 'rocio'), ('zona_max', 29.0, 'zona'),
                                      ('supply', 11.31 + 4.5, 'suministro')):
            self.caso(criterio, [31], self.hora(serie, 30, malo))
            if criterio != 'suministro':
                self.caso(criterio, None, self.hora(serie, 23, malo))
        for serie, borde in (('it', 27.0), ('it', 18.0), ('rh_inlet', 50.0), ('dew', 15.0), ('zona_max', 28.999)):
            self.caso(None, None, self.hora(serie, 30, borde))

    def test_suministro_se_exige_desde_que_se_alcanza_una_sola_vez(self):
        def nunca(m):
            m['horas']['supply'] = [x + 1 for x in m['horas']['set_air']]

        self.caso('suministro', list(range(25, 73)), nunca)

        def tarde(m):
            nunca(m)
            m['horas']['supply'][0] = m['horas']['set_air'][0]
        self.caso('suministro', list(range(25, 73)), tarde)

    def test_proteccion_simhvac_y_caudales(self):
        def proteger(i):
            return lambda m: m['pasos']['sup'].__setitem__(i, 'PROTECCION')

        info = self.caso('proteccion', [26], proteger(100))
        self.assertEqual(info['activaciones_ems'], 1)
        self.caso('proteccion', None, proteger(95))
        self.caso('simhvac', list(range(25, 73)), lambda m: m['controles'].update(simhvac=False))
        self.caso('caudal', [26], lambda m: m['pasos']['fan'].__setitem__(100, m['vav']))
        self.caso('caudal', [26], lambda m: m['pasos']['cond'].__setitem__(100, m['cond_max_lazo']))
        self.assertGreater(self.m['vav'], 1500)
        self.assertGreater(self.m['cond_max_lazo'], 2400)

    def test_horas_y_grados_hora_informados(self):
        def mal(m):
            m['horas']['it'][30], m['horas']['it'][31], m['horas']['rh_inlet'][40] = 29.0, 17.0, 55.0
            for i in range(100, 104):
                m['pasos']['zona'][i] = m['pasos']['zona_max'][i] = 30.0

        m = copy.deepcopy(self.m)
        mal(m)
        info = ev.admisibilidad(m, U)[2]
        self.assertEqual((info['horas_it_fuera'], info['Kh_it_fuera'], info['horas_hr_sobre_50']), (2, 3.0, 1))
        self.assertEqual((info['horas_zona_sobre_29'], info['Kh_zona_sobre_29']), (1.0, 1.0))


class Proteccion(Base):
    def test_episodio_con_proteccion_es_valido_y_a_revisar(self):
        p = s.armar(Path(tempfile.mkdtemp(dir=self.tmp)) / 'C1', 'C1', fisica=caliente)
        m = self.medir(p)
        self.assertEqual({c: m['fallos'].get(c) for c in ev.VALIDEZ if not m['controles'][c]}, {})
        lectura = ev.lectura_de({'C1': m}, 'C1')
        self.assertEqual(lectura['lectura'], 'ENVOLVENTE_A_REVISAR')
        self.assertEqual(set(lectura['fallos']), {'proteccion', 'recuperacion', 'zona', 'caudal'})
        por_estado = lectura['info']['por_estado']
        self.assertEqual(por_estado['PROTECCION']['pasos'], 1)
        self.assertGreater(por_estado['RECUPERACION']['energia_J'], 0)
        self.assertEqual(sum(v['pasos'] for v in por_estado.values()), 192)


class Recuperacion(Base):
    """Una recuperacion heredada de las 24 h previas no puede leerse como admisible."""

    def episodio(self, paso, bomba):
        """Contrato real y replica de P_1: proteccion en `paso` (0: ninguna) y la bomba leyendo como mucho `bomba`."""
        c = es.Contrato(U, es.LazoAbierto(U, 'C1'), T=4, horas=72)
        estado = [900.0, 400.0, 11.0, 5.6]
        accion = c.accion_para(estado)
        sup, aplicadas = [], []
        for i in range(1, 289):
            aplicada = p1_de_la_planta(estado, accion or [0.0] * 4, 31.0 if i == paso else 23.0)
            estado = [aplicada[0], min(aplicada[1], bomba), aplicada[2], aplicada[3]]
            r = c.paso(aplicada, estado, medida())
            accion = r['accion']
            sup.append(r['sup'])
            aplicadas.append(aplicada)
        m = copy.deepcopy(self.m)
        m['pasos'].update(sup=sup, fan=[a[0] for a in aplicadas], cond=[a[1] for a in aplicadas])
        return m, aplicadas

    def bombas(self):
        return {'5000': 5000.0, 'lazo': self.m['cond_max_lazo']}

    def test_proteccion_en_cada_paso_previo(self):
        falsos, solo = {}, {}
        for nombre, bomba in self.bombas().items():
            falsos[nombre], solo[nombre] = [], []
            for paso in range(97):                      # 0 = sin proteccion
                m, _ = self.episodio(paso, bomba)
                lectura, fallos, _ = ev.admisibilidad(m, U)
                heredada = 'RECUPERACION' in m['pasos']['sup'][96:]
                if not heredada:                        # sin proteccion, o recuperada antes de la hora 25
                    self.assertEqual((lectura, fallos), ('ENVOLVENTE_ADMISIBLE', {}), (nombre, paso))
                elif lectura == 'ENVOLVENTE_ADMISIBLE':
                    falsos[nombre].append(paso)
                if set(fallos) == {'recuperacion'}:
                    solo[nombre].append(paso)
        print('\nfalsos admisibles:', {k: len(v) for k, v in falsos.items()})
        self.assertEqual(falsos, {'5000': [], 'lazo': []})
        self.assertEqual(solo, {'5000': list(range(51, 80)), 'lazo': list(range(68, 94))})

    def test_el_caso_del_paso_79(self):
        m, aplicadas = self.episodio(79, 5000.0)
        rec = [i for i in range(96, 288) if m['pasos']['sup'][i] == 'RECUPERACION']
        altas = [aplicadas[i][1] for i in rec if aplicadas[i][1] > 2400]
        self.assertEqual((len(rec), len(altas), max(altas)), (29, 8, 3200.0))

    def test_ningun_paso_normal_evaluable_fuera_de_la_envolvente(self):
        topes = [U['envolvente'][n] for n in es.NOMBRES]
        for nombre, bomba in self.bombas().items():
            for paso in range(289):
                m, aplicadas = self.episodio(paso, bomba)
                for i in range(96, 288):
                    if m['pasos']['sup'][i] == 'NORMAL':
                        self.assertTrue(all(lo - 1e-9 <= x <= hi + 1e-9 for x, (lo, hi) in zip(aplicadas[i], topes)),
                                        (nombre, paso, i + 1, aplicadas[i]))


class Lecturas(unittest.TestCase):
    def medicion(self, valida=True, **cambios):
        n = 72
        m = dict(controles={c: valida for c in ev.VALIDEZ}, vav=1600.0, cond_max_lazo=3250.0, latencia_ms=[1.0],
                 horas=dict(it=[22.0] * n, rh_inlet=[44.0] * n, dew=[9.0] * n, zona_max=[23.0] * n,
                            supply=[11.0] * n, set_air=[11.0] * n),
                 pasos=dict(sup=['NORMAL'] * 288, zona=[23.0] * 288, zona_max=[23.0] * 288, it=[22.0] * 288, rh=[44.0] * 288, fan=[900.0] * 288,
                            cond=[400.0] * 288, energia={c: [1.0] * 288 for c in ev.COMPONENTES}), decisiones=[])
        m['controles'].update(simhvac=True, zona=True, caudal=True)
        for k, v in cambios.items():
            m['horas'][k] = v
        return m

    def test_secuencia_y_parada(self):
        bien, mal, nulo = self.medicion(), self.medicion(it=[30.0] * 72), self.medicion(valida=False)
        self.assertEqual([ev.lectura_de({'C1': x}, 'C1')['lectura'] for x in (bien, mal, nulo)],
                         ['ENVOLVENTE_ADMISIBLE', 'ENVOLVENTE_A_REVISAR', 'NO_VALIDO'])
        self.assertTrue(ev.puede_seguir({}, 'C1'))
        self.assertTrue(ev.puede_seguir({'C1': mal}, 'C2'))
        self.assertFalse(ev.puede_seguir({'C1': nulo}, 'C2'))
        self.assertFalse(ev.puede_seguir({}, 'C2'))
        self.assertTrue(ev.puede_seguir({'C1': bien, 'C2': bien}, 'C3'))
        for par in ((bien, mal), (mal, bien), (bien, nulo)):
            self.assertFalse(ev.puede_seguir(dict(zip(('C1', 'C2'), par)), 'C3'))
        self.assertFalse(ev.puede_seguir({'C1': bien, 'C2': bien, 'C3': bien}, 'C3'))
        for m, parar in (({'C1': bien}, False), ({'C1': nulo}, True), ({'C1': mal, 'C2': mal}, True),
                         ({'C1': bien, 'C2': bien}, False)):
            r = ev.lectura_de(m, list(m)[-1])
            self.assertEqual((r['parar'], r['F7C_READY'], r['fiabilidad']),
                             (parar, False, 'NUMERICALLY_INCONCLUSIVE'))

    def test_c3_no_sigue_con_recuperacion_evaluable_en_c1_o_c2(self):
        bien, heredada = self.medicion(), self.medicion()
        heredada['pasos']['sup'][96] = 'RECUPERACION'
        self.assertTrue(ev.puede_seguir({'C1': heredada}, 'C2'))
        for par in ((heredada, bien), (bien, heredada)):
            self.assertFalse(ev.puede_seguir(dict(zip(('C1', 'C2'), par)), 'C3'))

    def test_c3_siempre_usa_el_tramo_de_c2(self):
        self.assertEqual(ev.ensayo_de('C3'),
                         dict(nombre='C3', T=4, controlador='rbc', dia_inicial=129, dias=3, tramo='C2'))
        self.assertFalse(hasattr(ev, 'elegir_tramo'))

    def test_diagnostico_por_canal_de_c3(self):
        base = [900, 400, 11.0, 5.6]
        dec = lambda hora, previa, propuesta, final, seg=False, tomados=(): dict(
            hora=hora, previa=previa, propuesta=propuesta, final=final, seguridad=seg, tomados=list(tomados))
        m = self.medicion()
        m['decisiones'] = [
            dec(10, base, base, [1000, 500, 11.5, 6.1]),                          # previa a las 48 h: no cuenta
            dec(25, base, [800, 400, 11.25, 5.6], [900, 400, 11.25, 5.6]),
            dec(26, base, [1000, 450, 11.0, 5.6], [1000, 450, 11.0, 5.6], True),
            dec(27, base, [1000, 450, 11.0, 5.6], [900, 400, 11.0, 5.6], False, (0, 1, 2, 3))]
        fan = ev.canales(m, U)['fan']
        self.assertEqual(fan, dict(decisiones=2, en_manos_del_supervisor=1, en_el_limite_pct=50.0,
                                   recortadas_pct=50.0, sin_cambio_pct=50.0, con_seguridad_pct=50.0))


if __name__ == '__main__':
    unittest.main(verbosity=2)
