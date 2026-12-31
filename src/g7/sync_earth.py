"""Utilizacion inferida de la energia de CPU. Extracto literal de un modulo anterior del Grupo 7: solo lo que usa el codigo publicado."""
import math


def require(condition, context):
    if not condition:
        raise ValueError(context)


def effective(cpu_j, inlet, factors):
    design,base,slope=factors
    scale=design*(base+slope*inlet)
    require(all(math.isfinite(v) for v in (cpu_j,inlet,scale)) and cpu_j>=0 and scale>0,'CPU inversion input')
    return cpu_j/(3600*scale)
