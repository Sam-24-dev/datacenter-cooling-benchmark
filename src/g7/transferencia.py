"""Transferencia a Guayaquil (T1-T3) sobre el evaluador de C, mas lo propio de la campana. Biblioteca."""
import datetime
import json
import math
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

CAND = Path(__file__).resolve().parent
sys.path[:0] = [str(CAND)]

import control_c as cc       # noqa: E402
import evaluar_c as ev       # noqa: E402
import evaluate_r1           # noqa: E402
from evaluate_reference import warnings   # noqa: E402
from rutas import C1, PREVIA              # noqa: E402  400 de Singapur y campana con T1 y T2 ya leidos

ENSAYOS = ('T1', 'T2', 'T3')
HEREDADOS, LANZABLES = ('T1', 'T2'), ('T3',)
CONTROL_DE = {'T2': 'C1', 'T3': 'T1'}     # el 400 del mismo clima: referencia de prefijo y de extrapolaciones
PROPIOS = ('clima', 'tamanos_valores', 'etapas', 'prefijo')
OBLIGATORIOS = {n: tuple(c for c in ev.CONTROLES + PROPIOS if c != 'prefijo' or n in CONTROL_DE) for n in ENSAYOS}
PREFIJO = 96
PERIODOS = {'1-24': (0, 96), '25-72': (96, 288)}
TRAMOS = {'25-72': (96, 288), '25-32': (96, 128), '33-72': (128, 288), '1-72': (0, 288)}
# Rangos validos que imprime el motor en sus avisos de la torre
DOMINIO = {'wb': (-34.40, 29.44), 'approach': (1.11, 40.00), 'rango': (1.11, 22.22)}
# Los avisos conocidos de esos tres rangos, enteros y con los textos literales de EnergyPlus 23.1.0-87ed9199d4. Todos llegan
# sin sus ultimas lineas o con ellas, en este orden; cualquier otra linea hace que el bloque sea un aviso nuevo.
AVISO_TORRE = {'wb': ('Inlet air wet-bulb temperature', 'Wet-bulb', ''),
               'approach': ('Tower approach temperature', 'Approach', 'esperable'),
               'rango': ('Tower range temperature', 'Range', 'esperable')}


def _aviso_torre(k):
    """(aviso fechado, resumen de recurrencias) de una categoria; las lineas del bloque van unidas con saltos."""
    dato, plural, esperable = AVISO_TORRE[k]
    n, sigue = r'[-+]?\d+(?:\.\d+)?(?:E[-+]?\d+)?', r'\*\*\s+~~~\s+\*\*\s*'
    hora = r'\d\d:[ \d]?\d'
    cabeza = rf'\*\* Warning \*\* CoolingTower:VariableSpeed "[^"]*" - {dato} is '
    limites = r' to '.join(re.escape(f'{x:.2f}') for x in DOMINIO[k])
    fecha = rf'Occurrence info = RUN PERIOD 1, \d\d/\d\d {hora} - {hora}'
    lineas = [rf'\.\.\.(?:Valid range = {limites}\.(?: {fecha})?|{fecha})',
              rf'\.\.\.{dato} passed to the model = {n}',
              rf'\.\.\.{plural} temperatures outside model boundaries may not adversely affect tower performance\.']
    if esperable:
        lineas.append(r'\.\.\.This is not an unexpected occurrence when simulating actual conditions\.')
    resumen = rf'\n\*+\s+{sigue}'
    return (re.compile(rf'{cabeza}outside model boundaries at {n}\.' + ''.join(rf'(?:\n{sigue}{x})?' for x in lineas)),
            re.compile(rf'\*+\s+{cabeza}out of range error continues\.\.\.{resumen}This error occurred \d+ total times;'
                       rf'{resumen}during Warmup \d+ times;{resumen}during Sizing \d+ times\.(?:{resumen}Max={n}\s+Min={n})?'))


