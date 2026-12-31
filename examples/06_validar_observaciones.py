"""Que observaciones llegan al controlador y cuales se rechazan. Usa estados.vista y dominio.causas."""
import math

import base
import dominio
import estados

LIMITES = {'CAPFT': {'x': ('consigna_agua', 5, 10), 'y': ('cond_in', 17.78, 46.11)},
           'EIRFT': {'x': ('evap_out', 5, 10), 'y': ('cond_in', 17.78, 46.11)}, 'EIRFPLR': {'x': ('plr', 0.1, 1)}}
print(base.AVISO)
completo = base.hora(rh_zone=45.0, zona_max=25.4, utilizacion=0.5, hora_del_dia=14, clima='SGP')
visto = estados.vista(completo)
print('Senales retiradas antes de decidir:', sorted(set(completo) - set(visto)))
print('Senales que ve el controlador:     ', sorted(visto))
print('\nDominio de las curvas de la enfriadora, por subpaso [agua a la salida, entrada al condensador, carga parcial]:')
for nombre, subpasos, consigna in (
        ('normal', [[5.6, 29.0, 0.25]], 5.6), ('condensador a 16 C en un subpaso', [[5.6, 29.0, 0.25], [5.6, 16.0, 0.25]], 5.6),
        ('lectura no finita', [[5.6, math.nan, 0.25]], 5.6), ('sin subpasos', [], 5.6), ('enfriadora parada', [[5.6, 16.0, 0.0]], 5.6)):
    print(f'  {nombre:34} -> {sorted(dominio.causas(subpasos, consigna, LIMITES)) or "se acepta"}')
