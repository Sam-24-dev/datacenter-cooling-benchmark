"""Episodios cortos del dataset en el motor simulado."""
import json

from comun import G7, U, earth, obj
import control_c
import estados as es
import motor as sim

SENALES = control_c.senales(obj(G7 / 'signals.json'))
# el prefijo del protocolo (seccion 3), escrito aqui aparte del codigo: hora -> suministro, agua
ESCALERA = [[900, 400, min(11 + 0.5 * h, 15.5), min(5.6 + 0.5 * h, 8)] for h in range(24)]
R = lambda v: dict(tipo='rbc', variante=v)
A24 = lambda *o: dict(tipo='aleatorio_24h', objetivos=[list(o)])
A4 = lambda *o: dict(tipo='aleatorio_4h', objetivos=[list(x) for x in o])


def ensayo(dias, dia_inicial=66, clima='SGP', nombre=None):
    return dict(nombre=nombre or f'D{dia_inicial:03d}_{clima}', T=4, controlador='plan', dia_inicial=dia_inicial,
                dias=len(dias) + 1, tramo=f'D{dia_inicial:03d}', clima=clima, politica=dias)


def correr(dias, fisica=sim.fisica_fija, dia_inicial=66, u=None, clase=sim.Motor):
    """Episodio completo con el adaptador real sobre el motor simulado: (motor, registro como quedaria en disco)."""
    e = ensayo(dias, dia_inicial)
    contrato = es.Contrato(U, control_c.controlador_de(U, e), T=4, horas=24 * e['dias'])
    m = clase(4, dias=e['dias'], dia_inicial=dia_inicial, fisica=fisica)
    ctl = control_c.Controlador(m, contrato, u or earth(dia_inicial, e['dias']), SENALES, dia_inicial)
    m.correr(ctl)
    return m, json.loads(json.dumps(ctl.registro()))


def variable(m):
    """Medidas que cambian en cada paso, sin repetir valores entre senales."""
    n = m.d * 96 + m.h * 4 + m.k
    v = sim.fisica_fija(m)
    v.update(zone=20.0 + (n % 7) * 0.5, rh_zone=40.0 + n % 5, inlet=23.0 + (n % 11) * 0.125, rh_inlet=41.0 + n % 3,
             dew=8.0 + (n % 4) * 0.25, supply=m.act['AHU Supply Temp Sch'] + (n % 3) * 0.0625, wetbulb=22.0 + (n % 9) * 0.25,
             outdoor=27.0 + (n % 6) * 0.5, cond_out=36.0 + (n % 8) * 0.5)
    return v


def calor(dia, hora, paso=1, zona=31.0, base=variable):
    """`base` con la zona por encima de 30 en ese paso: P_1 protege en el siguiente."""
    def fisica(m):
        v = base(m)
        if not m.warm and (m.d + 1, m.h + 1, m.k) == (dia, hora, paso):
            v['zone'] = zona
        return v
    return fisica