FORMAS_TORRE = {k: _aviso_torre(k) for k in AVISO_TORRE}
FECHA = re.compile(r'Occurrence info = RUN PERIOD 1, (\d\d/\d\d) ', re.I)
NUMERO = re.compile(r'(?<!\w)[-+](?=\d)|\d+(?:[.,:/]\d+)*(?:E[-+]?\d+)?', re.I)
MARCA = 'Beginning Simulation'
# El texto con que el motor avisa del caudal de agua de la torre: con fecha de las horas 25-72, descarta los 300
AVISO_CAUDAL = re.compile(r'\*\* Warning \*\* CoolingTower:VariableSpeed "[^"]*" - Water flow rate ratio is outside '
                          r'model boundaries at [-+]?\d+(?:\.\d+)?(?:E[-+]?\d+)?\.')
# Encabezados del resumen: aparecen con la primera recurrencia, no son avisos
ENCABEZADOS = ('', '===== Recurring Error Summary =====', 'The following recurring error messages occurred.')


def lugar(base, nombre):
    """Expediente donde esta un ensayo: los heredados, en el de la campana anterior."""
    return PREVIA if nombre in HEREDADOS else base


def comparar_tamanos(run, referencia, tol):
    """Todos los ComponentSizes contra C1, campo a campo: (tabla, filas fuera). Un cero exige cero.
    Fila: tipo, nombre, campo, unidad, ocurrencia, C1, ensayo, diferencia relativa."""
    x, y = evaluate_r1.tamanos(run), evaluate_r1.tamanos(referencia)
    ev.need(set(x) == set(y), 'tamanos: campos distintos de los de C1')
    tabla = []
    for k in sorted(y):
        v, r = x[k], y[k]
        rel = abs(v - r) / abs(r) if r else (0.0 if v == r else math.inf)
        tabla.append([*k, r, v, rel])
    return tabla, [f for f in tabla if not f[-1] <= tol]


def prefijo(reg, ref):
    """Las 96 primeras filas: indices, estados y acciones iguales; medidas dentro de las tolerancias vigentes."""
    tol, ems = (ev.obj(CAND / 'tolerancias.json')[k] for k in ('lecturas', 'ems'))
    a, b = reg['pasos'], ref['pasos']
    ev.need(len(a) >= PREFIJO and len(b) >= PREFIJO, 'prefijo incompleto')
    difs = []
    for i, (x, y) in enumerate(zip(a[:PREFIJO], b[:PREFIJO]), 1):
        difs += [(i, k, x[k], y[k]) for k in ('dia', 'h', 'k', 'estado', 'accion', 'aplicadas', 'sup', 'tomados')
                 if x[k] != y[k]]
        medidas = [(c, x['api'][c], v, ev.NUEVAS_TOL[c] if c in ev.NUEVAS_TOL else tol['atol'][c] + tol['rtol'] * abs(v))
                   for c, v in y['api'].items()]
        medidas += [(c, x['readbacks'][c], v, ems['post_ems_abs' if c in cc.FLUJOS else 'schedule_abs'])
                    for c, v in y['readbacks'].items()]
        medidas.append(('zona_max', x['zona_max'], y['zona_max'], tol['atol']['zone']))
        difs += [(i, c, v, r) for c, v, r, limite in medidas if not abs(v - r) <= limite]
    return difs


