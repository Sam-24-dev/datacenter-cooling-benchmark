"""Derivar la planta, preparar un episodio, diagnosticar el equipo y comprobar originales. Todo con archivos sinteticos."""
import contextlib
import csv
import hashlib
import http.client
import io
import json
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest import mock

from comun import A, EARTH, U, obj
import evaluar_c
import expediente
sys.path.insert(0, str(A / 'scripts'))
import derivar_planta as dp         # noqa: E402
import diagnostico                  # noqa: E402
import preparar_episodio as pe      # noqa: E402
import verificar_fuentes as vf      # noqa: E402

sha = lambda data: hashlib.sha256(data).hexdigest()
DDY = '''! DDY SINTETICO: no describe ningun lugar real
Site:Location,
  Lugar Sintetico,   !- Nombre
  1.50, 100.00, 8.00, 6.00;   !- latitud, longitud, zona y altura
SizingPeriod:DesignDay,
  Lugar Ann Htg 99.6% Condns DB, 1, 21, WinterDesignDay, 20.0, 0.0, DefaultMultipliers, ,  !- hasta el modificador
  Wetbulb, 20.0, , , , , 101000., 2.0, 330, No, No, No, ASHRAEClearSky, , , , , 0.00;
SizingPeriod:DesignDay,
  Lugar Ann Clg .4% Condns DB=>MWB, 5, 21, SummerDesignDay, 30.0, 6.0, DefaultMultipliers, ,
  Wetbulb, 25.0, , , , 2.5, 101000., 3.0, 30, No, No, No, ASHRAETau2017, , , 0.500, 2.000;
SizingPeriod:DesignDay,
  Lugar Ann Clg 1% Condns DB=>MWB, 5, 21, SummerDesignDay, 29.0;
'''


def original():
    """Planta sintetica: solo los objetos que el programa toca y uno que no debe tocar."""
    return {
        'Curve:Intacta': {'CURVA SINTETICA': dict(x=1.5)},
        'EnergyManagementSystem:Program': {'P_1': dict(lines=[dict(program_line='SET X = 1')]),
                                           'P_2': dict(lines=[dict(program_line='SET ITE_rate = @RandomUniform 0 1')])},
        'EnergyManagementSystem:ProgramCallingManager': {'P1': dict(programs=[dict(program_name='P_2')])},
        'Generator:WindTurbine': {f'WT{i}': dict(annual_local_average_wind_speed=6.4, rated_power=1) for i in (1, 2, 3)},
        'Output:EnergyManagementSystem': {'O': dict(ems_runtime_language_debug_output_level='ErrorsOnly')},
        'Output:Meter:MeterFileOnly': {f'Output:Meter:MeterFileOnly {i}': dict(key_name=str(i)) for i in (1, 2, 3)},
        'Output:Variable': {'V': dict(key_value='*')},
        'RunPeriod': {'Run Period 1': dict(
            begin_day_of_month=1, begin_month=1, begin_year=2024, day_of_week_for_start_day='Sunday', end_day_of_month=31,
            end_month=12, end_year=2024, use_weather_file_daylight_saving_period='No')},
        'RunPeriodControl:DaylightSavingTime': {'R': {}},
        'Schedule:Constant': {'ITE_Set': dict(hourly_value=0.45), 'CRAH_T_Set': dict(hourly_value=0.5)},
        'Site:Location': {'Otro lugar': dict(latitude=-30.0)},
        'SizingPeriod:DesignDay': {'otro dia': dict(month=7)},
        'Timestep': {'Timestep 1': dict(number_of_timesteps_per_hour=1)}}


