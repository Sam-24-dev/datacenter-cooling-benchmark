"""Expedientes de ensayo sin motor: motor simulado + control_c real, y SQL/ESO/MTR de varios dias."""
import datetime
import hashlib
import json
import math
import os
import shutil
import sqlite3
from pathlib import Path

from comun import OUT, U, obj
import control_c
import estados as es
import evaluar_c
import expediente
import motor as sim

IMAGEN = 'sha256:490213595fa37a14a2a29912e50f4ac94a35c8924f6713f03756546c55d59a5b'
# Ubicaciones que escribiria el motor (LOCATION de cada EPW), escritas aqui aparte del codigo que se prueba
UBICACION = {'SGP': ('Singapore-Changi.Intl.AP SG SGP SRC-TMYx WMO#=486980', 1.37, 103.98, 8.0, 6.7),
             'GYE': ('Guayaquil-Olmedo.Intl.AP GY ECU SRC-TMYx WMO#=842030', -2.16, -79.88, -5.0, 5.8)}
ARCHIVOS = {'SGP': 'SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023',
            'GYE': 'ECU_GY_Guayaquil-Olmedo.Intl.AP.842030_TMYx.2009-2023'}
# El Dst que pondria el motor en 2025, escrito aqui aparte del codigo que se prueba
VERANO = (datetime.date(2025, 3, 9), datetime.date(2025, 11, 2))


def dst(mes, dia):
    return int(VERANO[0] <= datetime.date(2025, mes, dia) <= VERANO[1])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def guardar(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value))


def sellar(p):
    """Recalcula la cadena de huellas, como lo harian el contenedor y el supervisor."""
    w = p / 'run'
    lista = {f.relative_to(w).as_posix(): dict(sha256=sha(f), size=f.stat().st_size)
             for f in sorted(w.rglob('*')) if f.is_file() and f.name != 'outputs.json'}
    guardar(w / 'outputs.json', lista)
    salidas = {'outputs.json': sha(w / 'outputs.json')}
    guardar(p / 'S_run/outputs.json', salidas)
    guardar(p / 'S_run/receipt.json', dict(
        accepted=True, exit_code=0, client_exit_code=0, container_exit_code=0, image=IMAGEN,
        payload_sha256=sha(p / 'S_run/payload.py'), plan_sha256=sha(p / 'S_run/plan.json'),
        supervisor_sha256=evaluar_c.SUPERVISOR_SHA, prior_sha256=sha(p / 'freeze.json'),
        results=dict(stage_ok=True, engine_exit=0, outputs=salidas)))


def linea_eso(clima):
    _, lat, lon, tz, elev = UBICACION[clima]
    return f'1,RUN PERIOD 1,  {lat:.5f}, {lon:.5f},   {tz:.2f},   {elev:.2f}'


def linea_eio(clima):
    nombre, lat, lon, tz, elev = UBICACION[clima]
    return (f'! <Site:Location>, Location Name, Latitude, Longitude, Time Zone Number, Elevation\n'
            f'Site:Location,{nombre},{lat:.2f},{lon:.2f},{tz:.2f},{elev:.2f},101255,1.2035\n')


def armar(p, nombre, fisica=sim.fisica_fija, factor=None, base=None, umbrales=None, ensayo=None, iteraciones=None):
    """`umbrales` permite correr el motor con una consigna distinta de la firmada (pruebas de la etapa 2)."""
    """Prepara con el lanzador real y corre el motor simulado sobre lo preparado.
    `base`: directorio donde estan los ensayos anteriores (para las anclas)."""
    if not p.exists():
        p = expediente.preparar(nombre, base or p.parent, ensayo)      # `ensayo`: el de un episodio del dataset (F9)
    ensayo = obj(p / 'ensayo.json')
    u = obj(p / 'earth.json')['u']
    U_ = umbrales or U
    contrato = es.Contrato(U_, control_c.controlador_de(U_, ensayo), T=ensayo['T'],
                           horas=24 * ensayo['dias'])
    m = sim.Motor(ensayo['T'], dias=ensayo['dias'], dia_inicial=ensayo['dia_inicial'], fisica=fisica)
    ctl = control_c.Controlador(m, contrato, u, control_c.senales(obj(p / 'signals.json')), ensayo['dia_inicial'])
    m.correr(ctl)
    reg = json.loads(json.dumps(ctl.registro()))
    marco(p, ensayo['T'], reg)
    escribir_salidas(p, ensayo, reg, factor or {}, m.fis, iteraciones or {})
    sellar(p)
    return p


