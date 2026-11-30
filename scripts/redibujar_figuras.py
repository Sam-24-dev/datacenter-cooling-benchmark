#!/usr/bin/env python3
"""Regenera las figuras desde agregados publicados/autorizados; no simula ni lee datos brutos."""
import argparse
import csv
from pathlib import Path
import numpy as np
from generar_figuras import figures

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT/'resultados_regenerados')
    a = p.parse_args()
    source = ROOT/'results'/'2026-11-29'
    if a.out.resolve().is_relative_to(source.resolve()):
        p.error('No sobrescribir los resultados originales')
    earth = np.loadtxt(source/'Earth_bloques_120h.csv', delimiter=',', skiprows=1)
    if earth.shape != (73,4) or not np.array_equal(earth[:,0], np.arange(1,74)) or not np.isfinite(earth).all() or np.any(earth[:,1:] < 0) or np.any(earth[:,1:] > 1) or np.any(earth[:,1] > earth[:,2]) or np.any(earth[:,2] > earth[:,3]):
        raise ValueError('Agregados Earth inválidos')
    weather = {}
    with (source/'EPW_resumen_mensual.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 24 or {r['estacion'] for r in rows} != {'Singapur','Guayaquil'}:
        raise ValueError('Agregados climáticos inválidos')
    for city in ('Singapur','Guayaquil'):
        selected=sorted((r for r in rows if r['estacion']==city),key=lambda r:int(r['mes']))
        if [int(r['mes']) for r in selected] != list(range(1,13)) or sum(int(r['horas']) for r in selected)!=8760:
            raise ValueError('Calendario agregado inválido')
        arr=np.array([[int(r['mes']),float(r['temperatura_media_C']),float(r['humedad_relativa_media_pct'])] for r in selected])
        if not np.isfinite(arr).all() or not np.all((arr[:,2]>=0)&(arr[:,2]<=100)):
            raise ValueError('Variables climáticas inválidas')
        weather[city]=arr
    figures(earth[:,1:],weather,a.out)
    print('FIGURAS_DESDE_AGREGADOS=3; SIMULACION_EJECUTADA=false')

if __name__=='__main__':
    main()