class Base(unittest.TestCase):
    """Carpeta con originales sinteticos y las huellas del programa cambiadas por las suyas."""

    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory(prefix='g7-planta-')))
        self.fuentes = self.d / 'fuentes'
        self.fuentes.mkdir()
        datos = {dp.BASE: json.dumps(original(), indent=4).encode(), dp.DDY: DDY.encode()}
        for n, data in datos.items():
            (self.fuentes / n).write_bytes(data)
        self.enterContext(mock.patch.dict(dp.ENTRADAS, {n: sha(x) for n, x in datos.items()}))
        self.enterContext(mock.patch.dict(dp.CONOCIDAS, clear=True))


class Derivar(Base):
    def test_solo_cambia_lo_declarado(self):
        antes = original()
        p = dp.dimensionamiento(antes, DDY)
        self.assertEqual(antes, original())     # no toca la entrada
        self.assertEqual({k for k in p if p[k] != antes.get(k)}, {
            'EnergyManagementSystem:Program', 'EnergyManagementSystem:ProgramCallingManager', 'Generator:WindTurbine',
            'Output:EnergyManagementSystem', 'Output:Meter:MeterFileOnly', 'Output:Variable', 'Output:Diagnostics', 'RunPeriod',
            'Schedule:Constant', 'Site:Location', 'SizingPeriod:DesignDay'})
        self.assertEqual(p['EnergyManagementSystem:Program']['P_1'], antes['EnergyManagementSystem:Program']['P_1'])
        self.assertEqual(p['EnergyManagementSystem:Program']['P_2']['lines'], [{'program_line': 'SET ITE_rate = ITE_S'}])
        self.assertEqual({k: v['hourly_value'] for k, v in p['Schedule:Constant'].items()}, {'ITE_Set': 1, 'CRAH_T_Set': 0.5})
        self.assertEqual(p['Timestep'], antes['Timestep'])
        self.assertEqual(list(p), [*antes, 'Output:Diagnostics'])       # el orden decide los bytes

    def test_senales_del_contrato_y_diagnosticos(self):
        v = [(x['key_value'], x['variable_name']) for x in dp.dimensionamiento(original(), DDY)['Output:Variable'].values()]
        pedidas = [(s['key'], s['name']) for s in obj(dp.SENALES) if not s.get('meter')]
        self.assertEqual((v[:len(pedidas)], len(v), len(set(v))), (pedidas, 51, 51))

    def test_dias_de_diseno_del_ddy(self):
        lugar, dias = dp.clima_de_diseno(DDY)
        self.assertEqual(lugar, {'Lugar Sintetico': dict(elevation=6.0, latitude=1.5, longitude=100.0, time_zone=8.0)})
        self.assertEqual(list(dias), ['Lugar Ann Clg .4% Condns DB=>MWB', 'Lugar Ann Htg 99.6% Condns DB'])
        verano, invierno = dias.values()
        self.assertEqual((verano['daily_wet_bulb_temperature_range'], verano['humidity_condition_type'], verano['wind_direction']),
                         (2.5, 'WetBulb', 30))
        self.assertNotIn('sky_clearness', verano)
        self.assertEqual((invierno['sky_clearness'], invierno['barometric_pressure']), (0.0, 101000.0))
        self.assertNotIn('daily_wet_bulb_temperature_range', invierno)
        for roto in ('', DDY.replace('Ann Htg 99.6%', 'Ann Htg 99%'), DDY.replace('Site:Location', 'Otra:Clase')):
            with self.assertRaises(dp.Incompatible):
                dp.clima_de_diseno(roto)

    def test_el_episodio_coincide_con_el_metodo_del_laboratorio(self):
        """El laboratorio cambiaba el texto; aqui se cambia el objeto. Deben decir lo mismo."""
        dim = dp.dimensionamiento(original(), DDY)
        for dia, dias, T in ((66, 3, 4), (129, 3, 4), (1, 1, 1), (351, 15, 12), (28, 4, 4)):
            self.assertEqual(dp.episodio(dim, dia, dias, T), json.loads(expediente.planta(json.dumps(dim, indent=2).encode(), T, dia, dias)))
        for dia, dias, T in ((0, 3, 4), (364, 3, 4), (1, 0, 4), (1, 3, 7), (1, 3, 0)):
            with self.assertRaises(dp.Incompatible):
                dp.episodio(dim, dia, dias, T)

    def test_entrada_ausente_o_de_otra_version(self):
        (self.fuentes / dp.DDY).write_text(DDY.replace('30.0', '31.0'))
        with self.assertRaisesRegex(dp.Incompatible, 'otra version'):
            dp.construir(self.fuentes)
        (self.fuentes / 'copia').mkdir()        # si hay dos ediciones, vale la que tiene la huella
        (self.fuentes / 'copia' / dp.DDY).write_bytes(DDY.encode())
        dp.construir(self.fuentes)
        (self.fuentes / dp.BASE).unlink()
        with self.assertRaisesRegex(dp.Incompatible, 'falta'):
            dp.construir(self.fuentes)

    def test_una_planta_conocida_exige_sus_bytes(self):
        data, conocida = dp.construir(self.fuentes, 66)
        self.assertIsNone(conocida)
        with mock.patch.dict(dp.CONOCIDAS, {(66, 3, 4): sha(data)}):
            self.assertEqual(dp.construir(self.fuentes, 66), (data, sha(data)))
        with mock.patch.dict(dp.CONOCIDAS, {(66, 3, 4): '0' * 64}), self.assertRaisesRegex(dp.Incompatible, 'no coincide'):
            dp.construir(self.fuentes, 66)