def marco(p, T, registro):
    (p / 'run/s').mkdir(parents=True, exist_ok=True)
    guardar(p / 'S_run/inspect-after.json', dict(Image=IMAGEN, State=dict(ExitCode=0, Status='exited')))
    guardar(p / 'run/s.exit.json', dict(exit_code=0))
    guardar(p / 'run/guard.exit.json', dict(exit_code=0))
    library = control_c.BIBLIOTECA_SHA
    guardar(p / 'run/guard/guard.json', dict(
        guard=True, physical=False, run_energyplus_llamado=False, estado_liberado=True,
        callbacks=[m for m, _ in control_c.CALLBACKS], library_sha256=library))
    guardar(p / 'run/s/motor.json', dict(run_energyplus_llamado=True))
    guardar(p / 'run/s/records.json', registro)
    guardar(p / 'run/s/effective.json', dict(building='plant.epJSON', output='output'))
    guardar(p / 'run/s/result.json', dict(engine_exit=0, pasos=len(registro['pasos']), library_sha256=library))


def escribir_salidas(p, ensayo, reg, factor, fis, iteraciones=None):
    """`iteraciones`: {(paso desde 1, subpaso desde 1): contador} del motor; los demas, 2."""
    T, dias = ensayo['T'], ensayo['dias']
    fechas = [datetime.date(2025, 1, 1) + datetime.timedelta(ensayo['dia_inicial'] - 1 + d) for d in range(dias)]
    calendario = [(f.month, f.day, f.strftime('%A').lower()) for f in fechas]
    senales = control_c.senales(obj(p / 'signals.json'))
    codigo = {(s['name'].casefold(), s['key'].casefold()): s['code'] for s in senales}
    out = p / 'run/s/output'
    out.mkdir(exist_ok=True)
    for n in ('eplusout.sql', 'eplusout.err', 'eplusout.end'):
        shutil.copyfile(OUT / n, out / n)
        os.chmod(out / n, 0o600)
    f8 = 'clima' in ensayo
    # sin avisos de torre de la corrida de R1: cada prueba anade los suyos
    err = [x for x in (out / 'eplusout.err').read_text().splitlines(keepends=True) if 'CoolingTower' not in x]
    (out / 'eplusout.err').write_text(''.join(err))
    if f8:
        # como el contenedor: copia el clima a su directorio de trabajo
        for ext in ('.epw', '.stat'):
            shutil.copyfile(p / (ARCHIVOS[ensayo['clima']] + ext), p / 'run/s' / (ARCHIVOS[ensayo['clima']] + ext))
            os.chmod(p / 'run/s' / (ARCHIVOS[ensayo['clima']] + ext), 0o600)
        import transferencia
        gye = ensayo['controlador'] == 'plan' and ensayo['clima'] == 'GYE'       # F9: tamanos de su propio clima
        c1 = transferencia.PREVIA / 'T1/run/s' if gye else transferencia.C1 / 'run/s'
        if not (c1 / 'effective.json').exists():       # aun no hay C1: los de la corrida sintetica de base
            c1 = OUT.parent
        ref = sqlite3.connect((c1 / obj(c1 / 'effective.json')['output'] / 'eplusout.sql').as_uri()
                              + '?mode=ro&immutable=1', uri=True)
        tamanos = ref.execute('select * from ComponentSizes').fetchall()
        ref.close()
    db = sqlite3.connect(out / 'eplusout.sql')
    db.row_factory = sqlite3.Row
    if f8:
        db.execute('delete from ComponentSizes')
        db.executemany(f"insert into ComponentSizes values ({','.join('?' * len(tamanos[0]))})", tamanos)
    dd = [dict(r) for r in db.execute('select * from ReportDataDictionary')]
    env = db.execute('select EnvironmentPeriodIndex from EnvironmentPeriods').fetchone()[0]
    r1 = {d['ReportDataDictionaryIndex']: [v for v, in db.execute(
        'select Value from ReportData join Time using(TimeIndex) where ReportDataDictionaryIndex=? '
        'order by Hour,Minute', (d['ReportDataDictionaryIndex'],))]
        for d in dd if d['ReportingFrequency'] == 'Zone Timestep'}
    db.execute('delete from ReportData')
    db.execute('delete from Time')
    db.execute('update Simulations set NumTimestepsPerHour=?', (T,))
    tiempos = []

    def tiempo(d, fin, dur, tipo=-1):
        mes, dia, tipo_dia = calendario[d]
        m_ = math.floor(fin + 0.5)
        row = (len(tiempos) + 1, 2025, mes, dia, m_ // 60, m_ % 60, dst(mes, dia), m_ - math.floor(fin - dur + 0.5), tipo,
               d + 1, tipo_dia.capitalize(), env, 0)
        db.execute('insert into Time values (?,?,?,?,?,?,?,?,?,?,?,?,?)', row)
        tiempos.append((d, fin - dur, fin))
        return row[0]

    paso, por_dia = 60 // T, 24 * T
    zonas = [tiempo(d, paso * (i + 1), paso) for d in range(dias) for i in range(por_dia)]
    subpasos, cual = [], []
    for i, p_ in enumerate(reg['pasos']):
        d, n = i // por_dia, p_['subpasos']
        inicio = paso * (i % por_dia)
        cual += [(i + 1, j + 1) for j in range(n)]
        subpasos += [zonas[i]] if n == 1 else [tiempo(d, inicio + paso * (j + 1) / n, paso / n) for j in range(n)]
    diarios = [tiempo(d, 1440, 1440, 2) for d in range(dias)]
    datos = []
    for d in dd:
        did, code = d['ReportDataDictionaryIndex'], codigo.get((d['Name'].casefold(), (d['KeyValue'] or '').casefold()))
        if d['ReportingFrequency'] == 'HVAC System Timestep':
            propias = iteraciones or {} if d['Name'] == 'HVAC System Solver Iteration Count' else {}
            datos += [(t, did, float(propias.get(x, 2.0))) for t, x in zip(subpasos, cual)]
            continue
        if d['ReportingFrequency'] == 'Daily':
            continue
        for i, p_ in enumerate(reg['pasos']):
            if code in control_c.LECTURAS:
                v = p_['readbacks'][code]
            elif code in p_['api']:
                v = p_['api'][code]
            elif code == 'cond_flow':       # la enfriadora recibe lo que da la bomba, salvo que la prueba lo fuerce
                v = fis[i].get('chiller_flow', p_['readbacks']['pump_flow'])
            elif d['Units'] in ('J', 'm3'):
                v = r1[did][(i // T) % 24] / T * factor.get(code, 1.0)
            else:
                v = r1[did][(i // T) % 24]
            datos.append((zonas[i], did, v))
    facility, = [d for d in dd if d['Name'] == 'Electricity:Facility' and d['ReportingFrequency'] == 'Zone Timestep']
    diario, = [d for d in dd if d['ReportingFrequency'] == 'Daily']
    for dia in range(dias):
        total = math.fsum(v for t, did, v in datos if did == facility['ReportDataDictionaryIndex']
                          and tiempos[t - 1][0] == dia)
        datos.append((diarios[dia], diario['ReportDataDictionaryIndex'], total))
    db.executemany('insert into ReportData (ReportDataIndex,TimeIndex,ReportDataDictionaryIndex,Value) '
                   'values (?,?,?,?)', [(n + 1, *x) for n, x in enumerate(datos)])
    db.commit()
    db.close()
    clima = ensayo.get('clima', 'SGP')
    _stream(out / 'eplusout.eso', [d for d in dd if d['ReportingFrequency'] != 'Daily'], datos, tiempos, calendario,
            linea_eso(clima))
    _stream(out / 'eplusout.mtr', [d for d in dd if d['IsMeter']], datos, tiempos, calendario, linea_eso(clima))
    _eio(out / 'eplusout.eio', fechas, clima)


def _eio(path, fechas, clima='SGP'):
    """La seccion de entorno, con el formato del eio de R1."""
    ini, fin = fechas[0], fechas[-1]
    path.write_text(f'Environment,RUN PERIOD 1,WeatherFileRunPeriod,{ini:%m/%d/%Y},{fin:%m/%d/%Y},{ini:%A},'
                    f'{len(fechas)},Use RunPeriod Specified Day,No,No,No,Yes,Yes,Clark and Allen\n'
                    f'Environment:Daylight Saving,Yes,InputFile,{VERANO[0]:%m/%d},{VERANO[1]:%m/%d}\n'
                    'Environment:WarmupDays,  3\n' + linea_eio(clima))
    os.chmod(path, 0o600)


def _stream(path, dd, datos, tiempos, calendario, entorno):
    nombres = {'Zone Timestep': 'TimeStep', 'HVAC System Timestep': 'Each Call', 'Daily': 'Daily'}
    lines = ['Program Version,EnergyPlus, Version 23.1.0-87ed9199d4, sintetico']
    for d in dd:
        n = 7 if d['ReportingFrequency'] == 'Daily' else 1
        clave = f"{d['KeyValue']}," if d['KeyValue'] else ''
        lines.append(f"{d['ReportDataDictionaryIndex']},{n},{clave}{d['Name']} [{d['Units'] or ''}] "
                     f"!{nombres[d['ReportingFrequency']]}")
    lines += ['End of Data Dictionary', entorno]
    ids = {d['ReportDataDictionaryIndex']: d for d in dd}
    registros = 0

    def orden(x):
        d, _, fin = tiempos[x[0] - 1]
        return d, fin, ids[x[1]]['ReportingFrequency'] == 'Daily', x[0]

    for t, did, v in sorted((x for x in datos if x[1] in ids), key=orden):
        d, start, end = tiempos[t - 1]
        mes, dia, tipo = calendario[d]
        if ids[did]['ReportingFrequency'] == 'Daily':
            lines += [f'3,{d + 1},{mes},{dia}, {dst(mes, dia)},{tipo.capitalize()}', f'{did},{v!r},0,0,0,0,0,0']
        else:
            hour = int((end - 1e-9) // 60) + 1
            base = (hour - 1) * 60
            lines += [f'2,{d + 1},{mes},{dia}, {dst(mes, dia)},{hour},{start - base:.2f},{end - base:.2f},{tipo.capitalize()}',
                      f'{did},{v!r}']
        registros += 1
    lines += ['End of Data', f' Number of Records Written=        {registros}']
    path.write_text('\n'.join(lines) + '\n')
    os.chmod(path, 0o600)
