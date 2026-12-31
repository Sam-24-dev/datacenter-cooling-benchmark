"""Clima por ensayo, tamanos, prefijo, etapas, mediciones y lecturas de la seccion 11. Sin motor."""
import copy
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from comun import G7, LAB, U, obj
import control_c
import evaluar_c as ev
import apoyo_transferencia as f8
import expediente
import motor as sim
import sintetico as s
import transferencia as tr

setUpModule = f8.tres_ensayos

TORRE = ('   ** Warning ** CoolingTower:VariableSpeed "CENTRIFUGAL FAN CYCLING OPEN COOLING TOWER 40.2 GPM/HP" - '
         'Tower range temperature is outside model boundaries at 0.94.\n   **   ~~~   **  ...Valid range = 1.11 to 22.22. '
         'Occurrence info = RUN PERIOD 1, 03/08 00:30 - 00:45')
CAUDAL = ('   ** Warning ** CoolingTower:VariableSpeed "CENTRIFUGAL FAN CYCLING OPEN COOLING TOWER 40.2 GPM/HP" - '
          'Water flow rate ratio is outside model boundaries at 9.00E-002.')
SIMHVAC = ('   ** Warning ** SimHVAC: Maximum iterations (20) exceeded for all HVAC loops, at RUN PERIOD 1, '
           '03/08 05:00 - 05:15')


def sql(p, sentencia):
    db = sqlite3.connect(p / 'run/s/output/eplusout.sql')
    db.execute(sentencia)
    db.commit()
    db.close()