class Preparar(Base):
    def setUp(self):
        super().setUp()
        traza = '\n'.join(map(str, EARTH)).encode()
        (self.fuentes / pe.EARTH).write_bytes(traza)
        self.enterContext(mock.patch.object(pe, 'EARTH_SHA', sha(traza)))
        for c in ('SGP', 'GYE'):
            for ext in ('epw', 'stat'):
                n = f"{U['climas'][c]['archivo']}.{ext}"
                (self.fuentes / n).write_bytes((evaluar_c.CSV.parent / 'climas' / n).read_bytes())

    def test_cada_piloto_y_un_episodio_del_plan(self):
        for n, dia, clima in (('C1', 66, 'SGP'), ('C3', 129, 'SGP'), ('T3', 66, 'GYE'), ('D001_SGP', 1, 'SGP')):
            a = pe.archivos(n, self.fuentes)
            e = json.loads(a['ensayo.json'])
            self.assertEqual((e['nombre'], e['dia_inicial'], e['T']), (n, dia, 4))
            self.assertEqual(json.loads(a['earth.json'])['u'], EARTH[(dia - 1) * 24:(dia - 1 + e['dias']) * 24])
            self.assertIn(U['climas'][clima]['archivo'] + '.epw', a)
            self.assertEqual(json.loads(a['runtime-lock.json']), {k: sha(v) for k, v in a.items() if k != 'runtime-lock.json'})

    def test_lo_que_no_esta_en_el_plan_se_rechaza(self):
        for n in ('D999_SGP', 'PRUEBA_1', '../C1'):
            with self.assertRaises(dp.Incompatible):
                pe.archivos(n, self.fuentes)

    def test_nada_se_escribe_dentro_del_repositorio(self):
        destino = A / 'episodio-de-prueba'
        with mock.patch.object(sys, 'argv', ['x', 'C1', str(self.fuentes), str(destino)]), self.assertRaises(SystemExit) as e:
            pe.main()
        self.assertIn('fuera del repositorio', str(e.exception))
        self.assertFalse(destino.exists())