def etapas(pasos, nombre):
    """El protocolo, escrito aparte de umbrales.json: 400 en las horas 1-24; desde la 25, 900/cond/15,5/8.
    Devuelve (pasos que incumplen, informe). Tras una intervencion el desvio solo se informa, salvo en el paso 97."""
    ev.need(len(pasos) == TRAMOS['1-72'][1], f'etapas: {len(pasos)} pasos')
    final = [900, 400 if nombre == 'T1' else 300, 15.5, 8.0]
    rec = ev.UMBRALES['recuperacion']
    fallos, tras, previa, evaluable = [], [], None, None
    for i, p in enumerate(pasos, 1):
        if p['sup'] != 'NORMAL':
            if i <= PREFIJO:
                previa = previa or i
            else:
                evaluable = evaluable or i
        real, pedido = ([p['aplicadas'][1]], [400]) if i <= PREFIJO else (p['aplicadas'], final)
        # tras una proteccion previa el caudal vuelve con error de float32: tolerancias con que el supervisor recupera
        flujo, temp = rec['tol_flujo'], rec['tol_temp']      # y tambien sin ella: la accion siempre es binary32
        cumple = all(abs(a - b) <= tol for a, b, tol in zip(real, pedido, (flujo,) if i <= PREFIJO
                                                            else (flujo, flujo, temp, temp)))
        if i == PREFIJO + 1:
            if not cumple or evaluable:
                fallos.append((i, p['sup'], p['aplicadas']))
        elif not cumple:
            (tras if (previa if i <= PREFIJO else evaluable) else fallos).append((i, p['sup'], p['aplicadas']))
    return fallos, dict(protocolo=final, paso_97=dict(sup=pasos[PREFIJO]['sup'], aplicadas=pasos[PREFIJO]['aplicadas']),
                        intervencion_previa=previa, intervencion_evaluable=evaluable,
                        desvios_tras_intervencion=[f[0] for f in tras])


def comprobar_clima(run, clima):
    """El motor uso el EPW y el STAT de la tabla (y ningun otro) y declara su ubicacion."""
    nombres = sorted(p.name for p in run.iterdir() if p.suffix in ('.epw', '.stat'))
    ev.need(nombres == [clima['archivo'] + '.epw', clima['archivo'] + '.stat'], f'clima: archivos {nombres}')
    for ext in ('epw', 'stat'):
        ev.need(ev.sha(run / f"{clima['archivo']}.{ext}") == clima[ext], f'clima: huella del {ext}')
    texto = (ev.salida(run) / 'eplusout.eio').read_text(encoding='utf-8', errors='replace')
    sitios = [[c.strip() for c in x.split(',')] for x in texto.splitlines() if x.startswith('Site:Location,')]
    ev.need(len(sitios) == 1 and sitios[0][1].endswith(f"WMO#={clima['wmo']}")
            and [float(v) for v in sitios[0][2:6]] == [clima[k] for k in ('lat', 'lon', 'tz', 'elev')],
            f'clima: el eio declara {sitios}')
    return True


def bloques(run):
    """El .err en bloques: cada linea con sus continuaciones '~~~'."""
    out = []
    for linea in (ev.salida(run) / 'eplusout.err').read_text(encoding='utf-8', errors='replace').splitlines():
        if '~~~' in linea and out:
            out[-1].append(linea.strip())
        else:
            out.append([linea.strip()])
    return [b for b in out if len(b) > 1 or b[0].strip('* ') not in ENCABEZADOS]


def normal(bloque):
    """El bloque sin numeros ni fechas, para compararlo con los de otra corrida."""
    return ' | '.join(' '.join(NUMERO.sub(lambda x: '' if x[0] in '+-' else '#', linea).split()) for linea in bloque)


def habla_de_caudal(bloque):
    return any('flow' in linea.lower() for linea in bloque)


def categoria(bloque):
    """Categoria de torre (B3) si el bloque entero es uno de sus avisos conocidos, o None. Si habla de caudal, tampoco lo es."""
    if not habla_de_caudal(bloque):
        return next((k for k, formas in FORMAS_TORRE.items() if any(f.fullmatch('\n'.join(bloque)) for f in formas)), None)


def periodo(bloque, P):
    """Periodo del episodio en que el motor fecho el bloque; None sin fecha o con una ajena al episodio."""
    primer = datetime.date(2025, 1, 1) + datetime.timedelta(P['dia_inicial'] - 1)
    dias = {f'{primer + datetime.timedelta(d):%m/%d}': '25-72' if d else '1-24' for d in range(P['dias'])}
    donde = {dias.get(f) for f in FECHA.findall(' '.join(bloque))}
    return donde.pop() if len(donde) == 1 else None


