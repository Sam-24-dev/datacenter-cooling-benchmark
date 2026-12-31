"""Plan de acciones del dataset (protocolo v3.1, 6.1). Se genera una sola vez y se congela; aqui tambien se comprueba.

Uso (solo generar necesita NumPy): python3 -I -B plan_acciones.py --generar destino.json
"""
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

CAND = Path(__file__).resolve().parent
PLAN = CAND.parent / 'plan/plan_acciones.json'
MAPA = CAND.parent / 'mapa_particion.csv'
SEMILLA = 72026
CLIMAS = ('SGP', 'GYE')
TRAMOS = ((1, 4), (17, 4), (29, 8), (41, 4), (49, 4), (57, 16), (77, 16), (97, 8), (125, 8), (137, 4), (145, 4), (157, 16),
          (177, 5), (195, 3), (207, 7), (219, 3), (227, 3), (235, 15), (255, 12), (267, 13), (285, 7), (313, 7), (325, 3),
          (333, 3), (345, 15))
PRIMEROS = ((1, 4), (57, 16))
CANALES = ('fan', 'cond', 'air', 'water')
BANDAS = {'fan': (900, 1100, 1300, 1500), 'cond': (300, 500, 1200, 2400), 'air': (11, 12.5, 14, 15.5),
          'water': (5.6, 7, 8.5, 10)}
VARIANTES = ('R1', 'R2', 'R3', 'R4', 'R5', 'R6')
DIAS_RBC, DIAS_4H, DIAS_24H, EXTREMOS = 48, 60, 59, 10
ALGORITMO = (
    'Generator(PCG64(semilla)); dias utiles en orden cronologico: del segundo al ultimo de cada tramo',
    'p = permutation(167): p[:48] RBC, p[48:108] objetivos de 4 h, p[108:] objetivo de 24 h',
    'RBC: el i-esimo dia de p usa la variante i // 8 + 1',
    'primero los de 4 h y luego los de 24 h; en cada grupo, canales fan, cond, air, water',
    'por canal: bandas = permutation(arange(n) % 3) y despues u = random(n); objetivo = piso + (techo - piso) * u',
    'n = 6 * 60 (los seis tramos de cada dia de p, seguidos) y n = 59',
    '24 h, cond: los 10 primeros de la banda baja piden exactamente 300 y los 10 primeros de la alta, 2400')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dias_utiles():
    """(dia inicial del tramo, dia del episodio, dia del anio) de los 167, en orden cronologico."""
    return [(d0, k, d0 + k - 1) for d0, n in TRAMOS for k in range(2, n + 1)]


def orden_de_ejecucion():
    tramos = [*PRIMEROS, *(t for t in TRAMOS if t not in PRIMEROS)]
    return [dict(orden=i, nombre=f'D{d0:03d}_{c}', clima=c, dia_inicial=d0, dias=n)
            for i, (d0, n, c) in enumerate(((d0, n, c) for d0, n in tramos for c in CLIMAS), 1)]


def banda(canal, valor):
    """0, 1 o 2; incluye el extremo inferior, y la ultima tambien el superior. None fuera de la envolvente."""
    a, b, c, d = BANDAS[canal]
    return None if not a <= valor <= d else 0 if valor < b else 1 if valor < c else 2