class Fuentes(unittest.TestCase):
    def test_descarga_solo_lo_esperado_y_admite_dos_ediciones(self):
        """Con URL file://: sin red."""
        with tempfile.TemporaryDirectory(prefix='g7-fuentes-') as t:
            t = Path(t)
            (t / 'origen').mkdir()
            (t / 'origen/a.csv').write_bytes(b'uno')
            (t / 'origen/malo.csv').write_bytes(b'cambiado')
            with zipfile.ZipFile(t / 'origen/z.zip', 'w') as z:
                z.writestr('a.csv', b'dos')
            uri = lambda n: (t / 'origen' / n).as_uri()
            tabla = t / 'tabla.csv'
            with tabla.open('w', newline='') as f:
                csv.writer(f).writerows([('archivo', 'sha256', 'uso', 'url'), ('a.csv', sha(b'uno'), 'x', uri('a.csv')),
                                         ('malo.csv', sha(b'esperado'), 'x', uri('malo.csv')), ('a.csv', sha(b'dos'), 'x', uri('z.zip'))])
            raw = t / 'raw'
            (raw / 'mio').mkdir(parents=True)
            (raw / 'mio/a.csv').write_bytes(b'uno')
            with mock.patch.object(vf, 'TABLA', tabla):
                self.assertEqual([e for e, *_ in vf.comprobar(raw)], ['PASS', 'NOT_RUN', 'NOT_RUN', 'NOT_RUN'])
                with contextlib.redirect_stdout(io.StringIO()) as salida:
                    vf.descargar(raw)
                self.assertIn('malo.csv ya no es la edicion esperada', salida.getvalue())
                self.assertEqual([e for e, *_ in vf.comprobar(raw)], ['PASS', 'NOT_RUN', 'PASS', 'PASS'])
                (raw / 'mio/a.csv').write_bytes(b'tres')
                self.assertEqual([e for e, *_ in vf.comprobar(raw)], ['FAIL', 'NOT_RUN', 'PASS', 'PASS'])

    def test_la_tabla_real_esta_completa(self):
        filas = vf.esperadas()
        self.assertEqual({(f['archivo'], f['sha256']) for f in filas} >= set(dp.ENTRADAS.items()) | {(pe.EARTH, pe.EARTH_SHA)}, True)
        self.assertTrue(all(len(f['sha256']) == 64 and f['url'].startswith('https://') for f in filas))


