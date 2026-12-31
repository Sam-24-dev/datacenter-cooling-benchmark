"""Lectura de un episodio del dataset (protocolo v3.1, 2, 6.2 y 6.3): VALIDO, NO_VALIDO o SIN_RESOLVER, y etiquetas.

Usa los controles de evaluar_c y transferencia sin tocarlos. Uso: python3 -I -B evaluar_d.py <directorio> <destino>
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

CAND = Path(__file__).resolve().parent
sys.path[:0] = [str(CAND)]

import control_c as cc           # noqa: E402
import dominio as dm             # noqa: E402
import estados as es             # noqa: E402
import evaluar_c as ev           # noqa: E402
import plan_acciones as pa       # noqa: E402
import politicas                 # noqa: E402
import transferencia as tr       # noqa: E402

need = ev.need
# tamanos y avisos de cada clima: (corrida, huella del SQL, huella del .err)
REFERENCIAS = {
    'SGP': (tr.C1 / 'run/s', 'aa061b4959461553e5412a3c657293de1ad020fe9f7d228ac2c659fb2f4b3d43',
            '65817028d88ec6fded60924a6896682b8a4cde306ca3ac8a1ac613ccdd1e1d0d'),
    'GYE': (tr.PREVIA / 'T1/run/s', '804938c8295c51d4da1e6f68bbc388631316960474caa5608168c2aed50e6733',
            '1f136085d4179ab93a1465a65df369c2775fc79956704c76c6147f45ed1e0ee1')}
N_TAMANOS, TOL_TAMANO = 54, 1e-6
TOL_CONSIGNA = (1e-4, 1e-4, 1e-7, 1e-7)      # kg/s y C, absolutas
CPU_DISENO_W = 15000013.354752
MAX_SIMHVAC_PCT = 5
HEREDADOS = ('salidas', 'cadena', 'contrato', 'severe', 'utilizacion', 'consignas', 'cobertura')
PROPIOS = ('ensayo', 'clima', 'tamanos', 'prefijo', 'causalidad', 'intervenciones', 'consigna_limitada', 'cierres', 'curvas')
# Los pilotos no son episodios del dataset. Lo que no se les puede pedir, y por que; a nadie mas se le perdona nada.
SIN_REGISTRO_F9 = {'ensayo': 'no sale del plan de acciones',
                   'cierres': 'su adaptador no guardaba los cierres ni los canales intervenidos',
                   'curvas': 'su adaptador no guardaba cada subpaso: el dominio se lee en la media de cada paso'}
OTRO_ARRANQUE = {'prefijo': 'sus primeras 24 h no son el prefijo comun del protocolo v3.1'}
NO_APLICA = {n: dict(SIN_REGISTRO_F9, **(OTRO_ARRANQUE if n in ('C2', 'C3') else {}))
             for n in ('C1', 'C2', 'C3', 'T1', 'T2', 'T3')}
FECHADA = re.compile(r'\*\* Warning \*\* SimHVAC: Maximum iterations \((\d+)\) exceeded for all HVAC loops, at '
                     r'RUN PERIOD 1, (\d\d)/(\d\d) (\d\d):\s*(\d+) - (\d\d):\s*(\d+)$')
RECURRENTE = re.compile(r'\*\* Warning \*\* SimHVAC: Exceeding Maximum iterations for all HVAC loops, '
                        r'during RUN PERIOD 1 continues$')
# Lo que el motor escribe debajo de esos dos avisos (textos literales de 23.1.0-87ed9199d4). Otra linea es un aviso nuevo
_MAGNITUD = '(?:mass flow rate|humidity ratio|temperature|energy)'
SIGUE_FECHADA = re.compile(
    r'\*\*\s+~~~\s+\*\*\s*(?:The solution for (?:one or more of the Air Loop HVAC systems|zone HVAC equipment|non-zone equipment|'
    r'one or more plant systems|on-site electric generators) did not appear to converge|'
    r'\.\.\.use Output:Diagnostics,DisplayExtraWarnings; to show more details on each max iteration exceeded\.|'
    rf'(?:Air|Plant) System Named = [^,;=]+ did not converge for {_MAGNITUD}|'
    r'Check values should be zero\. Most Recent values listed first\.|'
    rf'(?:Demand-to-Supply interface|Supply-to-Demand interface|Supply-to-demand interface deck [12]) {_MAGNITUD} '
    r'check value iteration history trace: [-+\d.,E ]*)')
SIGUE_RECURRENTE = re.compile(r'\*+\s+\*\*\s+~~~\s+\*\*\s*(?:This error occurred \d+ total times;|during Warmup \d+ times;|'
                              r'during Sizing \d+ times\.)')
FECHADAS_MAX = 14       # el motor fecha las 14 primeras y despues solo cuenta


def tamanos(run):
    """{(tipo, nombre, descripcion, unidad, ocurrencia): valor} en el orden de ComponentSizesIndex."""
    db = ev.conectar(ev.salida(run) / 'eplusout.sql')
    try:
        filas = db.execute('select CompType,CompName,Description,Units,Value from ComponentSizes '
                           'order by ComponentSizesIndex').fetchall()
    finally:
        db.close()
    veces, out = Counter(), {}
    for *clave, valor in filas:
        veces[tuple(clave)] += 1
        out[(*clave, veces[tuple(clave)])] = valor
    return out


def comparar_tamanos(x, r):
    """Los 54 registros contra la referencia de su clima. Cero exige cero."""
    need(len(r) == N_TAMANOS, f'la referencia tiene {len(r)} tamanos')
    need(set(x) == set(r), f'tamanos ausentes {sorted(set(r) - set(x))[:3]} o de mas {sorted(set(x) - set(r))[:3]}')
    fuera = [(k, r[k], x[k]) for k in r if not (isinstance(x[k], (int, float)) and math.isfinite(x[k])
                                                and abs(x[k] - r[k]) <= TOL_TAMANO * abs(r[k]))]
    return need(not fuera, f'{len(fuera)} tamanos fuera de {TOL_TAMANO} relativo, p. ej. {fuera[:2]}')


def referencia(clima):
    run, sql, err = REFERENCIAS[clima]
    ev.exigir(ev.sha(ev.salida(run) / 'eplusout.sql') == sql and ev.sha(ev.salida(run) / 'eplusout.err') == err,
              f'la referencia de {clima} no es la congelada')
    return run


def repetir(reg, ensayo):
    """Contrato alimentado solo con senales permitidas (sin HR de zona): (contrato, cierre de cada paso)."""
    contrato = es.Contrato(ev.UMBRALES, cc.controlador_de(ev.UMBRALES, ensayo), ensayo['T'], 24 * ensayo['dias'])
    pasos = []
    for p in reg['pasos']:
        medida = {n: p['api'][n] for n in es.MEDIAS + es.SUMAS if n != 'rh_zone'}
        pasos.append(contrato.paso(p['aplicadas'], p['estado'], dict(medida, zona_max=p['zona_max'])))
    return contrato, pasos


def causalidad(reg, contrato):
    sin = lambda ds: [{k: v for k, v in d.items() if k != 'latencia_ms'} for d in ds]
    need([d['hora'] for d in reg['decisiones']] == list(range(2, contrato.horas + 1)), 'decisiones y horas desparejas')
    return need(sin(reg['decisiones']) == sin(contrato.decisiones), 'una decision no sale de sus cierres permitidos')


def prefijo(reg):
    """Horas 1-24 escritas aqui aparte de la politica: suministro y agua suben 0,5 C por hora hasta 15,5 y 8.
    Con un canal en manos del supervisor la escalera se retrasa: solo se exige la consigna propuesta."""
    final = [900, 400, 15.5, 8]
    comun = [d for d in reg['decisiones'] if d['hora'] <= politicas.PREFIJO_H]
    need(len(comun) == politicas.PREFIJO_H - 1, 'prefijo incompleto')
    primera_intervencion = next((i // 4 + 1 for i, p in enumerate(reg['pasos']) if p['sup'] != 'NORMAL'), math.inf)
    for d in comun:
        h = d['hora']
        need(d['propuesta'] == final, f'hora {h} del prefijo: consigna propuesta {d["propuesta"]}')
        if h <= primera_intervencion:
            escalera = [900, 400, min(11 + 0.5 * (h - 1), 15.5), min(5.6 + 0.5 * (h - 1), 8)]
            need(all(abs(a - b) <= 1e-9 for a, b in zip(d['final'], escalera)), f'hora {h} del prefijo: {d["final"]}')
    return True


def intervenciones(reg):
    """Ninguna consigna de emergencia sin que la zona pasara de 30 C en el paso anterior."""
    emergencia = es.por_canal(ev.UMBRALES['emergencia'])
    antes = reg['calentamiento'][-1]['zona_max']
    for i, p in enumerate(reg['pasos'], 1):
        need(p['aplicadas'] != emergencia or antes > ev.ZONA_MAX_EMS, f'paso {i}: proteccion con la zona a {antes}')
        antes = p['zona_max']
    return True


def consigna_limitada(reg, repetidos):
    """Pasos y canales sin intervencion: la limitada en doble precision contra la aplicada y su realimentacion."""
    malas = []
    for i, (p, r) in enumerate(zip(reg['pasos'], repetidos, strict=True), 1):
        for j, tol in enumerate(TOL_CONSIGNA):
            if j not in r['intervenidos']:
                pedida, aplicada, leida = r['vigente'][j], p['aplicadas'][j], p['estado'][j]
                if not (abs(aplicada - pedida) <= tol and abs(leida - aplicada) <= tol):
                    malas.append((i, es.NOMBRES[j], pedida, aplicada, leida))
    return need(not malas, f'{len(malas)} consignas distintas de la limitada, p. ej. {malas[:2]}')


def cierres(reg, contrato, repetidos):
    """Los cierres y canales intervenidos guardados son los que salen de repetir el contrato."""
    need(len(reg['cierres']) == contrato.horas, 'cierres incompletos')
    for h, (a, b) in enumerate(zip(reg['cierres'], contrato.cierres), 1):
        need(es.vista(a) == es.vista(json.loads(json.dumps(b))), f'cierre de la hora {h} distinto del recalculado')
    return need([p['intervenidos'] for p in reg['pasos']] == [r['intervenidos'] for r in repetidos],
                'canales intervenidos distintos de los recalculados')


def curvas(reg):
    """Cada paso guarda los argumentos de las curvas de todos sus subpasos, coherentes con sus medias."""
    for i, p in enumerate(reg['pasos'], 1):
        need(len(p['curvas']) == p['subpasos'], f'paso {i}: argumentos de curvas incompletos')
        for j, n in enumerate(('evap_out', 'cond_in', 'plr')):
            media = math.fsum(c[j] for c in p['curvas']) / p['subpasos']
            need(abs(media - p['api'][n]) <= 1e-6, f'paso {i}: {n} por subpaso no da la media')
    return True


def simhvac(run, P, planta):
    """Situa cada incidencia de iteraciones: el contador de cada subpaso (SQL) contra los avisos del .err.

    Cuando el motor parte un paso de zona, descarta el primer intento completo: pudo avisar y no queda en el SQL.
    Devuelve las horas (desde 1) con incidencia; `motivo` si no se puede conciliar con certeza."""
    T, H = P['T'], 24 * P['dias']
    limite = next(iter(planta.get('ConvergenceLimits', {}).values()), {}).get('maximum_hvac_iterations', 20)
    db = ev.conectar(ev.salida(run) / 'eplusout.sql')
    try:
        filas = db.execute("select t.SimulationDays,t.Hour*60+t.Minute,r.Value from ReportData r join ReportDataDictionary d "
                           "using(ReportDataDictionaryIndex) join Time t using(TimeIndex) where t.WarmupFlag=0 and "
                           "d.Name='HVAC System Solver Iteration Count' and d.ReportingFrequency='HVAC System Timestep' "
                           'order by 1,2,t.TimeIndex').fetchall()
    finally:
        db.close()
    por_paso = [[] for _ in range(T * H)]
    for dia, fin, valor in filas:
        por_paso[(dia - 1) * 24 * T + math.ceil(fin * T / 60) - 1].append(valor)
    out = dict(incidencias=0, fechadas=0, recurrentes=0, horas=[], motivo=None)

    def dudoso(motivo):
        return dict(out, motivo=motivo)
    if not all(por_paso):
        return dudoso('el SQL no tiene el contador de iteraciones de todos los pasos')

    eventos = []        # (inicio, fin en minutos del episodio, hora, seguro) en el orden en que ocurrieron
    for i, valores in enumerate(por_paso):
        ini, n, hora = i * 60 / T, len(valores), i // T + 1
        if n > 1:
            eventos.append((ini, ini + 60 / T, hora, False))
        eventos += [(ini + 60 / T * j / n, ini + 60 / T * (j + 1) / n, hora, True)
                    for j, v in enumerate(valores) if v > limite]
    dias = {(m, d): k for k, (m, d, _, _) in enumerate(ev.calendario(P['dia_inicial'], P['dias'], planta))}
    fechadas, recurrentes = [], 0
    for bloque in tr.bloques(run):
        if 'simhvac' not in ' '.join(bloque).lower():
            continue
        cabeza = bloque[0][bloque[0].find('** Warning'):]
        x = FECHADA.search(cabeza)
        if x and int(x[1]) == limite and (int(x[2]), int(x[3])) in dias:
            base = dias[int(x[2]), int(x[3])] * 1440
            fechadas.append((base + int(x[4]) * 60 + int(x[5]), base + int(x[6]) * 60 + int(x[7])))
            continue
        texto = ' '.join(bloque)
        total = re.search(r'This error occurred\s+(\d+)\s+total times', texto)
        ajenas = re.findall(r'during (?:Warmup|Sizing)\s+(\d+)\s+times', texto)
        if not (RECURRENTE.search(cabeza) and total and len(ajenas) == 2 and not any(map(int, ajenas))) or recurrentes:
            return dudoso(f'aviso SimHVAC que no se puede situar: {bloque[0]}')
        recurrentes = int(total[1])
    out.update(incidencias=len(fechadas) + recurrentes, fechadas=len(fechadas), recurrentes=recurrentes)
    if len(fechadas) > FECHADAS_MAX or recurrentes and len(fechadas) != FECHADAS_MAX:
        return dudoso('los avisos fechados y los recurrentes no cuadran entre si')

    pendientes, horas = iter(eventos), set()
    for ini, fin in fechadas:
        for a, b, hora, seguro in pendientes:
            if abs(a - ini) <= 1 and abs(b - fin) <= 1:       # el motor redondea a minutos
                horas.add(hora)
                break
            if seguro:
                return dudoso(f'una incidencia del SQL en la hora {hora} no tiene su aviso')
        else:
            return dudoso(f'el aviso fechado en el minuto {ini} no tiene su incidencia en el SQL')
    resto = list(pendientes)
    seguras, posibles = [e[2] for e in resto if e[3]], [e[2] for e in resto if not e[3]]
    sobran = recurrentes - len(seguras)
    if not 0 <= sobran <= len(posibles) or not recurrentes and seguras:
        return dudoso(f'{recurrentes} recurrencias para {len(seguras)} incidencias del SQL')
    horas |= set(seguras)
    if sobran == len(posibles) and sobran:
        horas |= set(posibles)
    elif sobran and not set(posibles) <= horas:
        return dudoso(f'{sobran} recurrencias sin hora posible de determinar')
    return dict(out, horas=sorted(horas))


def afectadas(horas, H):
    """Las horas marcadas y sus siguientes dentro del episodio."""
    return sorted(set(horas) | {h + 1 for h in horas if h < H})


def excede(n, H):
    return 100 * n > MAX_SIMHVAC_PCT * H


def de_simhvac(bloque):
    """Lo lee entero la regla de SimHVAC: esta en la cabecera y debajo no hay ninguna linea que esa regla no conozca."""
    sigue = SIGUE_RECURRENTE if RECURRENTE.search(bloque[0]) else SIGUE_FECHADA
    return 'simhvac' in bloque[0].lower() and all(map(sigue.fullmatch, bloque[1:]))


def avisos_nuevos(run, P, ref):
    """Bloques que no estan en la referencia de su clima, sin los que tienen regla propia: bulbo, aproximacion, rango y SimHVAC."""
    n = tr.novedades(run, P, ref, ref)
    return [b for b in n['relevantes'] + n['otros'] + n['caudal'] if not de_simhvac(b['texto'])]


def termicas(c, respuesta):
    """Infracciones termicas de una hora: se etiquetan, no invalidan ni excluyen."""
    a = ev.UMBRALES['admisibilidad']
    return [n for n, mal in (
        ('zona', max(respuesta['zona_max']) >= a['zona_max']),
        ('it', not a['it'][0] <= c['inlet'] <= a['it'][1]), ('hr', c['rh_inlet'] > a['hr_max']),
        ('rocio', not a['rocio'][0] <= c['dew'] <= a['rocio'][1]),
        ('suministro', c['supply'] - c['set_air'] > a['suministro_exceso'] + 1e-9)) if mal]


def tabla(prueba, P, reg, contrato, repetidos, sim, energia):
    """Una fila por hora (6.5): lo permitido al cierre, la respuesta de esa hora, la torre y todas sus etiquetas."""
    T, H, planta = P['T'], contrato.horas, ev.obj(prueba / 'plant.epJSON')
    lim = dm.limites(planta)
    diseno, = [v for k, v in tamanos(prueba / 'run/s').items() if k[0] == dm.TORRE and k[2] == 'Design Water Flow Rate']
    torre, politica = dm.Torre(planta, diseno), {d['hora']: d.get('politica', P['nombre']) for d in contrato.decisiones}
    propias = set(sim['horas'])
    siguientes = set(afectadas(propias, H)) - propias
    if P['nombre'] in NO_APLICA:        # sin subpasos guardados: la media de cada paso, del SQL
        todas = ev.series(prueba / 'run/s')
        medias = [[v for _, v in ev.puntos(todas, P['senales'], c)] for c in ('evap_out', 'cond_in', 'plr')]
        argumentos = [[list(x)] for x in zip(*medias, strict=True)]
    else:
        argumentos = [p['curvas'] for p in reg['pasos']]
    filas = []
    for h in range(1, H + 1):
        i = slice(T * (h - 1), T * h)
        pasos, rep, c = reg['pasos'][i], repetidos[i], contrato.cierres[h - 1]
        causas = {x['sup'].lower() for x in rep} - {'normal'}
        causas |= {'intervencion'} if c['intervenidos'] else set()
        for p, sub in zip(pasos, argumentos[i]):
            causas |= dm.causas(sub, p['aplicadas'][es.WATER], lim)
        causas |= ({'simhvac'} if h in propias else set()) | ({'simhvac_siguiente'} if h in siguientes else set())
        api = lambda n: [p['api'][n] for p in pasos]
        respuesta = dict(it=api('inlet'), hr=api('rh_inlet'), rocio=api('dew'), suministro=api('supply'),
                         consignas=[p['aplicadas'] for p in pasos], zona_max=[p['zona_max'] for p in pasos],
                         sup=[x['sup'] for x in rep], energia_J={n: math.fsum(v[i]) for n, v in energia.items()})
        filas.append(dict(hora=h, politica=politica.get(h, 'prefijo'), cierre=es.vista(c), respuesta=respuesta,
                          torre=[torre.paso(p['readbacks']['pump_flow'], p['api']['cond_out']) for p in pasos],
                          causas=sorted(causas), termicas=termicas(c, respuesta)))
    return filas


def medir(prueba, validacion):
    """Controles, medidas y etiquetas de un episodio. Una excepcion es un control fallido, nunca un permiso."""
    prueba = Path(prueba)
    ensayo = ev.obj(prueba / 'ensayo.json')
    nombre = ensayo['nombre']
    P, run = ev.perfil(ensayo), prueba / 'run/s'
    del_dataset = nombre not in NO_APLICA
    if del_dataset:
        P['api'] = P['api'] + cc.CURVAS
    clima, ref = cc.clima_de(ev.UMBRALES, ensayo), referencia(ensayo.get('clima', 'SGP'))
    base = ev.medir(prueba, P, validacion=Path(validacion))
    fallos = dict(base['fallos'])
    controles = {c: base['controles'][c] for c in HEREDADOS}

    def intentar(name, fn):
        try:
            return fn()
        except Exception as exc:
            fallos[name] = f'{type(exc).__name__}: {exc}'
            return None

    reg = intentar('registro', lambda: ev.obj(run / 'records.json'))
    contrato, repetidos = intentar('repeticion', lambda: repetir(reg, ensayo)) or (None, None)
    comprobaciones = dict(
        ensayo=lambda: need(ensayo == pa.ensayo_de(ev.obj(pa.PLAN), nombre), 'ensayo distinto del que manda el plan'),
        clima=lambda: tr.comprobar_clima(run, clima),
        tamanos=lambda: comparar_tamanos(tamanos(run), tamanos(ref)),
        prefijo=lambda: prefijo(reg), causalidad=lambda: causalidad(reg, contrato),
        intervenciones=lambda: intervenciones(reg), consigna_limitada=lambda: consigna_limitada(reg, repetidos),
        cierres=lambda: cierres(reg, contrato, repetidos), curvas=lambda: curvas(reg))
    no_aplica = NO_APLICA.get(nombre, {})
    controles.update({c: intentar(c, comprobaciones[c]) is True for c in PROPIOS if c not in no_aplica})
    sim = intentar('simhvac', lambda: simhvac(run, P, ev.obj(prueba / 'plant.epJSON')))
    nuevos = intentar('avisos', lambda: avisos_nuevos(run, P, ref))
    horas = sim and base.get('pasos') and intentar(
        'tabla', lambda: tabla(prueba, P, reg, contrato, repetidos, sim, base['pasos']['energia']))
    H = 24 * ensayo['dias']
    if sim:
        marcadas = afectadas(sim['horas'], H)
        sim.update(afectadas=marcadas, porcentaje=100 * len(marcadas) / H,
                   respuestas_afectadas=sum(h > politicas.PREFIJO_H for h in marcadas))
    return dict(episodio=nombre, clima=ensayo.get('clima', 'SGP'), dia_inicial=ensayo['dia_inicial'], dias=ensayo['dias'],
                huella=intentar('huella', lambda: ev.sha(prueba / 'run/outputs.json')), controles=controles,
                no_aplica=no_aplica, fallos=fallos, simhvac=sim, avisos_nuevos=nuevos, horas=horas or None,
                dominio='subpaso' if del_dataset else 'media del paso', motor_arrancado=base['motor_arrancado'],
                energia_25_fin_J=base.get('pasos') and math.fsum(
                    x for v in base['pasos']['energia'].values() for x in v[politicas.PREFIJO_H * P['T']:]))


def comprobada(fallo):
    """Un control que comparo y no cuadro; lo demas (archivo ausente, ilegible, REVIEW del motor) es falta de evidencia."""
    return fallo.startswith('ValueError: ') and not fallo.startswith('ValueError: REVIEW')


def lectura_de(m):
    """Lo comprobado manda sobre lo dudoso. Protecciones, recuperaciones e infracciones termicas no cuentan aqui."""
    exigidos = [c for c in HEREDADOS + PROPIOS if c not in m['no_aplica']]
    malos = {c: m['fallos'].get(c, 'control ausente o falso') for c in exigidos if m['controles'].get(c) is not True}
    infracciones = {c: f for c, f in malos.items() if comprobada(f)}
    dudas = {c: f for c, f in malos.items() if c not in infracciones}
    for c in ('registro', 'simhvac', 'avisos', 'tabla', 'huella'):
        if c in m['fallos'] and not (c == 'simhvac' and m['simhvac']):     # evaluar_c llama igual a su propio control
            dudas[c] = m['fallos'][c]
    if not m['horas']:
        dudas.setdefault('tabla', 'sin tabla horaria')
    sim = m['simhvac']
    if sim and sim['motivo']:
        dudas['simhvac'] = sim['motivo']
    elif sim and excede(len(sim['afectadas']), 24 * m['dias']):
        dudas['simhvac'] = f"{len(sim['afectadas'])} de {24 * m['dias']} horas: mas del {MAX_SIMHVAC_PCT} %"
    if m['avisos_nuevos']:
        dudas['aviso_nuevo'] = [b['texto'] for b in m['avisos_nuevos']]
    lectura = 'NO_VALIDO' if infracciones else 'SIN_RESOLVER' if dudas else 'VALIDO'
    filas = m['horas'] or []
    return dict(episodio=m['episodio'], lectura=lectura, infracciones=infracciones, dudas=dudas, no_aplica=m['no_aplica'],
                detiene_la_tanda=lectura != 'VALIDO', simhvac=sim,
                horas_por_causa=dict(Counter(c for f in filas for c in f['causas'])),
                horas_por_infraccion_termica=dict(Counter(c for f in filas for c in f['termicas'])),
                torre=dict(Counter(p['dominio'] for f in filas for p in f['torre'])), dominio_de_curvas=m['dominio'],
                energia_25_fin_J=m['energia_25_fin_J'])


def utilizacion(prueba):
    """Tabla de auditoria aparte (6.5): el entrenamiento no la lee y muestras.py no la conoce."""
    ensayo = ev.obj(Path(prueba) / 'ensayo.json')
    u = ev.obj(Path(prueba) / 'earth.json')['u']
    return dict(episodio=ensayo['nombre'], aviso='solo auditoria: prohibida para el controlador y el entrenamiento',
                horas=[dict(hora=h, utilizacion=x) for h, x in enumerate(u, 1)])


def evaluar(prueba, destino):
    """Escribe una sola vez en `destino`: medicion.json, lectura.json, auditoria_utilizacion.json y validacion/."""
    destino = Path(destino)
    destino.mkdir(mode=0o700)
    m = json.loads(json.dumps(medir(prueba, destino / 'validacion')))
    lectura = lectura_de(m)
    for n, x in (('medicion', m), ('lectura', lectura), ('auditoria_utilizacion', utilizacion(prueba))):
        with (destino / f'{n}.json').open('x') as f:
            json.dump(x, f, indent=1)
    return m, lectura


if __name__ == '__main__':
    need(len(sys.argv) == 3, 'uso: evaluar_d.py <directorio del episodio> <destino>')
    print(json.dumps(evaluar(*sys.argv[1:])[1], indent=1))
