"""Muestras de entrenamiento a partir de episodios ya leidos (protocolo v3.1, 6.3 a 6.5). No entrena nada.

Una muestra es (episodio, hora de decision h, hora de respuesta h+1). `entrada` es lo unico que leeria el modelo, y es
la misma funcion que usaria el decisor en operacion. Uso: python3 -I -B muestras.py destino.json medicion.json...
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

CAND = Path(__file__).resolve().parent
sys.path[:0] = [str(CAND)]

import estados as es             # noqa: E402
import plan_acciones as pa       # noqa: E402

VENTANA, PRIMERA = 24, 24       # cierres del historial; primera hora de decision
CPU_DISENO_W = 15000013.354752
NIVELES = (0.40, 0.57)
TOL = (1e-4, 1e-4, 1e-7, 1e-7)
EXTREMO_COND = 300
MIN_HORAS, MIN_DIAS, MIN_CAMBIOS, MIN_EXTREMO = 24, 3, 12, 12
SOPORTE_N, SOPORTE_DIAS = 5, 2
AL_CIERRE = {'proteccion', 'recuperacion', 'intervencion'}      # las demas causas solo se conocen al revisar SQL y ERR


def need(ok, message):
    if not ok:
        raise ValueError(message)


def enmascarado(cierre):
    """Exclusion que se conoce al cerrar la hora, con el propio cierre."""
    return bool(cierre['intervenidos']) or any(s != 'NORMAL' for s in cierre['sup'])


def entrada(cierres, candidata):
    """Lo que lee el modelo al cierre de h: los 24 cierres hasta h y la consigna limitada candidata para h+1.
    Una hora intervenida conserva su posicion, sin valores."""
    need(len(cierres) >= VENTANA, 'historial de menos de 24 cierres')
    return dict(historial=[dict(mascara=True, cierre=None) if enmascarado(c) else dict(mascara=False, cierre=es.vista(c))
                           for c in cierres[-VENTANA:]], candidata=list(candidata))


def nivel(cpu_W):
    x = cpu_W / CPU_DISENO_W
    return sum(x >= corte for corte in NIVELES)


def bandas(consigna):
    return [pa.banda(n, x) for n, x in zip(es.NOMBRES, consigna)]


def cambios(antes, despues):
    """-1, 0 o 1 por canal: solo cuenta lo que pasa de la tolerancia del canal."""
    return [(b - a > t) - (a - b > t) for a, b, t in zip(antes, despues, TOL)]


def construir(episodios, mapa=None):
    """`episodios`: [(medicion, lectura)]. Devuelve dict(muestras, exposiciones): toda decision posible, con su destino."""
    mapa = mapa or pa.mapa()
    nombres = [m['episodio'] for m, _ in episodios]
    need(len(set(nombres)) == len(nombres), 'episodio repetido')
    pa.comprobar_particion(mapa, [(m['dia_inicial'], m['dias']) for m, _ in episodios])
    muestras, exposiciones = [], []
    for m, l in episodios:
        need(l['lectura'] == 'VALIDO' and l['episodio'] == m['episodio'], f"{m['episodio']}: no es VALIDO")
        filas = m['horas']
        need([f['hora'] for f in filas] == list(range(1, 24 * m['dias'] + 1)), f"{m['episodio']}: horas desordenadas")
        for h in range(PRIMERA, len(filas)):
            ahora, despues, ventana = filas[h - 1], filas[h], filas[h - VENTANA:h]
            candidata = despues['cierre']['limitada']
            tardias = {c for f in ventana for c in f['causas']} - AL_CIERRE
            destino = 'respuesta_excluida' if despues['causas'] else 'ventana_perdida' if tardias else 'muestra'
            origen = mapa[(m['dia_inicial'] - 1) * 24 + h][0]        # la hora h+1, desde 0
            x = dict(episodio=m['episodio'], huella=m['huella'], hora_decision=h, hora_respuesta=h + 1, destino=destino,
                     politica=despues['politica'], causas=despues['causas'], termicas=despues['termicas'],
                     motivos_de_la_ventana=sorted(tardias) if destino == 'ventana_perdida' else [],
                     horas_enmascaradas=sum(enmascarado(f['cierre']) for f in ventana),
                     auditoria=dict(clima=m['clima'], dia_de_origen=origen // 24), nivel=nivel(ahora['cierre']['cpu_W']),
                     bandas=bandas(candidata), extremo_300=abs(candidata[es.COND] - EXTREMO_COND) <= TOL[es.COND],
                     cambios=None if ahora['causas'] else cambios(ahora['cierre']['limitada'], candidata))
            exposiciones.append(x)
            if destino == 'muestra':
                need(None not in x['bandas'], f"{m['episodio']} hora {h + 1}: consigna fuera de la envolvente")
                muestras.append(dict(x, candidata=candidata, respuesta=despues['respuesta'], torre=despues['torre']))
    return dict(muestras=muestras, exposiciones=exposiciones)


def entrada_de(medicion, muestra):
    """La entrada de una muestra, desde la tabla horaria de su propio episodio."""
    need(medicion['episodio'] == muestra['episodio'] and medicion['huella'] == muestra['huella'], 'muestra de otro episodio')
    h = muestra['hora_decision']
    return entrada([f['cierre'] for f in medicion['horas'][:h]], muestra['candidata'])


def cobertura(muestras, climas=pa.CLIMAS):
    """Cuotas por clima, soporte comun y mascaras comunes a los dos climas (6.4). Solo muestras utilizables."""
    horas, dias, signos, extremo = Counter(), defaultdict(set), Counter(), Counter()
    combinacion, sus_dias = Counter(), defaultdict(set)
    for x in muestras:
        need(x['destino'] == 'muestra', 'solo cuentan las muestras utilizables')
        c, n, dia = x['auditoria']['clima'], x['nivel'], x['auditoria']['dia_de_origen']
        need(c in climas, f'clima desconocido {c}')
        for canal, b in zip(es.NOMBRES, x['bandas']):
            horas[c, canal, b, n] += 1
            dias[c, canal, b, n].add(dia)
        for canal, s in zip(es.NOMBRES, x['cambios'] or ()):
            signos[c, canal, s, n] += 1
        extremo[c, n] += x['extremo_300']
        combinacion[(*x['bandas'], n)] += 1
        sus_dias[(*x['bandas'], n)].add(dia)
    celdas = [dict(clima=c, canal=k, banda=b, nivel=n, horas=horas[c, k, b, n], dias=len(dias[c, k, b, n]),
                   cumple=horas[c, k, b, n] >= MIN_HORAS and len(dias[c, k, b, n]) >= MIN_DIAS)
              for c in climas for k in es.NOMBRES for b in range(3) for n in range(3)]
    sentidos = [dict(clima=c, canal=k, signo=s, nivel=n, cambios=signos[c, k, s, n],
                     cumple=signos[c, k, s, n] >= MIN_CAMBIOS)
                for c in climas for k in es.NOMBRES for s in (1, -1) for n in range(3)]
    a_300 = [dict(clima=c, nivel=n, horas=extremo[c, n], cumple=extremo[c, n] >= MIN_EXTREMO)
             for c in climas for n in range(3)]
    faltan = lambda filas, *k: sorted({tuple(f[x] for x in k) for f in filas if not f['cumple']})
    return dict(celdas=celdas, sentidos=sentidos, extremo_300=a_300,
                soporte=sorted(k for k, v in combinacion.items() if v >= SOPORTE_N and len(sus_dias[k]) >= SOPORTE_DIAS),
                combinaciones_vistas=len(combinacion),
                mascaras=dict(celdas=faltan(celdas, 'canal', 'banda', 'nivel'),
                              sentidos=faltan(sentidos, 'canal', 'signo', 'nivel'), extremo_300=faltan(a_300, 'nivel')))


def elegible(cob, limitada, previa, nivel_cpu):
    """Si el selector predictivo podria usar esta candidata: soporte conjunto y ninguna mascara comun."""
    b, m = bandas(limitada), cob['mascaras']
    if (*b, nivel_cpu) not in {tuple(x) for x in cob['soporte']}:
        return False
    celdas, sentidos = ({tuple(x) for x in m[k]} for k in ('celdas', 'sentidos'))
    if any((k, x, nivel_cpu) in celdas for k, x in zip(es.NOMBRES, b)):
        return False
    if any(s and (k, s, nivel_cpu) in sentidos for k, s in zip(es.NOMBRES, cambios(previa, limitada))):
        return False
    al_extremo = abs(limitada[es.COND] - EXTREMO_COND) <= TOL[es.COND]
    return not (al_extremo and (nivel_cpu,) in {tuple(x) for x in m['extremo_300']})


def publicacion(exposiciones):
    """Por clima, nivel, canal, banda y politica: exposiciones, exclusiones por motivo, intervenciones e infracciones."""
    out = defaultdict(Counter)
    for x in exposiciones:
        for canal, b in zip(es.NOMBRES, x['bandas']):
            fila = out[x['auditoria']['clima'], x['nivel'], canal, b, x['politica']]
            fila['exposiciones'] += 1
            fila[x['destino']] += 1
            fila['intervenciones'] += 'intervencion' in x['causas']
            fila['infracciones_termicas'] += bool(x['termicas'])
            fila.update('motivo:' + c for c in x['causas'])
            fila.update('ventana:' + c for c in x['motivos_de_la_ventana'])
    return [dict(clima=c, nivel=n, canal=k, banda=b, politica=p, **v)
            for (c, n, k, b, p), v in sorted(out.items(), key=lambda kv: tuple(map(str, kv[0])))]


def main(destino, *mediciones):
    """Cada medicion.json junto a su lectura.json. La tabla de utilizacion no se abre."""
    episodios = [(json.loads(Path(p).read_bytes()), json.loads(Path(p).with_name('lectura.json').read_bytes()))
                 for p in mediciones]
    r = construir(episodios)
    with open(destino, 'x') as f:
        json.dump(dict(r, cobertura=cobertura(r['muestras']), publicacion=publicacion(r['exposiciones'])), f)
    print(dict(Counter(x['destino'] for x in r['exposiciones'])))


if __name__ == '__main__':
    need(len(sys.argv) >= 3, 'uso: muestras.py destino.json medicion.json...')
    main(*sys.argv[1:])
