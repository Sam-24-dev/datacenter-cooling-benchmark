"""Una proteccion de la planta y la vuelta gradual. Usa estados.Contrato con un controlador que no cambia nada."""
import base
import estados
import trayectoria


class Fijo:
    def decidir(self, cierres, consigna):
        return list(base.INICIAL), {}


print(base.AVISO)
print('En el paso 3 la zona pasa de 30 C y la planta aplica su propia proteccion en el paso 4.\n')
print('paso  estado         aire   cond  sumin   agua  canales del supervisor')
contrato = estados.Contrato(base.U, Fijo(), T=4, horas=5)
aplicada, zona = list(base.INICIAL), 25.0
for paso in range(1, 21):
    if zona > 30:
        aplicada = [2000, 5000, 10, 5.6]
    zona = 30.5 if paso == 3 else 25.0
    medida = {k: 1.0 for k in estados.MEDIAS + estados.SUMAS} | dict(zone=zona, zona_max=zona)
    r = contrato.paso(aplicada, aplicada, medida)
    print(f"{paso:4}  {r['sup']:13} {base.texto(aplicada)}  {[estados.NOMBRES[j] for j in r['tomados']]}")
    if r['accion']:
        aplicada = [trayectoria.aplicar(j, x, a) for j, (x, a) in enumerate(zip(aplicada, r['accion']))]
