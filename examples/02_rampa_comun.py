"""La misma restriccion para cualquier controlador: primero la rampa, despues la envolvente. Usa estados.limitar."""
import base
import estados
import rbc

print(base.AVISO)
print('Un controlador pide un salto grande: 1500 kg/s, 1000 kg/s, 15,5 C y 10 C desde', base.texto(base.INICIAL))
actual = list(base.INICIAL)
for n in range(1, 7):
    actual = estados.limitar([1500, 1000, 15.5, 10], actual, base.U)
    print(f'  hora {n}: {base.texto(actual)}')

print('\nLa variante R3 propone siempre 300 kg/s de condensacion. La rampa comun decide cuanto se acerca cada hora:')
control, actual = rbc.RBC(base.U, 'R3'), [900, 750, 11, 5.6]
for n in range(1, 7):
    propuesta, _ = control.decidir([base.hora(), base.hora()], actual)
    actual = estados.limitar(propuesta, actual, base.U)
    print(f'  hora {n}: propone {propuesta[1]:.0f}, se aplica {actual[1]:.0f}')
print('\nFuera de la envolvente no se sale nunca:', base.texto(estados.limitar([0, 0, 0, 0], base.INICIAL, base.U)))
