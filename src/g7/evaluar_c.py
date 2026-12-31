"""Medicion, lectura y acreditacion de C1-C3. Biblioteca: no lanza ni evalua nada al importarla."""
import csv
import datetime
import hashlib
import json
import math
import sqlite3
import sys
import tempfile
from pathlib import Path

CAND = Path(__file__).resolve().parent
sys.path[:0] = [str(CAND)]

import contrato_t                     # noqa: E402
import control_c as cc                # noqa: E402
import estados as es                  # noqa: E402
import lector                         # noqa: E402
import trayectoria as tr              # noqa: E402
import evaluate_r1                    # noqa: E402  tamanos(), RHO
import mixed                          # noqa: E402  stamp()
import validator                      # noqa: E402
from evaluate_reference import warnings      # noqa: E402  contador SimHVAC historico
from science import expected_it              # noqa: E402
from sync_earth import effective             # noqa: E402
from rutas import CSV, LAB, PREVIA, RUN_R1   # noqa: E402  evidencia externa opcional; no se lee al importar

UMBRALES = json.loads((CAND / 'umbrales.json').read_bytes())
# huella del supervisor de contenedores que firmo los recibos; ese archivo no se publica
SUPERVISOR_SHA = 'a256b53876bde3847fc037bd6434aada11ba7b4009c94c0536dfacead0fda0ad'
ENSAYOS = ('C1', 'C2', 'C3')
COMPONENTES = ('chiller', 'fan', 'primary', 'secondary', 'condpump', 'tower')
CONTROLES = ('salidas', 'cadena', 'contrato', 'severe', 'simhvac', 'zona', 'utilizacion', 'consignas',
             'cobertura', 'caudal', 'tamanos_completos')
# simhvac, zona > 30 C y caudal frente a VAV se miden igual, pero deciden la admisibilidad
VALIDEZ = tuple(c for c in CONTROLES if c not in ('simhvac', 'zona', 'caudal'))
ANCLADOS = ('S_run/receipt.json', 'run/outputs.json', 'medicion.json', 'lectura.json')
# senales nuevas: tolerancias de F7B para lecturas nuevas (0.001 C o pp, 1 J), sin parte relativa
NUEVAS_TOL = dict(inlet=0.001, rh_inlet=0.001, dew=0.001, supply=0.001, cond_in=0.001, cond_out=0.001, secondary=1.0,
                  evap_out=0.001, plr=1e-6)      # F9: argumentos de las curvas
ZONA_MAX_EMS = 30
RHO_AGUA = 998.2
REGLA_DST = 'RunPeriodControl:DaylightSavingTime'
ORDINALES = ('1st', '2nd', '3rd', '4th', '5th')
SEMANA = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
MESES = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october',
         'november', 'december')
ESTADOS_SUP = ('NORMAL', 'PROTECCION', 'RECUPERACION')


class Rechazo(RuntimeError):
    """Un ensayo anterior no se puede acreditar: no se lanza, mide ni escribe nada."""


def need(ok, message):
    if not ok:
        raise ValueError(message)
    return True