def avisos(run):
    """Bloques originales del motor sobre torre, caudal y SimHVAC, y las categorias de torre que aparecen."""
    todos = bloques(run)
    return dict(torre=sorted({categoria(b) for b in todos} - {None}),
                caudal=[b for b in todos if AVISO_CAUDAL.fullmatch(b[0])],
                originales=[b for b in todos if habla_de_caudal(b) or re.search('CoolingTower|SimHVAC', b[0])])


def por_fase(run):
    """[(simulando, bloque normalizado, bloque original)] sin las categorias de la torre, que van por periodo.
    `simulando`: el bloque sale despues de MARCA; sin ella, todos."""
    todos = [b for b in bloques(run) if not categoria(b)]
    marca = next((i for i, b in enumerate(todos) if b[0].strip('* ') == MARCA), -1)
    return [(i > marca, normal(b), b) for i, b in enumerate(todos)]


def novedades(run, P, c1, control):
    """Bloques de mas en su fase, con su texto y sus veces: los relevantes frente a C1; los demas, frente al control.
    Relevante: habla de caudal, lleva fecha o recurrencia, o sale simulando. Con fecha o recurrencia siempre esta de
    mas."""
    veces, en_c1, en_control = (Counter((s, n) for s, n, _ in por_fase(r)) for r in (run, c1, control))
    out = dict(caudal={}, relevantes={}, otros={})
    for simulando, n, b in por_fase(run):
        k, texto = (simulando, n), ' '.join(b).lower()
        fechado = 'occurrence info' in texto or 'total times' in texto
        relevante = fechado or simulando or habla_de_caudal(b)
        ya = (en_c1 if relevante else en_control)[k]
        if fechado or veces[k] > ya:
            descarta = AVISO_CAUDAL.fullmatch(b[0]) and periodo(b, P) == '25-72'
            clase = 'otros' if not relevante else 'caudal' if descarta else 'relevantes'
            out[clase].setdefault(k, dict(texto=b, simulando=simulando, veces=veces[k], en_la_referencia=ya))
    return {c: list(v.values()) for c, v in out.items()}


def dominio(serie):
    """Pasos fuera del dominio de la torre, por periodo y categoria, con las medias de cada paso."""
    torre, wb = serie('condenser'), serie('wetbulb')
    valores = dict(wb=wb, approach=[o - w for o, w in zip(torre, wb)],
                   rango=[c - o for c, o in zip(serie('cond_out'), torre)])
    return {t: {k: [i + 1 for i in range(*r) if not lo <= valores[k][i] <= hi] for k, (lo, hi) in DOMINIO.items()}
            for t, r in PERIODOS.items()}


def torre_por_periodo(run, P, fuera):
    """En que periodo aparece cada categoria, por el calculo o por los avisos fechados del motor."""
    donde = {t: {k for k, v in fuera[t].items() if v} for t in PERIODOS}
    recuento = {k: dict(fechados=0, recurrentes=0, calculados=sum(len(fuera[t][k]) for t in PERIODOS)) for k in DOMINIO}
    informadas, ajenas = set(), set()
    for b in bloques(run):
        k = categoria(b)
        if not k:
            continue
        informadas.add(k)
        texto, cuando = ' '.join(b), periodo(b, P)
        total = re.search(r'This error occurred\s+(\d+)\s+total times', texto)
        if cuando:
            recuento[k]['fechados'] += 1
            donde[cuando].add(k)
        elif FECHA.search(texto) or not total:       # fuera del episodio, o sin nada que lo situe
            ajenas.add(k)
        else:
            fuera_de_corrida = re.findall(r'during (?:Warmup|Sizing)\s+(\d+)\s+times', texto)
            recuento[k]['recurrentes'] += int(total[1]) - sum(map(int, fuera_de_corrida))
    sin_situar = {}
    for k in sorted(informadas - donde['25-72'] | ajenas):
        n = recuento[k]
        # las recurrencias que el calculo no explica podrian ser de las horas 25-72
        if k in ajenas or k not in donde['1-24'] or n['recurrentes'] > max(0, n['calculados'] - n['fechados']):
            sin_situar[k] = n
    return dict({t: sorted(v) for t, v in donde.items()}, sin_situar=sin_situar, recuento=recuento)


