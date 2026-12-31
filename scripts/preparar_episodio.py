"""Prepara la carpeta de entradas de un episodio, igual que en el laboratorio, y se detiene ahi. No simula.

    python scripts/preparar_episodio.py C1 data/raw ../episodio_C1

El nombre es un piloto (C1, C2, C3, T1, T2, T3) o un episodio del plan (por ejemplo D001_SGP). La carpeta resultante es la que el
contenedor monta en /lab/input. Preparar no autoriza a ejecutar: vease infra/README.md.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
G7 = RAIZ / 'src/g7'
sys.path[:0] = [str(G7), str(RAIZ / 'scripts')]

import control_c                    # noqa: E402
import derivar_planta as planta     # noqa: E402
import evaluar_c                    # noqa: E402
import plan_acciones                # noqa: E402

CODIGO = ('control_c.py', 'estados.py', 'rbc.py', 'politicas.py', 'trayectoria.py', 'umbrales.json', 'signals.json')
EARTH = 'Earth_hourly.csv'
EARTH_SHA = '6091f601f7d4f689f90f5cccb6e8e51e55ea8b47e4b3c22b294b6000a3873238'
exigir, original = planta.exigir, planta.original


def ensayo_de(nombre):
    """Definicion del episodio: pilotos, de umbrales.json; dataset, del plan congelado."""
    if nombre in ('C1', 'C2', 'C3', 'T1', 'T2', 'T3'):
        return evaluar_c.ensayo_de(nombre)
    plan = json.loads(plan_acciones.PLAN.read_bytes())
    exigir(nombre in {e['nombre'] for e in plan['episodios']}, f'{nombre} no es un piloto ni un episodio del plan')
    return plan_acciones.ensayo_de(plan, nombre)


def archivos(nombre, fuentes):
    """{archivo: bytes} de la carpeta de entradas, con todo comprobado antes de escribir."""
    ensayo = ensayo_de(nombre)
    clima = control_c.clima_de(evaluar_c.UMBRALES, ensayo)
    out = {n: (G7 / n).read_bytes() for n in CODIGO}
    for ext in ('epw', 'stat'):
        n = f"{clima['archivo']}.{ext}"
        out[n] = original(fuentes, n, clima[ext])
    traza = original(fuentes, EARTH, EARTH_SHA)
    u = [float(x) for x in traza.split()]
    exigir(len(u) == 8760, 'la traza no tiene 8.760 horas')
    desde = (ensayo['dia_inicial'] - 1) * 24
    out['earth.json'] = _json(dict(fuente_sha256=planta.huella(traza), u=u[desde:desde + 24 * ensayo['dias']]))
    out['ensayo.json'] = _json(ensayo)
    out['plant.epJSON'], _ = planta.construir(fuentes, ensayo['dia_inicial'], ensayo['dias'], ensayo['T'])
    out['runtime-lock.json'] = _json({n: hashlib.sha256(d).hexdigest() for n, d in out.items()})
    return out


def _json(x):
    return (json.dumps(x, indent=2, sort_keys=True) + '\n').encode()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('nombre')
    ap.add_argument('fuentes', type=Path, help='carpeta con los originales, por ejemplo data/raw')
    ap.add_argument('salida', type=Path, help='carpeta nueva, fuera del repositorio')
    a = ap.parse_args()
    try:
        exigir(not a.salida.resolve().is_relative_to(RAIZ), 'la carpeta debe quedar fuera del repositorio: contiene originales de terceros')
        contenido = archivos(a.nombre, a.fuentes)
        a.salida.mkdir(mode=0o700)
        for n, data in contenido.items():
            (a.salida / n).write_bytes(data)
    except (planta.Incompatible, FileExistsError) as exc:
        raise SystemExit(f'NO SE PREPARO: {exc}')
    print(f'{a.nombre}: {len(contenido)} archivos en {a.salida}. No se ha simulado nada.')


if __name__ == '__main__':
    main()