def obj(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cero(value):
    return type(value) is int and value == 0


def conectar(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    db.row_factory = sqlite3.Row
    return db


def salida(run):
    return run / obj(run / 'effective.json')['output']


def series(run):
    """{(nombre, clave, frecuencia, unidad): [(sello, valor)]} de eplusout.sql."""
    db = conectar(salida(run) / 'eplusout.sql')
    try:
        rows = db.execute('select d.Name,d.KeyValue,d.ReportingFrequency,d.Units,t.SimulationDays,t.Month,t.Day,'
                          't.Hour,t.Minute,t.Interval,r.Value from ReportData r join ReportDataDictionary d '
                          'using(ReportDataDictionaryIndex) join Time t using(TimeIndex)').fetchall()
    finally:
        db.close()
    out = {}
    for name, key, frequency, unit, *stamp, value in rows:
        out.setdefault((name.casefold(), (key or '').casefold(), frequency, unit or ''), []).append((tuple(stamp), value))
    for points in out.values():
        points.sort()
    return out


def puntos(todas, senales, code):
    """(minutos, valor) de una senal de paso de zona."""
    s, = [x for x in senales if x['code'] == code]
    found = [v for (name, key, frequency, _), v in todas.items()
             if (name, key, frequency) == (s['name'].casefold(), s['key'].casefold(), 'Zone Timestep')]
    need(len(found) == 1, 'serie ausente o ambigua ' + code)
    return [(stamp[5], value) for stamp, value in found[0]]


def horaria(pts, T, suma, dias):
    """tr.horaria dia a dia."""
    need(len(pts) == 24 * T * dias, f'{len(pts)} pasos, se esperaban {24 * T * dias}')
    return [v for d in range(dias) for v in tr.horaria(pts[d * 24 * T:(d + 1) * 24 * T], T, suma)]


def fecha_regla(texto):
    """'2nd Sunday in March' -> fecha de 2025. Cualquier otra forma falla."""
    p = texto.lower().split()
    need(len(p) == 4 and p[0] in ORDINALES and p[1] in SEMANA and p[2] == 'in' and p[3] in MESES,
         f'regla de horario de verano no soportada: {texto!r}')
    primero = datetime.date(2025, MESES.index(p[3]) + 1, 1)
    dia = 1 + (SEMANA.index(p[1]) - primero.weekday()) % 7 + 7 * ORDINALES.index(p[0])
    return primero.replace(day=dia)     # un quinto que no existe: ValueError


def verano(planta):
    """(inicio, fin), ambos incluidos, del horario de verano de 2025 que declara la planta; None si no hay."""
    need(all(r.get('use_weather_file_daylight_saving_period') == 'No' for r in planta['RunPeriod'].values()),
         'horario de verano tomado del archivo de clima: no soportado')
    reglas = list(planta.get(REGLA_DST, {}).values())
    if not reglas:
        return None
    need(len(reglas) == 1 and set(reglas[0]) == {'start_date', 'end_date'},
         f'regla de horario de verano no soportada: {reglas}')
    inicio, fin = fecha_regla(reglas[0]['start_date']), fecha_regla(reglas[0]['end_date'])
    need(inicio < fin, 'horario de verano que cruza el fin de anio: no soportado')
    return inicio, fin


def calendario(dia_inicial, dias, planta):
    """[(mes, dia, tipo_dia, dst)] de cada dia simulado, con el Dst que pondra el motor."""
    rango = verano(planta)
    fechas = [datetime.date(2025, 1, 1) + datetime.timedelta(dia_inicial - 1 + d) for d in range(dias)]
    return [(f.month, f.day, f.strftime('%A').lower(), int(rango is not None and rango[0] <= f <= rango[1]))
            for f in fechas]


def comprobar_eio(path, planta):
    """El eio del ensayo declara, para el periodo de ejecucion, las fechas que salen de la planta."""
    propio, lineas = False, []
    for linea in path.read_text(encoding='utf-8', errors='replace').splitlines():
        campos = [c.strip() for c in linea.split(',')]
        if campos[0] == 'Environment':
            propio = len(campos) > 1 and campos[1].casefold() == 'run period 1'
        elif propio and campos[0] == 'Environment:Daylight Saving':
            lineas.append(campos[1:])
    rango = verano(planta)
    if rango is None:
        need(len(lineas) == 1 and lineas[0][:1] == ['No'], f'eio: horario de verano inesperado {lineas}')
    else:
        esperada = ['Yes', 'InputFile', *(f.strftime('%m/%d') for f in rango)]
        need(lineas == [esperada], f'eio: horario de verano {lineas}, se esperaba {esperada}')


def carga_csv(dia_inicial, dias):
    u = [float(x) for x in CSV.read_text().split()]
    return u[(dia_inicial - 1) * 24:(dia_inicial - 1 + dias) * 24]


def ensayo_de(nombre):
    """El ensayo.json que corresponde. C3 usa siempre el tramo de C2."""
    ep = UMBRALES['episodios']
    if nombre in UMBRALES['transferencia']:
        return dict(nombre=nombre, T=4, controlador='lazo_abierto', dia_inicial=ep[nombre], dias=ep['dias'],
                    tramo=nombre, clima=UMBRALES['transferencia'][nombre])
    need(nombre in ENSAYOS, f'ensayo desconocido {nombre}')
    tramo, ctl = ('C2', 'rbc') if nombre == 'C3' else (nombre, 'lazo_abierto')
    return dict(nombre=nombre, T=4, controlador=ctl, dia_inicial=ep[tramo], dias=ep['dias'], tramo=tramo)


def del_clima(c):
    return dict(ubicacion=tuple(float(c[k]) for k in ('lat', 'lon', 'tz', 'elev')), tol_bomba=c['tamanos_rel'])


def densidad(elevacion):
    """RHO de R1 (calculada a 6,7 m, Singapur) llevada a la elevacion del clima."""
    base = 1 - 2.25577e-05 * 6.7
    return evaluate_r1.RHO * ((1 - 2.25577e-05 * elevacion) / base) ** 5.2559


def perfil(ensayo):
    """Lo que la medicion necesita saber de un ensayo C o T."""
    return dict(**del_clima(cc.clima_de(UMBRALES, ensayo)), nombre=ensayo['nombre'], trayectoria=None, T=ensayo['T'], dias=ensayo['dias'], ensayo=ensayo,
                u=carga_csv(ensayo['dia_inicial'], ensayo['dias']), dia_inicial=ensayo['dia_inicial'],
                senales=cc.senales(obj(CAND / 'signals.json')),
                api=cc.TERMICAS + cc.INSTANTES + cc.MEDIDORES + cc.NUEVAS)


def error_utilizacion(cpu, inlet, factors, u, T):
    """Mayor |utilizacion inferida de la energia CPU de cada paso - u de su hora|."""
    need(len(cpu) == len(inlet) == len(u) * T, 'pasos de CPU incompletos')
    return max(abs(effective(c * T, t, factors) - u[i // T]) for i, (c, t) in enumerate(zip(cpu, inlet)))


def relectura(reg, ensayo):
    """Repite contrato y controlador con lo registrado: mismas acciones, estados y decisiones, y P_1 replicado."""
    U, T, dias = UMBRALES, ensayo['T'], ensayo['dias']
    contrato = es.Contrato(U, cc.controlador_de(U, ensayo), T, 24 * dias)
    inicial, emergencia = es.por_canal(U['inicial']), es.por_canal(U['emergencia'])
    flujo, temp = U['recuperacion']['tol_flujo'], U['recuperacion']['tol_temp']
    tolerancias = (flujo, flujo, temp, temp)
    previo = reg['estado_inicial']
    need(reg['tomados_iniciales'] == [] and len(previo) == 4
         and all(abs(a - b) <= t for a, b, t in zip(previo, inicial, tolerancias)),
         'el calentamiento no llego a las consignas iniciales')
    accion = contrato.accion_para(previo)
    pasos = reg['pasos']
    need(len(pasos) == 24 * dias * T, 'registro incompleto')
    for i, p in enumerate(pasos):
        hora, k = i // T, i % T + 1
        donde = f'paso {i + 1}'
        need((p['dia'], p['h'], p['k']) == (hora // 24 + 1, hora % 24 + 1, k), donde + ': desordenado')
        need(accion is None or p['accion'] == accion, donde + ': accion distinta de la del contrato')
        need(i or all(abs(a - b) <= t for a, b, t in zip(p['aplicadas'], inicial, tolerancias)), donde + ': inicio')
        if p['aplicadas'] != emergencia:
            peor = max(abs(a - tr.aplicar(j, previo[j], p['accion'][j])) for j, a in enumerate(p['aplicadas']))
            need(peor <= 1e-7, f'{donde}: aplicada a {peor} de la replica de P_1')
        leido = [p['readbacks'][n] for n in tr.ESTADOS]
        need(all(abs(a - b) <= t for a, b, t in zip(p['estado'], leido, tolerancias)), donde + ': estado')
        need(p['zona_max'] >= p['api']['zone'] - 0.001, donde + ': zona maxima menor que la media')
        medida = {n: p['api'][n] for n in es.MEDIAS + es.SUMAS}
        r = contrato.paso(p['aplicadas'], p['estado'], dict(medida, zona_max=p['zona_max']))
        need((p['sup'], p['tomados']) == (r['sup'], r['tomados']), donde + ': estado del supervisor')
        accion, previo = r['accion'], p['estado']
    sin = lambda ds: [{k: v for k, v in d.items() if k != 'latencia_ms'} for d in ds]
    return need(sin(reg['decisiones']) == sin(contrato.decisiones), 'decisiones distintas de las repetidas')


def ubicar(ancla, prueba):
    """Donde esta ahora un archivo anclado. La ruta escrita en freeze.json es la del equipo de origen: aqui dice que archivo es, y se
    busca en su lugar de <G7_LAB> (docs/REPRODUCIBILIDAD.md). Solo si ahi no hay nada se mira la original. La huella decide siempre."""
    p = ancla.replace('\\', '/').split('/')
    # un ensayo no se ancla a si mismo: con su mismo nombre es un intento de otra campana, y va a referencias/
    otros = {*ENSAYOS, *UMBRALES['transferencia']} - {prueba.absolute().name}
    piloto = next((i for i, n in enumerate(p) if n in otros), None)
    ref = next((i for i in range(len(p)) if p[i:i + 2] == ['run', 'ref']), None)
    if p[-1] == CSV.name:
        lugar = CSV
    elif ref is not None:
        lugar = RUN_R1.joinpath(*p[ref + 2:])
    elif piloto is not None:
        lugar = (prueba.parent if (prueba.parent / p[piloto]).is_dir() else PREVIA).joinpath(*p[piloto:])
    else:
        lugar = LAB.joinpath('referencias', *p[p.index('evidence') + 1 if 'evidence' in p else -1:])
    return Path(ancla) if not lugar.exists() and Path(ancla).is_file() else lugar


def anclas(prueba):
    """{lugar actual: huella} de lo anclado. Dos huellas distintas para un mismo lugar no se resuelven por el nombre: es una duda."""
    out = {}
    for ancla, digest in obj(prueba / 'freeze.json').get('anchors', {}).items():
        lugar = ubicar(ancla, prueba)
        if out.setdefault(lugar, digest) != digest:
            raise LookupError(f'ancla ambigua {ancla}: hay otra distinta para {lugar}')
    return out


def cadena(prueba):
    """S_run/receipt.json -> S_run/outputs.json -> run/outputs.json -> cada archivo; y lo congelado."""
    recibo, outs = obj(prueba / 'S_run/receipt.json'), obj(prueba / 'S_run/outputs.json')
    run = prueba / 'run'
    need(recibo['results']['outputs'] == outs and sha(run / 'outputs.json') == outs['outputs.json'],
         'recibo -> outputs.json roto')
    lista = obj(run / 'outputs.json')
    for name, entry in lista.items():
        need((run / name).stat().st_size == entry['size'] and sha(run / name) == entry['sha256'], 'huella ' + name)
    disco = {p.relative_to(run).as_posix() for p in run.rglob('*') if p.is_file()}
    need(disco == set(lista) | {'outputs.json'}, f'archivos fuera de la cadena {sorted(disco ^ set(lista))}')
    for key, name in (('payload_sha256', 'S_run/payload.py'), ('plan_sha256', 'S_run/plan.json'),
                      ('prior_sha256', 'freeze.json')):
        need(recibo[key] == sha(prueba / name), key + ' no coincide')
    need(recibo['supervisor_sha256'] == SUPERVISOR_SHA, 'supervisor distinto del de R1')
    congelado = obj(prueba / 'freeze.json')
    for name, digest in congelado['files'].items():
        need(sha(prueba / name) == digest, 'archivo congelado alterado ' + name)
    congelado['anchors']            # sin esa clave no hay nada que creer
    ancladas = anclas(prueba)
    faltan = [lugar for lugar in ancladas if not lugar.is_file()]
    for lugar, digest in ancladas.items():
        need(lugar in faltan or sha(lugar) == digest, f'ancla alterada {lugar}')
    if faltan:      # falta de evidencia, no una infraccion comprobada
        raise FileNotFoundError(f'faltan {len(faltan)} de {len(ancladas)} anclas: ' + ', '.join(map(str, faltan)))
    return True


def salidas(prueba):
    run = prueba / 'run/s'
    g = obj(prueba / 'run/guard/guard.json')
    need(cero(obj(prueba / 'run/guard.exit.json')['exit_code']), 'la etapa guard no salio 0')
    need(g['guard'] is True and g['physical'] is False and g['run_energyplus_llamado'] is False
         and g['estado_liberado'] is True and g['callbacks'] == [m for m, _ in cc.CALLBACKS]
         and g['library_sha256'] == validator.LIBRARY, 'recibo de la etapa guard')
    need(not any((prueba / 'run/guard').rglob('eplusout*')), 'la etapa guard dejo salidas del motor')
    r, inspect = obj(prueba / 'S_run/receipt.json'), obj(prueba / 'S_run/inspect-after.json')
    codes = (obj(run / 'result.json')['engine_exit'], obj(prueba / 'run/s.exit.json')['exit_code'], r['exit_code'],
             r['client_exit_code'], r['container_exit_code'], inspect['State']['ExitCode'])
    return need(r['accepted'] is True and all(map(cero, codes)) and inspect['State']['Status'] == 'exited'
                and inspect['Image'] == r['image'], f"accepted={r['accepted']!r} codigos={codes}")


def motor_arrancado(prueba):
    """Si se llego a llamar run_energyplus (marca previa a la llamada, o salidas del motor)."""
    run = prueba / 'run/s'
    return (run / 'motor.json').exists() or any(run.rglob('eplusout*'))


def conciliar(prueba, P, destino):
    """API-SQL, lecturas-SQL y SQL-ESO-MTR; escribe destino/receipt.json para el contrato."""
    run, T, dias = prueba / 'run/s', P['T'], P['dias']
    out = salida(run)
    pasos = obj(run / 'records.json')['pasos']
    need(len(pasos) == 24 * T * dias, 'registro incompleto')
    senales = P['senales']
    planta = obj(prueba / 'plant.epJSON')
    cal = calendario(P['dia_inicial'], dias, planta)
    comprobar_eio(out / 'eplusout.eio', planta)
    destino.mkdir(mode=0o700)
    sql_path = out / 'eplusout.sql'
    db = conectar(sql_path)
    try:
        dd = [dict(r) for r in db.execute('select * from ReportDataDictionary')]
        times = {r['TimeIndex']: dict(r) for r in db.execute('select * from Time')}
        data = db.execute('select TimeIndex,ReportDataDictionaryIndex,Value from ReportData').fetchall()
    finally:
        db.close()
    bydd = {d['ReportDataDictionaryIndex']: d for d in dd}
    for i in {t for t, _, _ in data}:
        t = times[i]
        d = t['SimulationDays']
        need(1 <= d <= dias and (t['Month'], t['Day'], t['Dst']) == (*cal[d - 1][:2], cal[d - 1][3]),
             f"Dst del SQL o fecha distinta en TimeIndex {i}: {(t['Month'], t['Day'], t['Dst'])}")
    crosschecks = {}
    for kind in ('eso', 'mtr'):
        subset = [d for d in dd if (d['IsMeter'] if kind == 'mtr' else d['ReportingFrequency'] != 'Daily')]
        external = lector.stream(out / ('eplusout.' + kind), subset, cal, P['ubicacion'])
        ids = {d['ReportDataDictionaryIndex'] for d in subset}
        n = 0
        for did in ids:
            rows = [(times[t], v) for t, d, v in data if d == did]
            frequency = bydd[did]['ReportingFrequency']
            propio = sorted((value, stamp) for (i, _), (value, stamp) in external.items() if i == did)
            propio.sort(key=lambda x: (x[1][0], x[1][5]))
            need(len(rows) == len(propio), f'filas SQL-{kind} {did}')
            rows.sort(key=lambda r: (r[0]['SimulationDays'], r[0]['Hour'] * 60 + r[0]['Minute'], r[0]['TimeIndex']))
            need(all(v == e for (_, v), (e, _) in zip(rows, propio)), f'valor SQL-{kind} {did}')
            if frequency == 'Zone Timestep':
                need([mixed.stamp(t) for t, _ in rows] == [s for _, s in propio], f'reloj SQL-{kind} {did}')
            elif frequency == 'HVAC System Timestep':
                sellos = [s for _, s in propio]
                need(len(sellos) == sum(p['subpasos'] for p in pasos), f'subpasos reales {did}')
                for d in range(1, dias + 1):
                    dia = [s for s in sellos if s[0] == d]
                    need(dia and dia[0][4] == 0 and dia[-1][5] == 1440
                         and all(abs(a[5] - b[4]) < 1e-6 for a, b in zip(dia, dia[1:])), f'subpasos reales {did}')
            n += len(rows)
        crosschecks[kind] = n
    todas = series(run)
    tol, schedule = (obj(CAND / 'tolerancias.json')[k] for k in ('lecturas', 'ems'))
    api, readbacks = [], []
    for code in P['api']:
        for i, ((_, value), paso) in enumerate(zip(puntos(todas, senales, code), pasos, strict=True), 1):
            limit = NUEVAS_TOL[code] if code in NUEVAS_TOL else tol['atol'][code] + tol['rtol'] * abs(value)
            api.append([i, code, paso['api'][code], value, limit])
    for code in cc.LECTURAS:
        limit = schedule['post_ems_abs' if code in cc.FLUJOS else 'schedule_abs']
        for i, ((_, value), paso) in enumerate(zip(puntos(todas, senales, code), pasos, strict=True), 1):
            readbacks.append([i, code, paso['readbacks'][code], value, limit])
    outputs = {}
    for name, rows in (('API-SQL.csv', api), ('lecturas-SQL.csv', readbacks)):
        malas = [r for r in rows if not abs(r[2] - r[3]) <= r[4]]
        need(not malas, f'{name}: {len(malas)} fuera de tolerancia, p. ej. {malas[:2]}')
        with (destino / name).open('x', newline='') as f:
            w = csv.writer(f)
            w.writerow(['paso', 'senal', 'api', 'sql', 'limite'])
            w.writerows(rows)
        outputs[name] = sha(destino / name)
    with (destino / 'receipt.json').open('x', newline='\n') as f:      # misma huella en Windows
        json.dump(dict(scientific_validation_pass=True, sql=sha(sql_path), API_SQL=len(api),
                       readbacks_SQL=len(readbacks), crosschecks=crosschecks, outputs=outputs), f, indent=2)


def caso_contrato(prueba, validacion):
    """Argumento de validator.evaluate, como lo arma evaluate_r1.contrato."""
    run = prueba / 'run/s'
    lista, insp = obj(prueba / 'run/outputs.json'), obj(prueba / 'S_run/inspect-after.json')
    rel = salida(run).relative_to(prueba / 'run')
    return dict(out=salida(run),
                expected={n: lista[(rel / n).as_posix()]['sha256'] for n in ('eplusout.sql', 'eplusout.end', 'eplusout.err')},
                identity=dict(image=insp['Image'], library_sha256=obj(run / 'result.json')['library_sha256']),
                exits=dict(engine=obj(run / 'result.json')['engine_exit'],
                           adapter=obj(prueba / 'run/s.exit.json')['exit_code'], container=insp['State']['ExitCode']),
                receipt=obj(validacion / 'receipt.json'), receipt_dir=validacion)


def tamano(tamanos, tipo, nombre, campo):
    v, = [v for k, v in tamanos.items() if k[0] == tipo and k[1].casefold() == nombre.casefold() and k[2] == campo]
    return v


def medir(prueba, P, validacion=None, referencia_r1=None):
    """Controles y medidas de un ensayo. Ausencia o excepcion = control fallido."""
    referencia_r1 = referencia_r1 or RUN_R1
    validacion = validacion or prueba / 'validacion'
    T, dias, u = P['T'], P['dias'], P['u']
    run = prueba / 'run/s'
    fallos, datos = {}, dict(energias=None, it=None, tamanos=None, caudal_max=None, vav=None, calentamiento=None)

    def intentar(name, fn):
        try:
            return fn()
        except Exception as exc:
            fallos[name] = f'{type(exc).__name__}: {exc}'
            return None

    senales = P['senales']
    registro = intentar('registro', lambda: obj(run / 'records.json'))
    pasos = lambda: need(len(registro['pasos']) == 24 * T * dias, 'registro incompleto') and registro['pasos']
    todas = intentar('series', lambda: series(run))

    def utilizacion():
        if P['ensayo']:
            plan = obj(prueba / 'earth.json')
            need(plan == dict(fuente_sha256=sha(CSV), u=u), 'earth.json distinto de la fuente Earth')
        n = len(u)
        need(registro['earth'] == [[H, k, u[min(H + (k == T), n) - 1]] for H in range(1, n + 1)
                                   for k in range(1, T + 1)], 'escrituras Earth del periodo')
        warm = registro['warmup']
        need(warm and len(warm) % (24 * T) == 0 and all(x == u[0] for x in warm), 'escrituras Earth del calentamiento')
        error = error_utilizacion([v for _, v in puntos(todas, senales, 'cpu')],
                                  [v for _, v in puntos(todas, senales, 'inlet')],
                                  expected_it(obj(prueba / 'plant.epJSON')), u, T)
        return need(error <= 1e-7, f'error de utilizacion {error}')

    def caudal():
        vav, = [v for k, v in evaluate_r1.tamanos(run).items()
                if k[0] == 'AirTerminal:SingleDuct:VAV:NoReheat' and k[2] == 'Design Size Maximum Air Flow Rate']
        datos.update(vav=vav * densidad(P['ubicacion'][3]), caudal_max=max(p['aplicadas'][0] for p in pasos()))
        return need(datos['caudal_max'] < datos['vav'], f"caudal {datos['caudal_max']} >= VAV {datos['vav']}")

    def contrato():
        conciliar(prueba, P, validacion)
        r = contrato_t.evaluate(caso_contrato(prueba, validacion), T, dias, len(P['api']))
        return need(r['verdict'] == 'ACCEPT', f"{r['verdict']} flags={r['flags']} {r['failed']}")

    def tamanos_completos():
        x, y = evaluate_r1.tamanos(run), evaluate_r1.tamanos(referencia_r1)
        need(set(x) == set(y), f'campos ausentes {sorted(set(y) - set(x))[:3]} o de mas {sorted(set(x) - set(y))[:3]}')
        if P['ensayo']:     # el RBC compara la bomba secundaria con la potencia de diseno de umbrales.json
            real = tamano(x, 'Pump:VariableSpeed', 'Chilled Water Loop Secondary Pump', 'Design Power Consumption')
            need(math.isclose(real, UMBRALES['rbc']['secundaria_diseno_W'], rel_tol=P['tol_bomba']),
                 f'potencia de diseno de la bomba secundaria {real}')
        return True

    checks = dict(
        salidas=lambda: salidas(prueba),
        cadena=lambda: cadena(prueba),
        contrato=contrato,
        severe=lambda: validator.severe_fatal(dict(out=salida(run))) is None,
        simhvac=lambda: need(warnings(salida(run))['counted_incidents'] == 0, 'incidencias SimHVAC'),
        zona=lambda: need(all(p['zona_max'] <= ZONA_MAX_EMS for p in pasos()), 'zona protegida'),
        utilizacion=utilizacion,
        consignas=lambda: relectura(registro, P['ensayo']),
        cobertura=lambda: contrato_t.cobertura(salida(run) / 'eplusout.sql', T, dias) is None,
        caudal=caudal,
        tamanos_completos=tamanos_completos)
    controles = {n: intentar(n, checks[n]) is True for n in CONTROLES}

    def energias():
        datos['energias'] = {c: math.fsum(horaria(puntos(todas, senales, c), T, True, dias)) for c in COMPONENTES}
        datos['it'] = horaria(puntos(todas, senales, 'inlet'), T, False, dias)
        datos['tamanos'] = [[list(k), v] for k, v in sorted(evaluate_r1.tamanos(run).items())]

    intentar('medidas', energias)

    def episodio():
        paso = lambda code: [v for _, v in puntos(todas, senales, code)]
        media = lambda code: horaria(puntos(todas, senales, code), T, False, dias)
        filas = pasos()
        datos['horas'] = {n: media(code) for n, code in (
            ('it', 'inlet'), ('rh_inlet', 'rh_inlet'), ('dew', 'dew'), ('zone', 'zone'), ('supply', 'supply'),
            ('set_air', 'set_air'))}
        datos['horas']['zona_max'] = [max(p['zona_max'] for p in filas[i:i + T]) for i in range(0, len(filas), T)]
        datos['pasos'] = dict(sup=[p['sup'] for p in filas], zona=paso('zone'), zona_max=[p['zona_max'] for p in filas],
                              it=paso('inlet'), rh=paso('rh_inlet'), fan=[p['aplicadas'][0] for p in filas],
                              cond=[p['aplicadas'][1] for p in filas], energia={c: paso(c) for c in COMPONENTES})
        datos['cond_max_lazo'] = RHO_AGUA * tamano(evaluate_r1.tamanos(run), 'PlantLoop', 'Condenser Water Loop',
                                                   'Maximum Loop Flow Rate')
        datos['decisiones'] = registro['decisiones']
        datos['latencia_ms'] = [d['latencia_ms'] for d in registro['decisiones']]

    def calentamiento():
        filas = registro.get('calentamiento')      # ausente en registros anteriores al candidato 4
        if filas is not None:
            protegidos = [i for i, f in enumerate(filas, 1) if f['proteccion']]
            datos['calentamiento'] = dict(pasos=len(filas), protecciones=len(protegidos),
                                          pasos_con_proteccion=protegidos,
                                          zona_max=max(f['zona_max'] for f in filas))

    if P['ensayo']:
        intentar('calentamiento', calentamiento)    # informativo: no decide validez ni admisibilidad
        intentar('episodio', episodio)
    return dict(ensayo=P['nombre'], T=T, trayectoria=P['trayectoria'], controles=controles, fallos=fallos,
                motor_arrancado=motor_arrancado(prueba), **datos)


def valido(m):
    return all(m['controles'].get(c) is True for c in VALIDEZ) and 'horas' in m


def admisibilidad(m, U):
    """Criterios sobre las 48 h evaluables. Devuelve (lectura, {criterio: horas}, informacion)."""
    a, T = U['admisibilidad'], 4
    h, p = m['horas'], m['pasos']
    previas, n = U['episodios']['horas_previas'], len(h['it'])
    horas, pasos = range(previas, n), range(previas * T, n * T)
    lo, hi = a['it']
    rocio_lo, rocio_hi = a['rocio']
    exceso = a['suministro_exceso'] + 1e-9
    malas = dict(
        proteccion=[s // T for s in pasos if p['sup'][s] == 'PROTECCION'],
        # incluye la heredada de las 24 h previas, que no deja ninguna proteccion evaluable
        recuperacion=[s // T for s in pasos if p['sup'][s] == 'RECUPERACION'],
        zona=[i for i in horas if h['zona_max'][i] >= a['zona_max']],
        it=[i for i in horas if not lo <= h['it'][i] <= hi],
        hr=[i for i in horas if h['rh_inlet'][i] > a['hr_max']],
        rocio=[i for i in horas if not rocio_lo <= h['dew'][i] <= rocio_hi],
        # la consigna inicial se alcanza en el calentamiento: se exigen las 48 h
        suministro=[i for i in horas if h['supply'][i] - h['set_air'][i] > exceso],
        # las recurrencias del motor no tienen hora: cualquier incidencia del episodio cuenta
        simhvac=[] if m['controles']['simhvac'] is True else list(horas),
        caudal=[s // T for s in pasos if p['fan'][s] >= m['vav'] or p['cond'][s] >= m['cond_max_lazo']])
    fallos = {k: sorted({i + 1 for i in v}) for k, v in malas.items() if v}
    energia = {c: math.fsum(p['energia'][c][s] for s in pasos) for c in COMPONENTES}
    por_estado = {}
    for e in ESTADOS_SUP:
        propios = [s for s in pasos if p['sup'][s] == e]
        por_estado[e] = dict(
            pasos=len(propios),
            energia_J=math.fsum(p['energia'][c][s] for c in COMPONENTES for s in propios),
            pasos_zona_29=sum(p['zona_max'][s] >= a['zona_max'] for s in propios),
            pasos_it_fuera=sum(not lo <= p['it'][s] <= hi for s in propios),
            pasos_hr_sobre_50=sum(p['rh'][s] > a['hr_max'] for s in propios))
    diseno = U['rbc']['secundaria_diseno_W']
    bomba = [p['energia']['secondary'][s] / (3600 / T) for s in pasos]
    info = dict(
        bomba_secundaria=dict(max_W=max(bomba), diseno_W=diseno, max_fraccion=max(bomba) / diseno,
                              horas_95_o_mas=sum(x >= 0.95 * diseno for x in bomba) / T),
        exceso_suministro_max_C=max(h['supply'][i] - h['set_air'][i] for i in horas),
        horas_it_fuera=sum(not lo <= h['it'][i] <= hi for i in horas),
        Kh_it_fuera=math.fsum(max(0, lo - h['it'][i]) + max(0, h['it'][i] - hi) for i in horas),
        horas_zona_sobre_29=sum(p['zona_max'][s] >= a['zona_max'] for s in pasos) / T,
        Kh_zona_sobre_29=math.fsum(max(0, p['zona'][s] - a['zona_max']) for s in pasos) / T,
        horas_hr_sobre_50=sum(h['rh_inlet'][i] > a['hr_max'] for i in horas),
        activaciones_ems=sum(p['sup'][s] == 'PROTECCION' and p['sup'][s - 1] != 'PROTECCION' for s in pasos),
        energia_J_48h=energia, por_estado=por_estado,
        latencia_ms=dict(media=math.fsum(m['latencia_ms']) / len(m['latencia_ms']), max=max(m['latencia_ms'])))
    return 'ENVOLVENTE_A_REVISAR' if fallos else 'ENVOLVENTE_ADMISIBLE', fallos, info


def canales(m, U):
    """Diagnostico de C3 por canal sobre las decisiones para las 48 h evaluables. No es criterio."""
    previas = U['episodios']['horas_previas']
    decisiones = [d for d in m['decisiones'] if d['hora'] > previas]
    out = {}
    for j, nombre in enumerate(es.NOMBRES):
        propias = [d for d in decisiones if j not in d['tomados']]
        pct = lambda cond: 100 * sum(map(cond, propias)) / len(propias) if propias else None
        topes = U['envolvente'][nombre]
        out[nombre] = dict(
            decisiones=len(propias), en_manos_del_supervisor=len(decisiones) - len(propias),
            en_el_limite_pct=pct(lambda d: d['final'][j] in topes),
            recortadas_pct=pct(lambda d: abs(d['propuesta'][j] - d['final'][j]) > 1e-9),
            sin_cambio_pct=pct(lambda d: abs(d['final'][j] - d['previa'][j]) <= 1e-9),
            con_seguridad_pct=pct(lambda d: d['seguridad']))
    return out


def admisible(m):
    return valido(m) and admisibilidad(m, UMBRALES)[0] == 'ENVOLVENTE_ADMISIBLE'


def puede_seguir(mediciones, siguiente):
    """C2 necesita C1 valido; C3 necesita C1 y C2 admisibles."""
    previos_ = ENSAYOS[:ENSAYOS.index(siguiente)]
    if siguiente in mediciones or not all(n in mediciones for n in previos_):
        return False
    exige = admisible if siguiente == 'C3' else valido
    return all(exige(mediciones[n]) for n in previos_)


def lectura_de(mediciones, nombre):
    """El contenido de <nombre>/lectura.json, dadas las mediciones hasta ese ensayo."""
    m = mediciones[nombre]
    if not valido(m):
        lectura = dict(lectura='NO_VALIDO', fallos={c: m['fallos'].get(c, 'falso') for c in VALIDEZ
                                                    if m['controles'].get(c) is not True}
                       if 'fallos' in m else {})
    else:
        clase, fallos, info = admisibilidad(m, UMBRALES)
        lectura = dict(lectura=clase, fallos=fallos, info=info)
        if nombre == 'C3':
            lectura['canales'] = canales(m, UMBRALES)
    hasta = {n: mediciones[n] for n in ENSAYOS[:ENSAYOS.index(nombre) + 1]}
    parar = nombre == ENSAYOS[-1] or not puede_seguir(hasta, ENSAYOS[ENSAYOS.index(nombre) + 1])
    lectura.update(ensayo=nombre, motor_arrancado=m.get('motor_arrancado'), parar=parar,
                   calentamiento=m.get('calentamiento'),
                   fiabilidad='NUMERICALLY_INCONCLUSIVE', F7C_READY=False)
    return lectura


def exigir(ok, message):
    if not ok:
        raise Rechazo(message)


def guardado(base, nombre, rel):
    try:
        return obj(base / nombre / rel)
    except (OSError, ValueError) as exc:
        raise Rechazo(f'{nombre}: falta o no se lee {rel} (ausente o fuera de secuencia): {exc}') from exc


def distintos(a, b):
    """Claves cuyo JSON difiere; estricto: 1 no es true."""
    return sorted(k for k in set(a) | set(b)
                  if k not in a or k not in b or json.dumps(a[k], sort_keys=True) != json.dumps(b[k], sort_keys=True))


def anclas_de_anteriores(base, nombre):
    """El freeze.json de <nombre> ancla, tal como estan, los archivos de todos sus anteriores."""
    guardado(base, nombre, 'freeze.json')
    ancladas = anclas(base / nombre)
    for previo in ENSAYOS[:ENSAYOS.index(nombre)]:
        for rel in ANCLADOS:
            path = base / previo / rel
            exigir(path.is_file() and ancladas.get(path) == sha(path),
                   f'ancla de {nombre}: {previo}/{rel} no coincide o falta')


def acreditar(base, nombre, anteriores):
    """Unica via para creer un ensayo ya evaluado: recalcularlo desde su evidencia y exigir igualdad exacta."""
    prueba = base / nombre
    medicion, lectura = guardado(base, nombre, 'medicion.json'), guardado(base, nombre, 'lectura.json')
    ensayo = guardado(base, nombre, 'ensayo.json')
    exigir(ensayo == ensayo_de(nombre), f'{nombre}: ensayo.json no es el que corresponde')
    with tempfile.TemporaryDirectory(prefix='g7-c-') as tmp:
        validacion = Path(tmp) / 'validacion'
        nueva = json.loads(json.dumps(medir(prueba, perfil(ensayo), validacion=validacion)))
        campos = distintos(medicion, nueva)
        exigir(not campos, f'{nombre}: medicion.json no coincide con su evidencia en {campos}; '
                           f'fallos al recalcular: {nueva["fallos"]}')
        a, b = ({f.name: sha(f) for f in d.iterdir()} if d.is_dir() else {}
                for d in (prueba / 'validacion', validacion))
        for name in distintos(a, b):
            raise Rechazo(f'{nombre}: validacion/{name} no coincide con lo recalculado')
    campos = distintos(lectura, json.loads(json.dumps(lectura_de({**anteriores, nombre: nueva}, nombre))))
    exigir(not campos, f'{nombre}: lectura.json no coincide en {campos}')
    anclas_de_anteriores(base, nombre)
    return nueva


def previos(base, nombre):
    """Mediciones acreditadas de todo lo anterior a <nombre>; rechaza lo ausente, sobrante o fuera de secuencia."""
    exigir(nombre in ENSAYOS, f'{nombre}: solo existen {list(ENSAYOS)}')
    i = ENSAYOS.index(nombre)
    for sobrante in ENSAYOS[i + 1:]:
        exigir(not (base / sobrante).exists(), f'{sobrante}: sobrante, fuera de secuencia')
    mediciones = {}
    for previo in ENSAYOS[:i]:
        mediciones[previo] = acreditar(base, previo, mediciones)
    if (base / nombre / 'freeze.json').exists():
        anclas_de_anteriores(base, nombre)
    exigir(puede_seguir(mediciones, nombre), 'fuera de secuencia, o un ensayo anterior paro la serie')
    return mediciones