def comparar_caudal(pedido, bomba, enfriadora, periodo):
    """Bomba y enfriadora contra la consigna aplicada, paso a paso y en los dos sentidos."""
    tol, pasos = ev.UMBRALES['recuperacion']['tol_flujo'], range(*periodo)
    igual = lambda a, b: abs(a - b) <= tol
    return dict(
        falta=[i + 1 for i in pasos if bomba[i] < pedido[i] - tol],
        exceso=[i + 1 for i in pasos if not (igual(bomba[i], pedido[i]) or bomba[i] < pedido[i])],
        enfriadora_distinta=[i + 1 for i in pasos if not igual(enfriadora[i], bomba[i])
                             or igual(bomba[i], pedido[i]) and not igual(enfriadora[i], pedido[i])],
        desvio_max=max(max(abs(bomba[i] - pedido[i]), abs(enfriadora[i] - pedido[i])) for i in pasos))


def medidas(m, run, P):
    """Lo que la seccion 11 manda medir."""
    filas = ev.obj(run / 'records.json')['pasos']
    todas = ev.series(run)
    serie = lambda code: [v for _, v in ev.puntos(todas, P['senales'], code)]
    U, a = ev.UMBRALES, ev.UMBRALES['admisibilidad']
    T, lo, hi = P['T'], *a['it']
    horas = range(U['episodios']['horas_previas'], len(m['horas']['it']))
    pasos = range(*TRAMOS['25-72'])
    h, p = m['horas'], m['pasos']

    pedido = [x['aplicadas'][1] for x in filas]
    real = [x['readbacks']['pump_flow'] for x in filas]
    enfriadora = serie('cond_flow')
    por_periodo = {t: comparar_caudal(pedido, real, enfriadora, r) for t, r in PERIODOS.items()}
    falta = por_periodo['25-72']['falta']
    caudal = dict(pedido_min=min(pedido[i] for i in pasos), pedido_max=max(pedido[i] for i in pasos),
                  real_min=min(real[i] for i in pasos), real_max=max(real[i] for i in pasos),
                  enfriadora_min=min(enfriadora[i] for i in pasos), enfriadora_max=max(enfriadora[i] for i in pasos),
                  pasos_con_falta=len(falta), primeros_pasos_con_falta=falta[:20], **por_periodo)
    fuera = dominio(serie)

    falsa = serie('false_load')
    suma = lambda v, r: math.fsum(v[slice(*r)])
    exceso = [h['supply'][i] - h['set_air'][i] for i in horas]
    return dict(
        caudal=caudal,
        condensador_C={k: dict(min=min(v), media=math.fsum(v) / len(v), max=max(v)) for k, v in
                       ((k, serie(k)[96:]) for k in ('cond_in', 'cond_out', 'condenser'))},
        energia_J={t: {c: suma(p['energia'][c], r) for c in ev.COMPONENTES} for t, r in TRAMOS.items()},
        carga_falsa_J={t: suma(falsa, r) for t, r in TRAMOS.items()},
        exposicion_it=dict(
            horas_it_fuera=sum(not lo <= h['it'][i] <= hi for i in horas),
            Kh_it_fuera=math.fsum(max(0, lo - h['it'][i]) + max(0, h['it'][i] - hi) for i in horas),
            horas_hr_sobre_50=sum(h['rh_inlet'][i] > a['hr_max'] for i in horas),
            horas_rocio_fuera=sum(not a['rocio'][0] <= h['dew'][i] <= a['rocio'][1] for i in horas)),
        margen=dict(
            pasos_zona_29=sum(p['zona_max'][s] >= a['zona_max'] for s in pasos),
            Kh_zona_sobre_29=math.fsum(max(0, p['zona'][s] - a['zona_max']) for s in pasos) / T,
            Kh_zona_max_sobre_29=math.fsum(max(0, p['zona_max'][s] - a['zona_max']) for s in pasos) / T,
            entradas_en_proteccion=sum(p['sup'][s] == 'PROTECCION' and p['sup'][s - 1] != 'PROTECCION' for s in pasos),
            pasos_protegidos=sum(p['sup'][s] == 'PROTECCION' for s in pasos),
            pasos_en_recuperacion=sum(p['sup'][s] == 'RECUPERACION' for s in pasos)),
        seguimiento=dict(horas_suministro_sobre_0_3=sum(x > a['suministro_exceso'] + 1e-9 for x in exceso),
                         suma_de_esos_excesos_C=math.fsum(x for x in exceso if x > a['suministro_exceso'] + 1e-9),
                         exceso_max_C=max(exceso)),
        simhvac=dict(incidencias=warnings(ev.salida(run))['counted_incidents']),
        avisos=avisos(run),
        torre=torre_por_periodo(run, P, fuera),
        dominio_torre=dict(rangos=DOMINIO, fuera_1_24=fuera['1-24'], fuera_25_72=fuera['25-72']))


