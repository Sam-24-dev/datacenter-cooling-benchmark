"""Registro unico, historico de 30 arranques, cupos, cadena, espejos y exclusividad."""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from comun import G7

try:
    import registro as rg
except ImportError as exc:      # fcntl
    raise unittest.SkipTest('el registro de arranques usa cerrojos de Linux') from exc


def prefijo():
    """Treinta arranques historicos sinteticos, con la forma de los reales."""
    out, anterior = b'', rg.CERO
    for n in range(1, 31):
        e = dict.fromkeys(rg.CAMPOS)
        e.update(n=n, anterior=anterior, utc='2026-01-01T00:00:00+00:00', evento='conciliacion', campana='HISTORICO',
                 expediente='F3_SINGAPUR-SINTETICO', ensayo=f'S{n}', intento=1, cupo=rg.HISTORICO, contenedor='c' * 64,
                 inicio='x', fin='y', motor_arrancado=True, lectura='HISTORICA', acumulado=n, detalle=dict(completado=True))
        anterior, out = rg.huella(e), out + rg.linea(e)
    return out


PREFIJO = Path(tempfile.mkdtemp(prefix='g7-reg-')) / 'PREFIJO_HISTORICO.jsonl'
PREFIJO.write_bytes(prefijo())
atexit.register(shutil.rmtree, PREFIJO.parent, ignore_errors=True)
AUT = 'a' * 64


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='g7-reg-'))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.exp = self.tmp / 'evidence/EXP'
        self.exp.mkdir(parents=True)
        (self.tmp / 'registro').mkdir()
        self.ruta = self.tmp / 'registro/ARRANQUES.jsonl'
        self.ruta.write_bytes(PREFIJO.read_bytes())
        self.r = rg.Registro(self.ruta, PREFIJO.read_bytes(), self.exp)

    def reservar(self, ensayo='D001_SGP', intento=1, cupo='dataset', **extra):
        detalle = dict(versiones=dict(adaptador='b'*64), condiciones='c'*64)
        detalle.update(extra)
        aut = AUT
        if 'puesta_autorizada' in detalle:
            (self.exp/'autorizaciones').mkdir(exist_ok=True)
            ruta=self.exp/'autorizaciones'/f'CONTINUAR_{ensayo}.json'
            ruta.write_text(rg.canonico(dict(repeticion=ensayo, intento=intento, cambio=detalle['cambio'])))
            aut=rg.hashlib.sha256(ruta.read_bytes()).hexdigest()
            detalle.update(documento=ruta.name, puesta_autorizada=aut)
        return self.r.anotar('reserva', campana='F9_DATASET', ensayo=ensayo, intento=intento,
                             autorizacion=aut, cupo=cupo, detalle=detalle)

    def repetir(self, ensayo):
        if (ensayo,1) not in rg.intentos(self.r.leer()):
            self.completo(ensayo)
        prueba = dict(intento=1, recuperable_offline=False, defecto='accion', evidencia='traza',
                      no_recuperable='control aplicado', exclusion='trayectoria alterada')
        cambio = dict(aceptado=True, revisor='revisor de prueba', pruebas=['traza'], evidencia_sha256='f'*64,
                      justificaciones={ensayo:prueba}, clasificacion='DEFECTO_ADAPTADOR', dictamen='d'*64, afectados={ensayo:1},
                      anterior=dict(adaptador='b'*64), corregida=dict(adaptador='e'*64))
        return self.reservar(ensayo,2,'puesta_en_marcha', tanda=1, tipo='CONTINUAR', puesta_autorizada=AUT,
                             adenda_adoptada='920ff087ec40961cb2e0b10a40c5a09acf1335007d021b6b863ce83c4ac45e61',
                             cambio=cambio, versiones=cambio['corregida'])

    def completo(self, ensayo='D001_SGP', intento=1, lectura='VALIDO', cupo='dataset'):
        a = self.reservar(ensayo, intento, cupo)
        self.r.anotar('contenedor', a, contenedor='c' * 64)
        self.r.anotar('inicio_motor', a, contenedor='c' * 64, motor_arrancado=True, inicio='x')
        self.r.anotar('terminacion', a, motor_arrancado=True, fin='y')
        self.r.anotar('lectura', a, lectura=lectura)
        return self.r.anotar('cierre', a, lectura=lectura, motor_arrancado=True)

    def rechaza(self, patron):
        with self.assertRaisesRegex(rg.Roto, patron):
            self.r.leer()


