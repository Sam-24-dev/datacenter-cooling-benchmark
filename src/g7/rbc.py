"""RBC v1 y sus variantes R1-R6. Funcion pura de los cierres horarios medidos; umbrales en umbrales.json.

R1 es el RBC v1. Una variante solo sustituye los umbrales que declara umbrales.json['variantes'].

Prioridad: seguridad > humedad > seguimiento > ahorro. Como maximo un cambio por canal.
"""
EPS = 1e-9   # ruido de coma flotante en las comparaciones contra un umbral


class RBC:
    def __init__(self, U, variante='R1'):
        self.p = dict(U['rbc'], **U['variantes'][variante])

    def decidir(self, cierres, consigna):
        p, c = self.p, cierres[-1]
        dos = cierres[-2:] if len(cierres) > 1 else None
        subida = max(0.0, c['zone'] - cierres[-2]['zone']) if dos else 0.0
        seguridad = (c['zone'] >= p['seg_zona'] or c['inlet'] >= p['seg_it']
                     or c['zone'] + subida >= p['seg_zona_mas_subida'])
        humedad = c['rh_inlet'] >= p['hum_hr']
        fan = cond = air = water = 0

        if seguridad:
            fan = p['seg_fan']
        elif c['zone'] > p['fan_zona_alta']:
            fan = p['fan_subir']
        elif dos and all(x['zone'] < p['fan_zona_baja'] for x in dos):
            fan = p['fan_bajar']

        if seguridad:
            air = p['seg_air']
        elif humedad and c['zone'] < p['hum_zona'] and c['inlet'] < p['hum_it']:
            air = p['hum_air']
        elif dos and all(x['zone'] < p['air_zona'] and x['inlet'] < p['air_it'] for x in dos):
            air = p['air_subir']

        limite_bomba = p['water_bomba_fraccion'] * p['secundaria_diseno_W']
        if seguridad:
            water = p['seg_water']
        elif c['supply'] - c['set_air'] > p['water_exceso'] + EPS:
            water = p['water_bajar']
        elif (not humedad and dos and all(abs(x['supply'] - x['set_air']) < p['water_cerca'] - EPS
                                          and x['secondary_W'] < limite_bomba for x in dos)):
            water = p['water_subir']

        salto = c['cond_out'] - c['cond_in']
        if 'cond_objetivo' in p:        # R3 y R6: proponen ese caudal y lo limita la rampa comun; con seguridad se retiene
            cond = 0 if seguridad else p['cond_objetivo'] - consigna[1]
        elif salto > p['cond_salto'] + p['cond_banda']:
            cond = p['cond_paso']
        elif salto < p['cond_salto'] - p['cond_banda'] and not seguridad:
            cond = -p['cond_paso']

        return [v + d for v, d in zip(consigna, (fan, cond, air, water), strict=True)], dict(seguridad=seguridad)