def torre_de(prueba):
    """torre_por_periodo de un ensayo ya acreditado (el control)."""
    run, P = prueba / 'run/s', ev.perfil(ev.obj(prueba / 'ensayo.json'))
    todas = ev.series(run)
    return torre_por_periodo(run, P, dominio(lambda code: [v for _, v in ev.puntos(todas, P['senales'], code)]))


def medir(base, nombre, validacion=None):
    """La medicion de C (controles sin relajar) mas clima, tamanos, etapas, prefijo y las medidas de transferencia."""
    prueba, ensayo = base / nombre, ev.ensayo_de(nombre)
    P = ev.perfil(ensayo)
    m = ev.medir(prueba, P, validacion=validacion)
    run = prueba / 'run/s'
    clima = cc.clima_de(ev.UMBRALES, ensayo)
    tamanos, informe_etapas = {}, {}
    ref = C1 if CONTROL_DE.get(nombre, 'C1') == 'C1' else lugar(base, CONTROL_DE[nombre]) / CONTROL_DE[nombre]      # T1 solo informa

    def intentar(name, fn):
        try:
            return fn()
        except Exception as exc:
            m['fallos'][name] = f'{type(exc).__name__}: {exc}'
            return False

    def tamanos_valores():
        tabla, fuera = comparar_tamanos(run, C1 / 'run/s', clima['tamanos_rel'])
        tamanos.update(tolerancia=clima['tamanos_rel'], fuera=len(fuera), tabla=tabla)
        return ev.need(not fuera, f'{len(fuera)} campos a mas de {clima["tamanos_rel"]} de C1, p. ej. {fuera[:2]}')

    def iguales():
        difs = prefijo(ev.obj(run / 'records.json'), ev.obj(ref / 'run/s/records.json'))
        return ev.need(not difs, f'{len(difs)} diferencias con {CONTROL_DE[nombre]}, p. ej. {difs[:3]}')

    def por_etapas():
        fallos, informe = etapas(ev.obj(run / 'records.json')['pasos'], nombre)
        informe_etapas.update(informe)
        return ev.need(not fallos, f'{len(fallos)} pasos fuera de {informe["protocolo"]}, p. ej. {fallos[:2]}')

    checks = dict(clima=lambda: comprobar_clima(run, clima), tamanos_valores=tamanos_valores,
                  etapas=por_etapas)
    if nombre in CONTROL_DE:
        checks['prefijo'] = iguales
    for k, fn in checks.items():
        m['controles'][k] = intentar(k, fn) is True
    t = intentar('medidas', lambda: dict(medidas(m, run, P), novedades=novedades(run, P, C1 / 'run/s', ref / 'run/s'),
                                         torre_control=torre_de(ref) if nombre in CONTROL_DE else None))
    if t:
        m['transferencia'] = dict(t, tamanos=tamanos, etapas=informe_etapas)
    return m


