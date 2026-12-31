"""Barrido de avisos sinteticos contra una lectura esperada que no usa nada del evaluador."""
import collections
import itertools
import multiprocessing
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from comun import obj
import evaluar_c as ev
import apoyo_transferencia as f8
import sintetico as s
import transferencia as tr

setUpModule = f8.tres_ensayos

# (texto, contiene "flow"), escrito a mano
COMPONENTES = (('CoolingTower:VariableSpeed "TORRE"', False), ('CoolingTower:SingleSpeed "TORRE"', False),
               ('Chiller:Electric:EIR "ENFRIADORA"', False), ('Pump:VariableSpeed "BOMBA"', False),
               ('Fan:VariableVolume "CRAH FAN"', False), ('Coil:Cooling:Water "SERPENTIN"', False),
               ('AirTerminal:SingleDuct:VAV:NoReheat "CAJA"', False), ('AirflowNetwork:MultiZone:Zone "SALA"', True),
               ('PlantLoop "CONDENSER WATER LOOP"', False))
FLUIDOS = ('Water', 'Air', 'Condenser water', 'Chilled water', 'Evaporator and condenser water', 'Steam')
FRASES = (('{} flow rate ratio is outside model boundaries at 0.50.', True),
          ('{} flow rate ratio is out of range error continues...', True),
          ('{} flow rate is below minimum.', True),
          ('{} mass flow rate = 12.50 [kg/s] is above the maximum.', True),
          ('Potential issue with sizing of the design {} flow.', True),
          ('No {} FLOW in the loop.', True),
          ('{} temperature is out of range at 3.20.', False),
          ('{} outlet condition did not converge.', False))
LUGARES = ('primera linea', 'continuacion')
TIEMPOS = ('nada', '03/07', '03/08', '03/09', '03/10', 'recurrente')
FASES = ('antes', 'despues')
AVISOS = tuple(itertools.product(range(len(COMPONENTES)), range(len(FLUIDOS)), range(len(FRASES)), LUGARES, TIEMPOS))
# Donde sale el aviso: {corrida: fase}. Con varias corridas, la primera (la referencia) y las demas pueden diferir
ESCENARIOS = tuple(dict([(e[0], primera), *((n, resto) for n in e[1:])])
                   for e in (('T1',), ('T2',), ('T3',), ('T1', 'T3'), ('C1', 'T1', 'T2', 'T3'))
                   for primera in FASES for resto in FASES if len(e) > 1 or primera == resto)
ERR = '''Program Version,EnergyPlus, Version 23.1.0-87ed9199d4, YMD=2026.12.25,
   ************* Beginning Zone Sizing Calculations
   ************* SizeFan: : Potential issue with equipment sizing for Fan:VariableVolume CRAH FAN
   **   ~~~   ** User-Specified maximum_flow_rate [m3/s] = 5000.00000
{antes}   ************* Beginning Simulation
   ** Warning ** Data Exchange API: An EnergyManagementSystem:Actuator seems to be already defined: 'CT_PUMP'.
   **   ~~~   ** Occurred for componentType='PUMP', controlType='PUMP MASS FLOW RATE', uniqueKey='CONDENSER PUMP'.
{despues}   ************* EnergyPlus Completed Successfully-- 217 Warning; 0 Severe Errors; Elapsed Time=00hr 00min 1.91sec
'''


def bloque(aviso):
    c, f, r, lugar, tiempo = aviso
    frase = FRASES[r][0].format(FLUIDOS[f])
    pre = '   *************  ' if tiempo == 'recurrente' else '   '
    lineas = [f'** Warning ** {COMPONENTES[c][0]} - ' + (frase if lugar == 'primera linea' else 'Operating point')]
    if lugar == 'continuacion':
        lineas.append('**   ~~~   ** ' + frase)
    if '/' in tiempo:
        lineas.append(f'**   ~~~   **  ...Occurrence info = RUN PERIOD 1, {tiempo} 05:00 - 05:15')
    if tiempo == 'recurrente':
        lineas += ['**   ~~~   **   This error occurred 3 total times;', '**   ~~~   **   during Warmup 0 times;']
    return ''.join(pre + x + '\n' for x in lineas)