class Escritura(Base):
    def test_un_episodio_completo_consume_un_cupo_y_un_arranque(self):
        with rg.propietario(self.ruta):
            self.completo()
        e = self.r.leer()
        self.assertEqual((len(e), e[-1]['acumulado'], rg.saldos(e)['dataset']), (36, 31, 49))
        self.assertEqual([x['acumulado'] for x in e[30:]], [30, 30, 31, 31, 31, 31])
        self.assertEqual(rg.intentos(e)['D001_SGP', 1]['estado'], 'VALIDO')
        self.assertTrue(self.ruta.read_bytes().startswith(PREFIJO.read_bytes()))
        self.assertEqual(len(list((self.exp / 'espejo').iterdir())), 6)

    def test_una_reserva_pendiente_inmoviliza_su_cupo_y_bloquea_otra(self):
        with rg.propietario(self.ruta):
            a = self.reservar()
            self.assertEqual(rg.saldos(self.r.leer())['dataset'], 49)
            with self.assertRaisesRegex(rg.Roto, 'sin cerrar'):
                self.reservar('D001_GYE')
            self.r.anotar('conciliacion', a, motor_arrancado=False, detalle=dict(
                clasificacion='PENDIENTE', no_inicio='DICTAMEN', evidencia_sha256='e' * 64, dictamen_sha256='d' * 64))
            self.assertEqual(rg.saldos(self.r.leer())['dataset'], 50)
            self.reservar(intento=2)

    def test_un_arranque_no_vuelve_a_pendiente(self):
        with rg.propietario(self.ruta):
            a = self.reservar()
            self.r.anotar('contenedor', a, contenedor='c' * 64)
            self.r.anotar('inicio_motor', a, motor_arrancado=True)
            with self.assertRaisesRegex(rg.Roto, 'pendiente con el motor arrancado'):
                self.r.anotar('conciliacion', a, motor_arrancado=True, detalle=dict(clasificacion='PENDIENTE'))
            self.r.anotar('conciliacion', a, motor_arrancado=True, detalle=dict(clasificacion='FALLO_EXTERNO'))
            self.assertEqual(rg.saldos(self.r.leer()), dict(dataset=49, puesta_en_marcha=2, reserva_tecnica=5))

    def test_los_cupos_tienen_tope(self):
        def externo(ensayo, intento, cupo):
            a = self.reservar(ensayo, intento, cupo)
            self.r.anotar('contenedor', a, contenedor='c' * 64)
            self.r.anotar('conciliacion', a, motor_arrancado=True, detalle=dict(clasificacion='FALLO_EXTERNO'))
        with rg.propietario(self.ruta):
            for n in ('D001_SGP','D001_GYE'):
                a = self.repetir(n)
                self.r.anotar('lectura', a, lectura='VALIDO', motor_arrancado=True)
                self.r.anotar('cierre', a, lectura='VALIDO', motor_arrancado=True)
            externo('r', 1, 'dataset')
            for i in range(5):
                externo('r', 2 + i, 'reserva_tecnica')
            self.assertEqual(rg.saldos(self.r.leer()), dict(dataset=47, puesta_en_marcha=0, reserva_tecnica=0))
            self.completo('D057_SGP')
            antes = self.ruta.read_bytes(), len(list((self.exp / 'espejo').iterdir()))
            with self.assertRaisesRegex(rg.Roto, 'saldo negativo'):
                self.repetir('D057_SGP')
            for otro in (('r', 7, 'reserva_tecnica'),):
                with self.assertRaisesRegex(rg.Roto, 'saldo negativo'):
                    self.reservar(*otro)
            self.assertEqual((self.ruta.read_bytes(), len(list((self.exp / 'espejo').iterdir()))), antes)

    def test_un_valido_no_se_repite_y_la_reserva_tecnica_solo_reemplaza(self):
        with rg.propietario(self.ruta):
            self.completo()
            for cupo in ('dataset', 'reserva_tecnica'):
                with self.assertRaisesRegex(rg.Roto, 'un episodio valido no se repite'):
                    self.reservar(intento=2, cupo=cupo)
            with self.assertRaisesRegex(rg.Roto, 'solo reemplaza un fallo externo'):
                self.reservar('D001_GYE', cupo='reserva_tecnica')
            with self.assertRaisesRegex(rg.Roto, 'puesta en marcha'):
                self.reservar(intento=2, cupo='puesta_en_marcha')
            self.repetir('D001_SGP')

    def test_secuencias_imposibles(self):
        with rg.propietario(self.ruta):
            a = self.reservar()
            for evento, campos in (('inicio_motor', dict(motor_arrancado=True)), ('cierre', dict(lectura='VALIDO')),
                                   ('conciliacion', {}), ('otro', {})):
                with self.assertRaises(rg.Roto):
                    self.r.anotar(evento, a, **campos)
            self.assertEqual(len(self.r.leer()), 31)

    def test_nadie_escribe_sin_el_cerrojo_y_solo_hay_un_propietario(self):
        with self.assertRaisesRegex(rg.Roto, 'sin el cerrojo'):
            self.reservar()
        with rg.propietario(self.ruta):
            otro = subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import registro as r\n'
                                   'with r.propietario(sys.argv[2]): print("entro")', str(G7), str(self.ruta)],
                                  capture_output=True, text=True)
            self.assertEqual((otro.returncode, otro.stdout), (1, ''))
            self.assertIn('otra orden en marcha', otro.stderr)
        with rg.propietario(self.ruta):
            self.reservar()


