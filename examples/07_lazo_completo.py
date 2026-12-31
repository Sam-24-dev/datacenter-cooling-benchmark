"""Observacion -> decision -> supervisor -> accion, 16 horas seguidas. Control real sobre una planta de juguete."""
import base
import estados
import rbc

HORAS = 16
print(base.AVISO)
print('A las horas 5 y 6 entra mas calor del que la planta de juguete puede retirar.\n')
planta = base.PlantaDeJuguete()
contrato = estados.Contrato(base.U, rbc.RBC(base.U, 'R1'), T=4, horas=HORAS)
accion = None
print('hora  zona max  estado          aplicada: aire cond sumin agua   decision para la hora siguiente')
for h in range(1, HORAS + 1):
    calor = 19500 if h in (5, 6) else 11500      # kW inventados
    for _ in range(4):
        medida = planta.avanzar(accion, calor)
        r = contrato.paso(planta.aplicada, planta.aplicada, medida)
        accion = r['accion']
    c = contrato.cierres[-1]
    estado = next((s for s in ('PROTECCION', 'RECUPERACION') if s in c['sup']), 'NORMAL')
    d = contrato.decisiones[-1] if h < HORAS else None
    cola = '' if not d else base.texto(d['final']) + ('  seguridad' if d['seguridad'] else '') + ('  retenida' if d['tomados'] else '')
    print(f"{h:4}  {c['zona_max']:7.2f}   {estado:13} {base.texto(c['aplicada'])}   {cola}")
print('\nComprobacion aparte del codigo: ninguna consigna decidida cambia mas que su rampa ni sale de la envolvente.')
rampa, envolvente = (estados.por_canal(base.U[k]) for k in ('rampa', 'envolvente'))
for d in contrato.decisiones:
    for antes, despues, paso, (piso, techo) in zip(d['previa'], d['final'], rampa, envolvente):
        assert abs(despues - antes) <= paso + 1e-9 and piso <= despues <= techo, d
print('Decisiones comprobadas:', len(contrato.decisiones))