def lectura_de(nombre, m, control):
    """`control`: None en T1; si no, la lectura del 400 del mismo clima.
    Precedencia: 1) sin_resolver (validez, controles, caudal incoherente); 2) condiciones; 3) dudas (torre, avisos)."""
    sin_resolver = {c: m['fallos'].get(c, 'falso' if c in m['controles'] else 'control ausente')
                    for c in OBLIGATORIOS[nombre]
                    if c not in m['controles'] or c in ev.VALIDEZ + PROPIOS and m['controles'][c] is not True}
    if control not in (None, 'CONTROL_OK', 'ENVOLVENTE_ADMISIBLE'):
        sin_resolver['control_400'] = control
    condiciones, dudas, recuento = {}, {}, None
    if 'horas' not in m or 'transferencia' not in m:
        sin_resolver['medidas'] = m['fallos'].get('medidas', 'sin medidas')
    elif 'simhvac' in m['controles']:        # sin el, admisibilidad no se puede calcular y ya es SIN_RESOLVER
        condiciones = ev.admisibilidad(m, ev.UMBRALES)[1]
        t = m['transferencia']
        caudal, nuevos, torre = t['caudal']['25-72'], t['novedades'], t['torre']
        for k in ('exceso', 'enfriadora_distinta'):
            if caudal[k]:
                sin_resolver[f'caudal_{k}'] = caudal[k][:20]
        if caudal['falta']:
            condiciones['falta_caudal'] = caudal['falta'][:20]
        if nuevos['caudal']:
            condiciones['aviso_caudal'] = nuevos['caudal']
        if nuevos['relevantes']:
            dudas['aviso_relevante'] = nuevos['relevantes']
        if t['etapas'].get('intervencion_evaluable'):
            condiciones['intervencion'] = t['etapas']['intervencion_evaluable']
        if torre['sin_situar']:
            dudas['torre_sin_situar'] = torre['sin_situar']
        if control:        # T1 no tiene 400 de su clima: lo no relevante solo se informa
            del_control = t['torre_control']
            recuento = {k: dict(ensayo=v, control=del_control['recuento'][k]) for k, v in torre['recuento'].items()}
            nueva = sorted(set(torre['25-72']) - set(del_control['25-72']))
            if nueva:
                dudas['torre_nueva'] = nueva
            if nuevos['otros']:
                dudas['aviso_nuevo'] = nuevos['otros']
    if sin_resolver:
        lectura, motivos = 'SIN_RESOLVER', sin_resolver
    elif condiciones:        # en el 400 es "falla el control a 400"; a 300, descarte
        lectura, motivos = ('DESCARTADO' if control else 'SIN_RESOLVER'), condiciones
    elif dudas:
        lectura, motivos = 'SIN_RESOLVER', dudas
    else:
        lectura, motivos = ('ACEPTADO' if control else 'CONTROL_OK'), {}
    return dict(ensayo=nombre, lectura=lectura, motivos=motivos, condiciones=condiciones, dudas=dudas,
                recuento_torre=recuento, motor_arrancado=m.get('motor_arrancado'), calentamiento=m.get('calentamiento'),
                parar=lectura not in ('CONTROL_OK', 'ACEPTADO') or nombre == ENSAYOS[-1])


def final(lecturas):
    """Lectura de la campana; None mientras no haya con que decidir."""
    for v in ('DESCARTADO', 'SIN_RESOLVER'):
        if v in lecturas.values():
            return v
    return 'ACEPTADO' if lecturas == dict(T1='CONTROL_OK', T2='ACEPTADO', T3='ACEPTADO') else None


