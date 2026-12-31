"""Recalcula el contraste 400 -> 300 kg/s con los agregados REALES de results/2026-12-29/pilotos.csv."""
import csv

import base

PARTES = ('enfriadora', 'ventilador_crah', 'bomba_primaria', 'bomba_secundaria', 'bomba_condensacion', 'ventilador_torre')
with (base.RAIZ / 'results/2026-12-29/pilotos.csv').open(encoding='utf-8', newline='') as f:
    pilotos = {fila['piloto']: {p: float(fila[p + '_GJ']) for p in PARTES} for fila in csv.DictReader(f)}

print('DATOS REALES AGREGADOS de seis pilotos de EnergyPlus, horas 25-72. No comparan controladores.\n')
for clima, a, b in (('Singapur', 'C1', 'T2'), ('Guayaquil', 'T1', 'T3')):
    e400, e300 = pilotos[a], pilotos[b]
    s400, s300 = sum(e400.values()), sum(e300.values())
    c400, c300 = s400 - e400['ventilador_torre'], s300 - e300['ventilador_torre']
    print(f'{clima}: E400 = {s400:.3f} GJ, E300 = {s300:.3f} GJ')
    for p in PARTES:
        print(f'  {p:20} {e300[p] - e400[p]:+8.3f} GJ')
    print(f'  cambio con seis componentes:   100 x (E300/E400 - 1) = {100 * (s300 / s400 - 1):+.3f} %')
    print(f'  cambio sin ventilador de torre:                        {100 * (c300 / c400 - 1):+.3f} %\n')
print('Es el efecto de una consigna fija. No es ahorro del RBC ni del controlador hibrido.')