class Alterado(Base):
    def setUp(self):
        super().setUp()
        with rg.propietario(self.ruta):
            self.completo()
        self.data = self.ruta.read_bytes()

    def test_linea_alterada(self):
        for a, b in ((b'"lectura":"VALIDO"', b'"lectura":"VALIDA"'), (b'"cupo":"dataset"', b'"cupo":"datasex"'),
                     (b'"intento":1', b'"intento": 1')):
            i = self.data.rindex(a)
            self.ruta.write_bytes(self.data[:i] + b + self.data[i + len(a):])
            self.rechaza('alterada')

    def test_linea_alterada_y_vuelta_a_encadenar(self):
        """Rehacer solo la huella de la linea rompe la cadena; quien rehace todas tropieza con los espejos."""
        eventos = rg.leer(self.data)
        eventos[33]['fin'] = 'otro'
        eventos[33]['huella'] = rg.huella(eventos[33])
        with self.assertRaisesRegex(rg.Roto, 'linea 35: cadena rota'):
            rg.leer(b''.join(map(rg.linea, eventos)))
        out, anterior = b'', rg.CERO
        for e in eventos:
            e['anterior'] = anterior
            anterior, out = rg.huella(e), out + rg.linea(e)
        rg.leer(out)
        self.ruta.write_bytes(out)
        self.rechaza('espejos')

    def test_prefijo_historico_alterado(self):
        self.ruta.write_bytes(self.data.replace(b'F3_SINGAPUR-', b'F3_SINGAPUX-', 1))
        self.rechaza('prefijo historico')

    def test_truncado_en_mitad_de_linea_y_en_su_frontera(self):
        lineas = self.data.splitlines(keepends=True)
        for corte, patron in ((b''.join(lineas[:-1]), 'a medias'), (b''.join(lineas[:-2]), 'espejos'),
                              (b''.join(lineas[:30]), 'espejos'), (self.data[:-40], 'a medias'),
                              (b''.join(lineas[:-2]) + lineas[-2][:50], 'espejos'), (self.data + b'{"n":37', 'cortada')):
            self.ruta.write_bytes(corte)
            self.rechaza(patron)

    def test_espejo_borrado_o_alterado(self):
        espejo = self.exp / 'espejo/000036.json'
        bien = espejo.read_bytes()
        espejo.write_bytes(bien + b' ')
        self.rechaza('espejos')
        espejo.unlink()
        self.rechaza('espejos')

    def test_un_apagon_entre_el_espejo_y_el_registro_se_completa_sin_reescribir(self):
        lineas = self.data.splitlines(keepends=True)
        for cola in (b'', lineas[-1][:1], lineas[-1][:200], lineas[-1][:-1]):
            self.ruta.write_bytes(b''.join(lineas[:-1]) + cola)
            self.rechaza('a medias')
            self.assertEqual(self.r.completar()[-1]['evento'], 'cierre')
            self.assertEqual(self.ruta.read_bytes(), self.data)
        self.ruta.write_bytes(b''.join(lineas[:-1]) + b'basura')
        with self.assertRaisesRegex(rg.Roto, 'no es la de su espejo'):
            self.r.completar()

    def test_escribir_no_pisa_ni_deja_a_medias(self):
        p = self.tmp / 'x.json'
        rg.escribir(p, dict(a=1))
        with self.assertRaises(FileExistsError):
            rg.escribir(p, dict(a=2))
        self.assertEqual((json.loads(p.read_bytes()), os.stat(p).st_mode & 0o777), (dict(a=1), 0o600))
        self.assertEqual([x.name for x in self.tmp.iterdir() if x.name.endswith('.tmp')], [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