def generar(semilla=SEMILLA):
    import numpy as np
    azar = np.random.Generator(np.random.PCG64(semilla))
    utiles = dias_utiles()
    p = [int(i) for i in azar.permutation(len(utiles))]
    grupos = {'aleatorio_4h': (p[DIAS_RBC:DIAS_RBC + DIAS_4H], 6), 'aleatorio_24h': (p[DIAS_RBC + DIAS_4H:], 1)}
    dias = [None] * len(utiles)
    base = lambda i, orden: dict(dia_inicial=utiles[i][0], dia_del_episodio=utiles[i][1], dia_del_anio=utiles[i][2],
                                 orden_en_el_sorteo=orden)
    for i, j in enumerate(p[:DIAS_RBC]):
        dias[j] = dict(base(j, i + 1), tipo='rbc', variante=VARIANTES[i // (DIAS_RBC // len(VARIANTES))])
    for tipo, (elegidos, tramos) in grupos.items():
        n = len(elegidos) * tramos
        columnas = []
        for canal in CANALES:
            cortes = BANDAS[canal]
            bandas = [int(b) for b in azar.permutation(np.arange(n) % 3)]
            u = [float(x) for x in azar.random(n)]
            valores = [cortes[b] + (cortes[b + 1] - cortes[b]) * x for b, x in zip(bandas, u)]
            if tipo == 'aleatorio_24h' and canal == 'cond':
                for b, extremo in ((0, cortes[0]), (2, cortes[3])):
                    for k in [k for k, x in enumerate(bandas) if x == b][:EXTREMOS]:
                        valores[k] = float(extremo)
            columnas.append(valores)
        filas = [list(f) for f in zip(*columnas)]
        for i, j in enumerate(elegidos):
            orden = p.index(j) + 1
            dias[j] = dict(base(j, orden), tipo=tipo, objetivos=filas[i * tramos:(i + 1) * tramos])
    return dict(protocolo='v3.1 c323dd4024eb2df4b7fce50f5633349528b794f83d48575cd09c85b2f2d91d32, seccion 6.1',
                generador=dict(bit_generator='PCG64', semilla=semilla, numpy=np.__version__,
                               python='.'.join(map(str, sys.version_info[:3])), algoritmo=list(ALGORITMO)),
                canales=list(CANALES), bandas={k: list(v) for k, v in BANDAS.items()}, dias=dias,
                episodios=orden_de_ejecucion())


def texto(plan):
    return (json.dumps(plan, indent=1, sort_keys=True, allow_nan=False) + '\n').encode()


def comprobar(plan):
    """Cuotas, estratos, extremos, calendario y orden de ejecucion del plan realizado, sin NumPy."""
    dias = plan['dias']
    need([(d['dia_inicial'], d['dia_del_episodio'], d['dia_del_anio']) for d in dias] == dias_utiles(),
         'plan: los dias no son los 167 utiles en orden')
    need(sorted(d['orden_en_el_sorteo'] for d in dias) == list(range(1, len(dias) + 1)), 'plan: sorteo con huecos')
    por_sorteo = [d['tipo'] for d in sorted(dias, key=lambda d: d['orden_en_el_sorteo'])]
    need(por_sorteo == ['rbc'] * DIAS_RBC + ['aleatorio_4h'] * DIAS_4H + ['aleatorio_24h'] * DIAS_24H,
         'plan: cuotas de tipo de dia u orden del sorteo')
    need(Counter(d['variante'] for d in dias if d['tipo'] == 'rbc') == dict.fromkeys(VARIANTES, DIAS_RBC // 6),
         'plan: ocho dias por variante')
    for tipo, tramos in (('aleatorio_4h', 6), ('aleatorio_24h', 1)):
        filas = [o for d in dias if d['tipo'] == tipo for o in d['objetivos']]
        need(all(len(d['objetivos']) == tramos for d in dias if d['tipo'] == tipo), f'plan: tramos de {tipo}')
        for j, canal in enumerate(CANALES):
            cuenta = Counter(banda(canal, o[j]) for o in filas)
            need(set(cuenta) == {0, 1, 2} and max(cuenta.values()) - min(cuenta.values()) <= 1,
                 f'plan: {tipo} {canal} sin equilibrar {dict(cuenta)}')
        if tipo == 'aleatorio_24h':
            for extremo in (300, 2400):
                need(sum(o[1] == extremo for o in filas) >= EXTREMOS, f'plan: menos de {EXTREMOS} dias a {extremo}')
    need(plan['episodios'] == orden_de_ejecucion() and plan['generador']['semilla'] == SEMILLA, 'plan: orden o semilla')
    return True


def politica(plan, dia_inicial):
    """Entradas del segundo dia en adelante de un tramo, tal como van en ensayo.json."""
    return [{k: d[k] for k in ('tipo', 'variante', 'objetivos') if k in d} for d in plan['dias']
            if d['dia_inicial'] == dia_inicial]


def ensayo_de(plan, nombre):
    """El ensayo.json de un episodio, derivado solo del plan congelado."""
    e, = [e for e in plan['episodios'] if e['nombre'] == nombre]
    return dict(nombre=nombre, T=4, controlador='plan', dia_inicial=e['dia_inicial'], dias=e['dias'],
                tramo=nombre[:4], clima=e['clima'], politica=politica(plan, e['dia_inicial']))


def mapa(path=MAPA):
    """hora de la traza (0..8759) -> (hora de origen, particion). Solo identificadores."""
    with open(path, newline='') as f:
        filas = list(csv.DictReader(f))
    need([int(x['hora']) for x in filas] == list(range(8760)), 'mapa de particion incompleto')
    return [(int(x['hora_de_origen']), x['particion']) for x in filas]


def horas(dia_inicial, dias):
    return range((dia_inicial - 1) * 24, (dia_inicial - 1 + dias) * 24)


def comprobar_particion(m, ventanas):
    """Por identificadores: cada origen en una sola particion y cada ventana (con sus copias), en entrenamiento.
    Una ventana incluye su calentamiento (repite su primer dia), prefijo, historiales y respuestas."""
    de_origen = {}
    for t, (origen, parte) in enumerate(m):
        need(de_origen.setdefault(origen, parte) == parte, f'la hora de origen {origen} esta en dos particiones')
        need(m[origen] == (origen, parte), f'la hora {t} apunta a un origen que no lo es')
    usadas = {t for d, n in ventanas for t in horas(d, n)}
    fuera = sorted(t for t in usadas if m[t][1] != 'entrenamiento')
    need(not fuera, f'{len(fuera)} horas del dataset fuera de entrenamiento, p. ej. {fuera[:3]}')
    origenes = {m[t][0] for t in usadas}
    copias = [t for t, (o, _) in enumerate(m) if o in origenes]
    need(all(m[t][1] == 'entrenamiento' for t in copias), 'una copia del dataset cae en otra particion')
    return dict(horas=len(usadas), origenes=len(origenes), copias_de_esos_origenes=len(copias))


def main(destino):
    data = texto(generar())
    comprobar(json.loads(data))
    with open(destino, 'xb') as f:
        f.write(data)
    print(hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    need(len(sys.argv) == 3 and sys.argv[1] == '--generar', 'uso: plan_acciones.py --generar destino.json')
    main(sys.argv[2])
