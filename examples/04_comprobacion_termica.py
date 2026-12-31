"""Que condiciones termicas se etiquetan en una hora. Usa evaluar_d.termicas. La etiqueta no invalida el episodio."""
import base
import evaluar_d

LIMITES = base.U['admisibilidad']
print(base.AVISO)
print(f"Limites: entrada {LIMITES['it'][0]}-{LIMITES['it'][1]} C, humedad <= {LIMITES['hr_max']} %, rocio {LIMITES['rocio'][0]} a "
      f"{LIMITES['rocio'][1]} C, zona < {LIMITES['zona_max']} C, exceso de suministro <= {LIMITES['suministro_exceso']} C\n")
CASOS = (('todo dentro', {}, 25.0), ('entrada justo a 27 C', dict(inlet=27.0), 25.0), ('entrada a 27,01 C', dict(inlet=27.01), 25.0),
         ('zona a 29 C en un solo paso', {}, 29.0), ('humedad del 50,1 %', dict(rh_inlet=50.1), 25.0),
         ('rocio de 15,5 C', dict(dew=15.5), 25.0), ('suministro 0,4 C por encima', dict(supply=11.4), 25.0))
for nombre, cambios, zona in CASOS:
    etiquetas = evaluar_d.termicas(base.hora(**cambios), dict(zona_max=[25.0, zona, 25.0, 25.0]))
    print(f'{nombre:32} -> {etiquetas or "sin infraccion"}')