class Base(unittest.TestCase):
    """C1 sintetico como control; T1 y T2 buenos preparados una vez."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='g7-f8-'))
        previo = tr.C1
        cls.addClassCleanup(lambda: (setattr(tr, 'C1', previo), shutil.rmtree(cls.tmp)))
        f8.c1_sintetico(cls.tmp)
        cls.t1 = s.armar(cls.tmp / 'T1', 'T1', base=cls.tmp)
        cls.l1 = f8.evaluar(cls.tmp, 'T1')

    def copia(self, *nombres, evaluado=False):
        """Base nueva con copias de los ensayos pedidos, sin evaluar salvo que se pida."""
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        for n in nombres:
            shutil.copytree(self.tmp / n, base / n)
            if not evaluado:
                shutil.rmtree(base / n / 'validacion')
                (base / n / 'medicion.json').unlink()
                (base / n / 'lectura.json').unlink()
        return base

    def armar(self, base, nombre, **kw):
        return s.armar(base / nombre, nombre, base=base, **kw)


class Plan(unittest.TestCase):
    def test_lista_cerrada_dias_y_climas(self):
        self.assertEqual(tr.ENSAYOS, ('T1', 'T2', 'T3'))
        esperado = {'T1': ('GYE', 400), 'T2': ('SGP', 300), 'T3': ('GYE', 300)}
        for n, (clima, cond) in esperado.items():
            e = ev.ensayo_de(n)
            self.assertEqual(e, dict(nombre=n, T=4, controlador='lazo_abierto', dia_inicial=66, dias=3, tramo=n,
                                     clima=clima))
            lazo = control_c.controlador('lazo_abierto', U, n)
            previas = lazo.decidir([{}] * 23, [0] * 4)[0]        # decision de la hora 24
            primera = lazo.decidir([{}] * 24, [0] * 4)[0]        # al cierre de la hora 24: rige en la 25
            self.assertEqual(previas, [900, 400, 15.5, 8.0])
            self.assertEqual(primera, [900, cond, 15.5, 8.0])

    def test_nada_de_singapur_fijo_en_el_camino_de_guayaquil(self):
        fuentes = {n: (G7 / n).read_text(encoding='utf8') for n in
                   ('control_c.py', 'lector.py', 'estados.py')}
        for n, texto in fuentes.items():
            for marca in ('Singapore-Changi', '103.98', '486980'):
                self.assertNotIn(marca, texto, n)
        with self.assertRaises(KeyError):
            control_c.clima_de(U, dict(nombre='T1'))             # un ensayo F8 sin clima no cae en Singapur


class Etapas(Base):
    def test_prefijo_comun_y_etapa_2_desde_el_paso_97(self):
        base = self.copia()
        p = self.armar(base, 'T2')
        pasos = obj(p / 'run/s/records.json')['pasos']
        self.assertEqual({x['aplicadas'][1] for x in pasos[:96]}, {400})
        self.assertEqual({x['aplicadas'][1] for x in pasos[96:]}, {300})
        for real, pedido in zip(pasos[96]['aplicadas'], [900, 300, 15.5, 8.0]):     # accion en float32
            self.assertAlmostEqual(real, pedido, delta=1e-7)
        horas = [pasos[4 * h]['aplicadas'] for h in range(10)]
        self.assertEqual(horas[0], [900, 400, 11, 5.6])
        self.assertAlmostEqual(horas[9][2], 15.5)
        self.assertAlmostEqual(horas[5][3], 8.0)
        l = f8.evaluar(base, 'T2')
        self.assertEqual((l['lectura'], l['motivos']), ('ACEPTADO', {}))
        m = obj(p / 'medicion.json')
        self.assertTrue(all(m['controles'].values()), m['fallos'])
        self.assertEqual(obj(p / 'ensayo.json')['clima'], 'SGP')

    def test_consigna_de_300_una_hora_antes_o_despues(self):
        for desde in (24, 26):
            mal = copy.deepcopy(U)
            mal['lazo_abierto']['T2']['desde_hora'] = desde
            base = self.copia()
            p = self.armar(base, 'T2', umbrales=mal)
            l = f8.evaluar(base, 'T2')
            fallos = obj(p / 'medicion.json')['fallos']
            self.assertEqual(l['lectura'], 'SIN_RESOLVER', desde)
            self.assertLessEqual({'etapas', 'consignas'}, set(l['motivos']), (desde, fallos))
            self.assertEqual('prefijo' in l['motivos'], desde == 24, fallos)


class Prefijo(Base):
    def test_una_fila_alterada(self):
        for campo, cambiar in (('api', lambda f: f['api'].update(inlet=f['api']['inlet'] + 0.5)),
                               ('estado', lambda f: f['estado'].__setitem__(0, 901.0)),
                               ('accion', lambda f: f['accion'].__setitem__(1, 0.75)),
                               ('indices', lambda f: f.update(k=4))):
            base = self.copia()
            p = self.armar(base, 'T2')
            reg, ref = obj(p / 'run/s/records.json'), obj(tr.C1 / 'run/s/records.json')
            cambiar(reg['pasos'][40])
            difs = tr.prefijo(reg, ref)
            self.assertTrue(difs and {d[0] for d in difs} == {41}, (campo, difs[:3]))

    def test_dentro_de_tolerancia_no_es_diferencia_y_la_fila_97_no_cuenta(self):
        ref = obj(tr.C1 / 'run/s/records.json')
        reg = copy.deepcopy(ref)
        reg['pasos'][40]['api']['inlet'] += 0.0005
        reg['pasos'][96]['aplicadas'][1] = 300.0
        self.assertEqual(tr.prefijo(reg, ref), [])

    def test_prefijo_distinto_en_la_evaluacion_es_sin_resolver(self):
        base = self.copia()

        def otra(m):
            v = sim.fisica_fija(m)
            if not m.warm and m.d == 0 and (m.h, m.k) == (3, 1):
                v['inlet'] += 0.5
            return v

        self.armar(base, 'T2', fisica=otra)
        l = f8.evaluar(base, 'T2')
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['prefijo']))


class Lecturas(Base):
    def t2(self, fisica=sim.fisica_fija, aviso=None):
        base = self.copia()
        p = self.armar(base, 'T2', fisica=fisica)
        if aviso:
            f8.avisar(p, aviso)
        return f8.evaluar(base, 'T2'), obj(p / 'medicion.json')

    def despues(self, **cambios):
        def fisica(m):
            v = sim.fisica_fija(m)
            if not m.warm and m.d == 1 and (m.h, m.k) == (6, 1):
                v.update(cambios)
            return v
        return fisica

    def test_control_400_de_guayaquil(self):
        self.assertEqual((self.l1['lectura'], self.l1['motivos'], self.l1['parar']), ('CONTROL_OK', {}, False))

    def test_caudal_que_no_llega_a_300(self):
        def fisica(m):
            v = sim.fisica_fija(m)
            if not m.warm and m.d == 1:
                v['pump_cap'] = 299.0
            return v

        l, m = self.t2(fisica)
        self.assertEqual((l['lectura'], list(l['motivos']), l['parar']), ('DESCARTADO', ['falta_caudal'], True))
        self.assertEqual(m['transferencia']['caudal']['pasos_con_falta'], 96)
        self.assertEqual(m['transferencia']['caudal']['real_min'], 299.0)

    def test_aviso_de_caudal_fuera_de_rango(self):
        l, _ = self.t2(aviso=CAUDAL)        # sin fecha no se sabe si es de las horas 25-72
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['aviso_relevante']))

    def test_simhvac(self):
        l, m = self.t2(aviso=SIMHVAC)
        self.assertEqual((l['lectura'], list(l['motivos'])), ('DESCARTADO', ['simhvac']))
        self.assertEqual(m['transferencia']['simhvac']['incidencias'], 1)

    def test_zona_de_29(self):
        l, m = self.t2(self.despues(zone=29.0))
        self.assertEqual((l['lectura'], list(l['motivos'])), ('DESCARTADO', ['zona']))
        self.assertEqual(m['transferencia']['margen']['pasos_zona_29'], 1)

    def test_it_hr_rocio_suministro_y_proteccion(self):
        for criterio, cambios in (('it', dict(inlet=60.0)), ('hr', dict(rh_inlet=300.0)),
                                  ('rocio', dict(dew=100.0)), ('suministro', dict(supply=30.0))):
            l, _ = self.t2(self.despues(**cambios))
            self.assertEqual((l['lectura'], list(l['motivos'])), ('DESCARTADO', [criterio]))
        l, _ = self.t2(self.despues(zone=31.0))
        self.assertEqual(l['lectura'], 'DESCARTADO')
        self.assertLessEqual({'proteccion', 'recuperacion', 'zona'}, set(l['motivos']))

    def test_extrapolacion_nueva_de_torre_solo_a_300(self):
        l, m = self.t2(aviso=TORRE)
        self.assertEqual((l['lectura'], list(l['motivos'])), ('SIN_RESOLVER', ['torre_nueva']))
        self.assertEqual(m['transferencia']['avisos']['torre'], ['rango'])

    def test_la_misma_extrapolacion_en_el_control_no_cuenta(self):
        base = self.copia('T1')
        f8.avisar(base / 'T1', TORRE)
        f8.evaluar(base, 'T1')
        p = self.armar(base, 'T3')
        f8.avisar(p, TORRE)
        l = f8.evaluar(base, 'T3')
        self.assertEqual((l['lectura'], l['motivos']), ('ACEPTADO', {}))

    def test_control_que_falla_deja_sin_resolver(self):
        base = self.copia()

        def caliente(m):
            v = sim.fisica_fija(m)
            if not m.warm and m.d == 1:
                v['zone'] = 29.0
            return v

        self.armar(base, 'T1', fisica=caliente)
        l = f8.evaluar(base, 'T1')
        self.assertEqual((l['lectura'], l['parar']), ('SIN_RESOLVER', True))
        self.assertIn('zona', l['motivos'])

    def test_cadena_rota_es_sin_resolver_aunque_haya_descarte(self):
        base = self.copia()
        p = self.armar(base, 'T2', fisica=self.despues(zone=29.0))
        (p / 'run/s/result.json').open('a').write(' ')
        l = f8.evaluar(base, 'T2')
        self.assertEqual(l['lectura'], 'SIN_RESOLVER')
        self.assertIn('cadena', l['motivos'])

    def test_lectura_final(self):
        ok = dict(T1='CONTROL_OK', T2='ACEPTADO', T3='ACEPTADO')
        self.assertEqual(tr.final(ok), 'ACEPTADO')
        self.assertIsNone(tr.final(dict(T1='CONTROL_OK', T2='ACEPTADO')))
        self.assertEqual(tr.final(dict(T1='CONTROL_OK', T2='DESCARTADO')), 'DESCARTADO')
        self.assertEqual(tr.final(dict(ok, T3='DESCARTADO', T2='SIN_RESOLVER')), 'DESCARTADO')
        self.assertEqual(tr.final(dict(ok, T3='SIN_RESOLVER')), 'SIN_RESOLVER')
        self.assertEqual(tr.final(dict(T1='SIN_RESOLVER')), 'SIN_RESOLVER')


class Mediciones(Base):
    def test_lo_que_pide_la_seccion_11(self):
        base = self.copia()
        p = self.armar(base, 'T2')
        f8.evaluar(base, 'T2')
        t = obj(p / 'medicion.json')['transferencia']
        self.assertEqual(set(t), {'caudal', 'condensador_C', 'energia_J', 'carga_falsa_J', 'exposicion_it', 'margen',
                                  'seguimiento', 'simhvac', 'avisos', 'dominio_torre', 'tamanos', 'torre', 'novedades',
                                  'torre_control', 'etapas'})
        self.assertEqual((t['caudal']['pedido_min'], t['caudal']['pedido_max'], t['caudal']['pasos_con_falta']),
                         (300, 300, 0))
        self.assertEqual(set(t['energia_J']), {'25-72', '25-32', '33-72', '1-72'})
        self.assertEqual(set(t['energia_J']['25-72']), set(ev.COMPONENTES))
        e = t['energia_J']
        for c in ev.COMPONENTES:
            self.assertAlmostEqual(e['25-72'][c], e['25-32'][c] + e['33-72'][c], delta=1e-6 * abs(e['25-72'][c]) + 1)
        self.assertEqual(len(t['tamanos']['tabla']), 54)
        self.assertEqual(set(t['dominio_torre']['fuera_25_72']), {'wb', 'approach', 'rango'})


class Acreditacion(Base):
    def test_medicion_alterada_no_se_acredita(self):
        base = self.copia('T1', evaluado=True)
        tr.previos(base, 'T2')
        m = obj(base / 'T1/medicion.json')
        m['energias']['chiller'] *= 1.1
        s.guardar(base / 'T1/medicion.json', m)
        with self.assertRaisesRegex(RuntimeError, 'T1.*energias'):
            tr.previos(base, 'T2')

    def test_fuera_de_secuencia_y_c1_alterado(self):
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        with self.assertRaisesRegex(RuntimeError, 'T1'):
            tr.previos(base, 'T2')
        original = (tr.C1 / 'lectura.json').read_bytes()
        self.addCleanup((tr.C1 / 'lectura.json').write_bytes, original)
        l = obj(tr.C1 / 'lectura.json')
        l['lectura'] = 'ENVOLVENTE_A_REVISAR'
        s.guardar(tr.C1 / 'lectura.json', l)
        with self.assertRaisesRegex(RuntimeError, 'C1'):
            tr.previos(base, 'T1')


class FalsosGuayaquil(unittest.TestCase):
    """Copias del C1 sintetico relabeladas como Guayaquil (mismas senales de motor, tamanos identicos)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='g7-f8-'))
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        previo = tr.C1
        cls.addClassCleanup(setattr, tr, 'C1', previo)
        f8.c1_sintetico(cls.tmp)
        cls.bueno = f8.falso_guayaquil(cls.tmp)

    def medir(self, mutar=None):
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        shutil.copytree(self.bueno, base / 'T1')
        if mutar:
            mutar(base / 'T1')
            s.sellar(base / 'T1')
        l = f8.evaluar(base, 'T1')
        return l, obj(base / 'T1/medicion.json')

    def test_copia_de_c1_como_guayaquil_es_control_ok(self):
        l, m = self.medir()
        self.assertEqual((l['lectura'], l['motivos']), ('CONTROL_OK', {}), m['fallos'])
        self.assertTrue(all(m['controles'].values()), m['fallos'])
        real = obj(tr.C1 / 'medicion.json')
        self.assertEqual(m['energias'], real['energias'])

    def escalar(self, factor, donde="CompName='CHILLED WATER LOOP SECONDARY PUMP' and "
                                    "Description='Design Power Consumption'"):
        return lambda p: sql(p, f'update ComponentSizes set Value=Value*{factor} where {donde}')

    def test_tamanos_05_pasa_y_15_para(self):
        for factor in (1.005, 0.995):
            l, m = self.medir(self.escalar(factor))
            self.assertEqual((l['lectura'], m['controles']['tamanos_valores'],
                              m['controles']['tamanos_completos']), ('CONTROL_OK', True, True), m['fallos'])
        for factor, donde in ((1.015, "CompName='CHILLED WATER LOOP SECONDARY PUMP' and "
                                      "Description='Design Power Consumption'"),
                              (1.015, "CompName='CONDENSER WATER LOOP' and Description='Plant Loop Volume'"),
                              (0.985, "CompType='CoolingTower:VariableSpeed' and Description='Nominal Capacity'")):
            l, m = self.medir(self.escalar(factor, donde))
            self.assertEqual((l['lectura'], l['parar'], m['controles']['tamanos_valores']),
                             ('SIN_RESOLVER', True, False), donde)
            self.assertEqual(len([f for f in m['transferencia']['tamanos']['tabla'] if f[-1] > 0.01]), 1)

    def test_un_cero_que_deja_de_serlo(self):
        l, m = self.medir(lambda p: sql(p, "update ComponentSizes set Value=0.001 where Value=0"))
        self.assertEqual((l['lectura'], m['controles']['tamanos_valores']), ('SIN_RESOLVER', False))

    def test_singapur_no_admite_05_por_ciento(self):
        ref = tr.C1 / 'run/s'
        base = Path(tempfile.mkdtemp(dir=self.tmp))
        shutil.copytree(ref / 'output', base / 'output')
        s.guardar(base / 'effective.json', dict(output='output'))
        db = sqlite3.connect(base / 'output/eplusout.sql')
        db.execute("update ComponentSizes set Value=Value*1.005 where Description='Nominal Capacity'")
        db.commit()
        db.close()
        _, fuera = tr.comparar_tamanos(base, ref, U['climas']['SGP']['tamanos_rel'])
        self.assertEqual(len(fuera), 1)
        self.assertEqual(tr.comparar_tamanos(base, ref, U['climas']['GYE']['tamanos_rel'])[1], [])

    def clima_malo(self, mutar):
        l, m = self.medir(mutar)
        self.assertEqual(l['lectura'], 'SIN_RESOLVER', m['fallos'])
        self.assertFalse(m['controles']['clima'], m['fallos'])
        return m

    def test_ubicacion_equivocada(self):
        def eio(p):
            out = p / 'run/s/output/eplusout.eio'
            out.write_text(out.read_text().replace(s.linea_eio('GYE').split('\n')[1],
                                                   s.linea_eio('SGP').split('\n')[1]))
        self.clima_malo(eio)

        def eso(p):
            out = p / 'run/s/output/eplusout.eso'
            out.write_text(out.read_text().replace(s.linea_eso('GYE'), s.linea_eso('SGP')))
        l, m = self.medir(eso)
        self.assertEqual(l['lectura'], 'SIN_RESOLVER')
        self.assertIn('stream environment', m['fallos']['contrato'])

    def test_clima_cruzado(self):
        def cruzar(p):
            sgp = LAB / 'climas' / (f8.SGP + '.epw')
            shutil.copyfile(sgp, p / 'run/s' / (f8.GYE + '.epw'))
        self.clima_malo(cruzar)

        def otro_archivo(p):
            shutil.copyfile(LAB / 'climas' / (f8.SGP + '.epw'), p / 'run/s' / (f8.SGP + '.epw'))
        self.clima_malo(otro_archivo)

    def test_epw_o_stat_con_otra_huella(self):
        for rel in ('run/s/' + f8.GYE + '.epw', 'run/s/' + f8.GYE + '.stat'):
            self.clima_malo(lambda p: (p / rel).open('ab').write(b' '))

    def test_preparar_rechaza_un_epw_con_otra_huella(self):
        previo = U['climas']['GYE']['epw']
        ev.UMBRALES['climas']['GYE']['epw'] = '0' * 64
        self.addCleanup(ev.UMBRALES['climas']['GYE'].__setitem__, 'epw', previo)
        with self.assertRaisesRegex(RuntimeError, 'huella'):
            expediente.preparar('T1', Path(tempfile.mkdtemp(dir=self.tmp)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
