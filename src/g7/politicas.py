"""Politica de un episodio del dataset (protocolo v3.1, 3 y 6.1): prefijo comun de 24 h y despues lo que diga el plan.

Solo propone. La rampa, la envolvente y el supervisor son los de estados.Contrato y se heredan entre dias.
"""
import rbc

PREFIJO_H = 24
PREFIJO = (900.0, 400.0, 15.5, 8.0)     # hacia donde suben suministro y agua, a 0,5 C por hora
TIPOS = {'aleatorio_4h': 6, 'aleatorio_24h': 1}     # objetivos por dia


class Episodio:
    """`dias`: una entrada del plan por cada dia desde el segundo."""

    def __init__(self, U, dias):
        self.dias = [dict(d) for d in dias]
        self.rbc = {}
        for d in self.dias:
            if d['tipo'] == 'rbc':
                self.rbc[d['variante']] = rbc.RBC(U, d['variante'])
            elif len(d['objetivos']) != TIPOS[d['tipo']] or any(len(o) != 4 for o in d['objetivos']):
                raise ValueError(f'plan: objetivos incompletos {d}')

    def decidir(self, cierres, consigna):
        hora = len(cierres) + 1
        if hora <= PREFIJO_H:
            return list(PREFIJO), dict(politica='prefijo')
        d = self.dias[(hora - 1) // 24 - 1]
        if d['tipo'] == 'rbc':
            propuesta, info = self.rbc[d['variante']].decidir(cierres[-2:], consigna)     # sus dos ultimos cierres
            return propuesta, dict(info, politica=d['variante'])
        n = TIPOS[d['tipo']]
        return list(d['objetivos'][(hora - 1) % 24 * n // 24]), dict(politica=d['tipo'])