def c1_acreditado():
    """El 400 de Singapur, recalculado desde su evidencia: (medicion, lectura)."""
    m = ev.acreditar(C1.parent, C1.name, {})
    lectura = ev.lectura_de({'C1': m}, 'C1')['lectura']
    ev.exigir(lectura == 'ENVOLVENTE_ADMISIBLE', f'C1: {lectura}')
    return m, lectura


def acreditar(base, nombre):
    """Unica via para creer un T ya evaluado: recalcularlo y exigir igualdad. (medicion, lectura)."""
    prueba = base / nombre
    medicion, lectura = ev.guardado(base, nombre, 'medicion.json'), ev.guardado(base, nombre, 'lectura.json')
    ev.exigir(ev.guardado(base, nombre, 'ensayo.json') == ev.ensayo_de(nombre),
              f'{nombre}: ensayo.json no es el que corresponde')
    control = control_de(base, nombre)
    with tempfile.TemporaryDirectory(prefix='g7-f8-') as tmp:
        validacion = Path(tmp) / 'validacion'
        nueva = json.loads(json.dumps(medir(base, nombre, validacion)))
        campos = ev.distintos(medicion, nueva)
        ev.exigir(not campos, f'{nombre}: medicion.json no coincide con su evidencia en {campos}')
        a, b = ({f.name: ev.sha(f) for f in d.iterdir()} if d.is_dir() else {}
                for d in (prueba / 'validacion', validacion))
        ev.exigir(a == b, f'{nombre}: validacion/ no coincide con lo recalculado')
    campos = ev.distintos(lectura, json.loads(json.dumps(lectura_de(nombre, nueva, control))))
    ev.exigir(not campos, f'{nombre}: lectura.json no coincide en {campos}')
    ev.guardado(base, nombre, 'freeze.json')
    anclas = ev.anclas(base / nombre)
    anteriores = [C1] + [lugar(base, n) / n for n in ENSAYOS[:ENSAYOS.index(nombre)]]
    for path in (d / rel for d in anteriores for rel in ev.ANCLADOS):
        ev.exigir(path.is_file() and anclas.get(path) == ev.sha(path), f'ancla de {nombre}: {path}')
    return nueva, lectura


def control_de(base, nombre):
    """Acredita C1 (referencia de tamanos para todos) y, para T3, T1. Devuelve la lectura del 400 del mismo clima."""
    lectura = c1_acreditado()[1]
    if nombre == 'T1':
        return None
    return lectura if CONTROL_DE[nombre] == 'C1' else acreditar(lugar(base, CONTROL_DE[nombre]), CONTROL_DE[nombre])[1]['lectura']


def previos(base, nombre):
    """Antes de lanzar <nombre>: C1 y todo lo anterior acreditado, sin parada y sin sobrantes."""
    ev.exigir(nombre in ENSAYOS, f'{nombre}: solo existen {list(ENSAYOS)}')
    i = ENSAYOS.index(nombre)
    for sobrante in ENSAYOS[i + 1:]:
        ev.exigir(not (base / sobrante).exists(), f'{sobrante}: sobrante, fuera de secuencia')
    c1_acreditado()
    for previo in ENSAYOS[:i]:
        ev.exigir(not acreditar(lugar(base, previo), previo)[1]['parar'], f'{previo} paro la campana')


def evaluar(base, nombre):
    """Escribe medicion.json y lectura.json de un ensayo, una sola vez."""
    prueba = base / nombre
    ev.exigir(prueba.is_dir() and not (prueba / 'medicion.json').exists() and not (prueba / 'lectura.json').exists(),
              f'{nombre}: ausente o ya evaluado')
    control = control_de(base, nombre)
    ev.exigir(ev.obj(prueba / 'ensayo.json') == ev.ensayo_de(nombre), f'{nombre}: ensayo.json no es el que corresponde')
    m = medir(base, nombre)
    with (prueba / 'medicion.json').open('x') as f:
        json.dump(m, f)
    lectura = lectura_de(nombre, json.loads(json.dumps(m)), control)
    with (prueba / 'lectura.json').open('x') as f:
        json.dump(lectura, f, indent=2)
    return lectura
