"""Como un episodio se convierte en muestras: entrada hasta la hora h, respuesta en h+1. Usa muestras.construir."""
from collections import Counter

import base
import estados
import muestras

W = muestras.CPU_DISENO_W


def episodio(dias=3):
    """Medicion inventada de 72 h: cada senal vale el numero de su hora, para ver de donde sale cada dato."""
    filas = []
    for h in range(1, 24 * dias + 1):
        causas = {40: ['proteccion'], 60: ['simhvac']}.get(h, [])
        tomada = causas == ['proteccion']
        consigna = [900 + 10 * (h % 5), 400, 15.5, 8]
        cierre = {k: float(h) for k in estados.PERMITIDAS} | dict(
            cpu_W=0.5 * W, sup=['PROTECCION' if tomada else 'NORMAL'] * 4, intervenidos=[0, 1, 2, 3] if tomada else [],
            propuesta=consigna, limitada=consigna, aplicada=consigna)
        filas.append(dict(hora=h, politica='prefijo' if h <= 24 else 'aleatorio_4h', cierre=cierre, torre=[],
                          respuesta=dict(it=[float(h)] * 4), causas=causas, termicas=[]))
    medicion = dict(episodio='D057_SGP', clima='SGP', dia_inicial=57, dias=dias, huella='sintetica', horas=filas)
    return medicion, dict(episodio='D057_SGP', lectura='VALIDO')


medicion, lectura = episodio()
r = muestras.construir([(medicion, lectura)])
print(base.AVISO)
print('Episodio de 72 h. La hora 40 tuvo una proteccion y la 60 una incidencia de convergencia.\n')
print('Destino de las 48 decisiones:', dict(sorted(Counter(x['destino'] for x in r['exposiciones']).items())))
x = next(x for x in r['muestras'] if x['hora_decision'] == 45)
entrada = muestras.entrada_de(medicion, x)
horas = [None if p['mascara'] else int(p['cierre']['zone']) for p in entrada['historial']]
print(f"\nMuestra decidida al cierre de la hora {x['hora_decision']}:")
print('  horas del historial (None = enmascarada):', horas)
print('  consigna candidata para la hora 46:', entrada['candidata'])
print('  respuesta que se quiere predecir, hora', x['hora_respuesta'], ':', x['respuesta']['it'])
print('  dato mas reciente de la entrada:', max(v for v in horas if v), '(nunca la hora 46)')