def esperada(aviso, fases, nombre):
    """(lectura con el control bueno, relevante de mas, descarta), segun los puntos 1 a 5 y la adenda (A1 y A2)."""
    c, f, r, lugar, tiempo = aviso
    buena, control = ('CONTROL_OK', 'C1') if nombre == 'T1' else ('ACEPTADO', 'C1' if nombre == 'T2' else 'T1')
    if nombre not in fases:
        return buena, False, False
    fase, marcado = fases[nombre], tiempo != 'nada'
    if COMPONENTES[c][1] or FRASES[r][1] or marcado or fase == 'despues':
        if not marcado and fases.get('C1') == fase:
            return buena, False, False
        literal = (c, f, r, lugar) == (0, 0, 0, 'primera linea') and tiempo in ('03/08', '03/09') and nombre != 'T1'
        return ('DESCARTADO' if literal else 'SIN_RESOLVER'), True, literal
    return (buena if nombre == 'T1' or fases.get(control) == fase else 'SIN_RESOLVER'), False, False


def preparar(base):
    for n in ('C1',) + tr.ENSAYOS:
        s.guardar(base / n / 'run/s/effective.json', dict(output='output'))
        s.guardar(base / n / 'run/s/records.json', dict(pasos=[]))
        (base / n / 'run/s/output').mkdir()
        s.guardar(base / n / 'ensayo.json', ev.ensayo_de('T2' if n == 'C1' else n))


def tanda(arg):
    """Lee una parte de AVISOS con tr.medir y tr.lectura_de; lo que no son avisos viene ya medido."""
    parte, medicion = arg
    malos, cuenta = [], collections.Counter()
    fuera = {t: {k: [] for k in tr.DOMINIO} for t in tr.PERIODOS}
    # la carga y la admisibilidad no dependen de los avisos: se calculan una vez
    perfiles = {n: ev.perfil(ev.ensayo_de(n)) for n in tr.ENSAYOS}
    admisible, incumple, *resto = ev.admisibilidad(medicion, ev.UMBRALES)
    torre = lambda run: tr.torre_por_periodo(run, perfiles['T2'], fuera)
    fijo = {k: v for k, v in medicion['transferencia'].items() if k not in ('avisos', 'torre', 'novedades')}
    etapas = medicion['transferencia']['etapas']
    with tempfile.TemporaryDirectory(prefix='g7-f8-') as tmp, \
            mock.patch.object(tr, 'C1', Path(tmp) / 'C1'), \
            mock.patch.object(ev, 'medir', lambda *a, **k: dict(medicion, controles=dict(medicion['controles']),
                                                                fallos={})), \
            mock.patch.object(ev, 'perfil', lambda ensayo: perfiles[ensayo['nombre']]), \
            mock.patch.object(ev, 'admisibilidad', lambda *a: (admisible, dict(incumple), *resto)), \
            mock.patch.object(tr, 'comprobar_clima', lambda *a: True), \
            mock.patch.object(tr, 'comparar_tamanos', lambda *a: ([], [])), \
            mock.patch.object(tr, 'etapas', lambda *a: ([], etapas)), \
            mock.patch.object(tr, 'prefijo', lambda *a: []), \
            mock.patch.object(tr, 'medidas', lambda m, run, P: dict(fijo, avisos=tr.avisos(run), torre=torre(run))), \
            mock.patch.object(tr, 'torre_de', lambda prueba: torre(prueba / 'run/s')):
        base = Path(tmp)
        preparar(base)
        for aviso in parte:
            texto = bloque(aviso)
            for fases in ESCENARIOS:
                for n in ('C1',) + tr.ENSAYOS:
                    pon = {x: texto if fases.get(n) == x else '' for x in FASES}
                    (base / n / 'run/s/output/eplusout.err').write_text(ERR.format(**pon))
                cuenta['casos'] += 1
                previa = 'CONTROL_OK', 'CONTROL_OK'
                for n, usa in (('T1', {'T1', 'C1'}), ('T2', {'T2', 'C1'}), ('T3', {'T3', 'T1', 'C1'})):
                    if not usa & set(fases):        # ni el ensayo ni su referencia llevan el aviso
                        continue
                    m = tr.medir(base, n)
                    espera, de_mas, descarta = esperada(aviso, fases, n)
                    control = {'T1': None, 'T2': 'ENVOLVENTE_ADMISIBLE', 'T3': 'CONTROL_OK'}[n]
                    leidas = [(n, tr.lectura_de(n, m, control), espera)]
                    if n == 'T1':
                        previa = leidas[0][1]['lectura'], espera
                    if n == 'T3':          # y la cadena completa, con la lectura que dio T1
                        leidas.append(('T3 tras T1', tr.lectura_de(n, m, previa[0]),
                                       espera if previa[1] == 'CONTROL_OK' else 'SIN_RESOLVER'))
                    for donde, l, debe in leidas:
                        cuenta.update(['lecturas', debe] + ['relevante de mas'] * de_mas)
                        fallo = []
                        if l['lectura'] != debe:
                            fallo.append('distinta de la esperada')
                        if de_mas and l['lectura'] in ('ACEPTADO', 'CONTROL_OK'):
                            fallo.append('relevante de mas aceptado')
                        if l['lectura'] == 'DESCARTADO' and not descarta:
                            fallo.append('descarte sin literal del 03/08 o 03/09')
                        malos += [(x, fases, donde, l['lectura'], debe, texto) for x in fallo]
    return cuenta, malos


