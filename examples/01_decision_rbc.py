"""Que decide el RBC en siete situaciones. Usa src/g7/rbc.py sin cambios."""
import base
import rbc

control = rbc.RBC(base.U, 'R1')
consigna = [1000, 600, 13.0, 7.0]
h = base.hora
CASOS = (
    ('zona a 28,6 C: seguridad', [h(), h(zone=28.6)]),
    ('zona estable a 27,5 C: mas aire', [h(zone=27.5), h(zone=27.5)]),
    ('zona de 25 a 27,5 C en una hora: seguridad', [h(), h(zone=27.5)]),
    ('dos horas frias: menos aire y se relaja', [h(zone=23.5), h(zone=23.4)]),
    ('humedad de entrada al 49 %', [h(rh_inlet=48.0), h(rh_inlet=49.0)]),
    ('suministro 0,5 C por encima de su consigna', [h(), h(supply=11.5)]),
    ('salto del condensador de 9 C', [h(), h(cond_out=38.0)]))

print(base.AVISO)
print('Consigna de partida:', base.texto(consigna), ' (aire, condensacion, suministro, agua)\n')
for nombre, cierres in CASOS:
    propuesta, info = control.decidir(cierres, consigna)
    cambios = [round(b - a, 2) for a, b in zip(consigna, propuesta)]
    print(f"{nombre:44} -> {base.texto(propuesta)}  cambio {cambios}{'  SEGURIDAD' if info['seguridad'] else ''}")