class Paquetes(unittest.TestCase):
    """generar_figuras.py lee el ZIP: cuenta como un original mas. Origenes file://, sin red."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='g7 paquetes ')
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.origen, self.raw = self.t / 'p.zip', self.t / 'raw'
        self.raw.mkdir()
        tabla = self.t / 'tabla.csv'
        with tabla.open('w', newline='') as f:
            csv.writer(f).writerows([('archivo', 'sha256', 'uso', 'url'), ('c.epw', sha(b'clima'), 'x', self.origen.as_uri()),
                                     ('c.stat', sha(b'resumen'), 'x', self.origen.as_uri())])
        parche = mock.patch.object(vf, 'TABLA', tabla)
        parche.start()
        self.addCleanup(parche.stop)

    @staticmethod
    def zip(lugar, **contenido):
        lugar.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(lugar, 'w') as z:
            for n, data in contenido.items():
                z.writestr(n.replace('_', '.'), data)

    def lanzar(self, *opciones):
        """(codigo de salida, texto) del programa."""
        with mock.patch.object(sys, 'argv', ['verificar_fuentes.py', str(self.raw), *opciones]), \
                contextlib.redirect_stdout(io.StringIO()) as salida:
            return vf.main(), salida.getvalue()

    def estados(self):
        return [e for e, *_ in vf.comprobar(self.raw)]

    def guardado(self):
        return sorted(p.name for p in self.raw.rglob('*') if p.is_file())

    BUENO = dict(c_epw=b'clima', c_stat=b'resumen')

    def test_carpeta_vacia_informa_pero_no_vale_como_completa(self):
        codigo, texto = self.lanzar()
        self.assertEqual((codigo, texto.count('NOT_RUN ')), (0, 3))
        self.assertIn('INCOMPLETO', texto)
        self.assertEqual(self.lanzar('--completo')[0], 3)

    def test_descarga_completa_y_segunda_ejecucion_sin_cambios(self):
        self.zip(self.origen, **self.BUENO)
        self.assertEqual(self.lanzar('--descargar')[0], 0)
        self.assertEqual((self.estados(), self.guardado()), (['PASS'] * 3, ['c.epw', 'c.stat', 'p.zip']))
        antes = {p: p.stat().st_mtime_ns for p in self.raw.rglob('*')}
        self.origen.unlink()                    # la segunda no necesita el origen
        self.assertEqual(self.lanzar('--descargar')[0], 0)
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.raw.rglob('*')}, antes)
        self.assertEqual(self.lanzar('--completo')[0], 0)

    def test_zip_erroneo_incompleto_o_ilegible_no_se_conserva(self):
        for malo in (dict(c_epw=b'otro', c_stat=b'resumen'), dict(c_epw=b'clima'), dict(self.BUENO, d_epw=b'sobra'), None):
            if malo is None:
                self.origen.write_bytes(b'esto no es un ZIP')
            else:
                self.zip(self.origen, **malo)
            codigo, texto = self.lanzar('--descargar')
            self.assertEqual((codigo, self.guardado()), (3, []), malo)
            self.assertIn('No se guarda', texto)
        self.zip(self.origen, **self.BUENO)     # y una descarga posterior correcta lo deja todo bien
        self.assertEqual((self.lanzar('--descargar')[0], self.estados()), (0, ['PASS'] * 3))
        with zipfile.ZipFile(next(self.raw.rglob('p.zip'))) as z:
            self.assertEqual(z.read('c.epw'), b'clima')

    def test_con_los_sueltos_correctos_tambien_se_exige_el_zip(self):
        for n, data in (('c.epw', b'clima'), ('c.stat', b'resumen')):
            (self.raw / n).write_bytes(data)
        self.assertEqual(self.estados(), ['PASS', 'PASS', 'NOT_RUN'])
        self.assertEqual(self.lanzar('--completo')[0], 3)
        self.zip(self.origen, **self.BUENO)
        self.assertEqual(self.lanzar('--descargar')[0], 0)
        self.assertEqual(self.guardado(), ['c.epw', 'c.stat', 'p.zip'])      # sin duplicar los que ya estaban

    def test_zip_propio_distinto_ni_se_acepta_ni_se_pisa(self):
        suyo = self.raw / 'local/p.zip'
        self.zip(suyo, c_epw=b'otro', c_stat=b'resumen')
        antes = suyo.read_bytes()
        self.assertEqual(self.estados()[2], 'FAIL')
        self.assertEqual(self.lanzar()[0], 1)
        self.zip(self.origen, **self.BUENO)
        codigo, texto = self.lanzar('--descargar')
        self.assertEqual((codigo, suyo.read_bytes()), (1, antes))
        self.assertIn('no se sobrescribe', texto)

    def test_descarga_interrumpida_o_sin_respuesta(self):
        class Cortada(io.BytesIO):
            def read(self, *a):
                raise http.client.IncompleteRead(b'PK', 100)
        for falla in (dict(return_value=Cortada()), dict(side_effect=TimeoutError('sin respuesta'))):
            with mock.patch.object(vf.urllib.request, 'urlopen', **falla):
                codigo, texto = self.lanzar('--descargar')
            self.assertEqual((codigo, self.guardado()), (3, []))
            self.assertIn('AVISO', texto)
        self.zip(self.origen, **self.BUENO)
        self.assertEqual(self.lanzar('--descargar')[0], 0)

    def test_un_corte_al_escribir_no_deja_un_original_a_medias(self):
        self.zip(self.origen, **self.BUENO)
        with mock.patch.object(vf.Path, 'replace', side_effect=OSError('corte')):
            self.assertEqual(self.lanzar('--descargar')[0], 3)
        self.assertEqual(self.estados(), ['NOT_RUN'] * 3)
        self.assertEqual((self.lanzar('--descargar')[0], self.guardado()), (0, ['c.epw', 'c.stat', 'p.zip']))

    def test_los_zip_exigidos_son_los_que_lee_generar_figuras(self):
        import generar_figuras
        with mock.patch.object(vf, 'TABLA', A / 'data/fuentes_esperadas.csv'):
            exigidos = {h for dentro in vf.paquetes().values() for n, h in dentro.items() if n.endswith('.epw')}
        self.assertEqual(exigidos, set(generar_figuras.EPW_SHA.values()))


class MismoContratoQueLasFiguras(unittest.TestCase):
    """Lo que verificar_fuentes.py da por bueno lo tiene que aceptar generar_figuras.epw, y al reves. Clima sintetico, sin red."""
    lanzar, estados = Paquetes.lanzar, Paquetes.estados
    # 8 lineas de cabecera y 8.760 horas distintas: lo minimo que lee generar_figuras.epw
    CLIMA = ('LOCATION,Lugar Sintetico\n' + '\n' * 7 + ''.join(
        f'2001,{h // 730 + 1},{h % 730 // 24 + 1},{h % 730 % 24 + 1},0,x,25.0,0,80\n' for h in range(8760))).encode()

    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='g7 contrato ')
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.origen, self.raw = self.t / 'p.zip', self.t / 'raw'
        (self.raw / 'local').mkdir(parents=True)
        self.guia, self.otro = self.raw / 'local/p.zip', self.raw / 'otra carpeta/p.zip'     # la ruta de la guia y una copia del usuario
        self.otro.parent.mkdir()
        tabla = self.t / 'tabla.csv'
        with tabla.open('w', newline='') as f:
            csv.writer(f).writerows([('archivo', 'sha256', 'uso', 'url'), (pe.EARTH, sha(b'traza'), 'x', 'https://no.invalid/t.csv'),
                                     ('c.epw', sha(b'otra edicion'), 'x', 'https://no.invalid/c.epw'),
                                     ('c.epw', sha(self.CLIMA), 'x', self.origen.as_uri())])
        (self.raw / pe.EARTH).write_bytes(b'traza')
        (self.raw / 'c.epw').write_bytes(b'otra edicion')       # dos ediciones legitimas con el mismo nombre
        (self.raw / 'local/c.epw').write_bytes(self.CLIMA)
        import generar_figuras
        self.figuras = generar_figuras
        for parche in (mock.patch.object(vf, 'TABLA', tabla), mock.patch.dict(generar_figuras.EPW_SHA, Singapur=sha(self.CLIMA))):
            parche.start()
            self.addCleanup(parche.stop)

    def zip(self, lugar, *contenido, metodo=zipfile.ZIP_STORED):
        with warnings.catch_warnings(), zipfile.ZipFile(lugar, 'w', metodo) as z:
            warnings.simplefilter('ignore')         # repetir un nombre es justo lo que se prueba
            for n, data in contenido or [('c.epw', self.CLIMA)]:
                z.writestr(n, data)

    def figuras_acepta(self, lugar):
        try:
            return bool(self.figuras.epw(lugar, 'Singapur'))
        except AssertionError:
            return False

    def intactos(self):
        return {p: p.read_bytes() for p in self.raw.rglob('*') if p.is_file()}

    def test_un_epw_y_solo_uno(self):
        bueno = ('c.epw', self.CLIMA)
        for contenido, vale in (([bueno], True), ([bueno, ('leeme.txt', b'')], True), ([bueno, bueno], False),
                                ([bueno, ('C.EPW', self.CLIMA)], False), ([bueno, ('sub/c.epw', self.CLIMA)], False),
                                ([('c.epw', b'otro'), bueno], False)):
            self.zip(self.guia, *contenido)
            self.assertEqual((self.lanzar('--completo')[0] == 0, self.figuras_acepta(self.guia)), (vale, vale), [n for n, _ in contenido])
        self.guia.unlink()
        self.zip(self.origen, bueno, bueno)         # tampoco se guarda si llega asi del proveedor
        self.assertIn('No se guarda', self.lanzar('--descargar')[1])
        self.assertFalse(self.guia.exists())

    def test_un_zip_bueno_no_tapa_otro_malo_del_mismo_nombre(self):
        for bueno, malo in ((self.guia, self.otro), (self.otro, self.guia)):
            self.zip(bueno)
            self.zip(malo, ('c.epw', b'alterado'))
            self.assertEqual((self.figuras_acepta(bueno), self.figuras_acepta(malo)), (True, False))
            antes = self.intactos()
            for opcion in ((), ('--completo',), ('--descargar',)):       # sin origen: no hace falta bajar nada
                codigo, texto = self.lanzar(*opcion)
                self.assertEqual(codigo, 1, (malo, opcion))
                self.assertIn(str(malo), texto)
                self.assertNotIn(str(bueno), texto)
                self.assertNotIn('AVISO', texto)
            self.assertEqual(self.intactos(), antes)
            malo.unlink()
            self.assertEqual(self.lanzar('--completo')[0], 0)

    def test_dos_copias_validas_valen(self):
        self.zip(self.guia)
        self.otro.write_bytes(self.guia.read_bytes())
        self.assertEqual(self.lanzar('--completo')[0], 0)
        self.zip(self.otro, metodo=zipfile.ZIP_DEFLATED)        # mismo contenido, otra compresion
        self.assertNotEqual(self.otro.read_bytes(), self.guia.read_bytes())
        self.assertEqual((self.lanzar('--completo')[0], self.figuras_acepta(self.guia), self.figuras_acepta(self.otro)), (0, True, True))

    def test_la_traza_buena_tampoco_tapa_otra_mala(self):
        """Es la tercera entrada de generar_figuras.py. Dos copias iguales valen."""
        self.zip(self.guia)
        copia = self.otro.parent / pe.EARTH
        copia.write_bytes(b'traza')
        self.assertEqual((self.lanzar('--completo')[0], self.estados()), (0, ['PASS'] * 4))
        copia.write_bytes(b'alterada')
        codigo, texto = self.lanzar('--completo')
        self.assertEqual((codigo, self.estados()), (1, ['FAIL', 'PASS', 'PASS', 'PASS']))
        self.assertIn(str(copia), texto)


class Diagnostico(unittest.TestCase):
    def test_no_abre_procesos_ni_red_y_dice_lo_que_falta(self):
        codigo = '''import sys
def vigia(evento, args):
    if evento in ("socket.connect", "subprocess.Popen", "os.system", "os.exec", "ctypes.dlopen"):
        raise RuntimeError(evento)
sys.path.insert(0, sys.argv[1]); sys.argv = sys.argv[1:]
import diagnostico, platform
platform.uname()        # en Windows, la biblioteca estandar pregunta la version con un proceso; queda guardada
sys.addaudithook(vigia)
diagnostico.main()'''
        with tempfile.TemporaryDirectory(prefix='g7-diag-') as t:
            r = subprocess.run([sys.executable, '-B', '-c', codigo, str(A / 'scripts'), '--fuentes', t, '--energyplus', t],
                               capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('FALTA    libenergyplusapi.so.23.1.0', r.stdout)
        self.assertIn('no autoriza a simular', r.stdout)

    def test_un_motor_distinto_no_vale(self):
        with tempfile.TemporaryDirectory(prefix='g7-diag-') as t:
            (Path(t) / 'Energy+.idd').write_bytes(b'otro')
            estados = {que: e for e, que, _ in diagnostico.motor(Path(t))}
        self.assertEqual((estados['Energy+.idd'], estados['Energy+.schema.epJSON']), ('DISTINTO', 'FALTA'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