@unittest.skipUnless('fork' in multiprocessing.get_all_start_methods(), 'reparte el barrido con fork: solo Linux')
class Barrido(unittest.TestCase):
    def test_9_barrido(self):
        tmp = Path(tempfile.mkdtemp(prefix='g7-f8-'))
        previo = tr.C1
        self.addCleanup(lambda: (setattr(tr, 'C1', previo), shutil.rmtree(tmp)))
        f8.c1_sintetico(tmp)
        s.armar(tmp / 'T2', 'T2', base=tmp)
        self.assertEqual(f8.evaluar(tmp, 'T2')['lectura'], 'ACEPTADO')
        medicion = obj(tmp / 'T2/medicion.json')
        with multiprocessing.get_context('fork').Pool(min(12, os.cpu_count() or 1)) as pool:
            partes = pool.map(tanda, [(AVISOS[i::48], medicion) for i in range(48)])
        cuenta, malos = collections.Counter(), []
        for c, m in partes:
            cuenta.update(c)
            malos += m
        print(f'\nbarrido: {len(COMPONENTES)} componentes x {len(FLUIDOS)} fluidos x {len(FRASES)} frases x '
              f'{len(LUGARES)} lugares x {len(TIEMPOS)} tiempos = {len(AVISOS)} avisos; '
              f'{len(ESCENARIOS)} escenarios con fase; {dict(cuenta)}')
        print('fallos:', dict(collections.Counter(m[0] for m in malos)))
        for clase in sorted({m[0] for m in malos}):
            print(clase, '| p. ej.:', next(m[1:] for m in malos if m[0] == clase))
        self.assertEqual((len(AVISOS), len(ESCENARIOS)), (9 * 6 * 8 * 2 * 6, 14))
        self.assertEqual(cuenta['casos'], len(AVISOS) * len(ESCENARIOS))
        self.assertGreater(min(cuenta[k] for k in ('CONTROL_OK', 'ACEPTADO', 'DESCARTADO', 'SIN_RESOLVER')), 0)
        self.assertEqual(len(malos), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
