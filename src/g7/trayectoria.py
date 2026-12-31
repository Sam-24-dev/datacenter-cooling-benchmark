"""Trayectorias A y B, accion por subpaso, carga Earth, planta por resolucion y agregacion. Sin motor."""
import math
import struct

CANALES = ('CRAH_Fan', 'CT_Pump', 'CRAH_T', 'Chiller_T')
ESTADOS = ('fan_flow', 'pump_flow', 'set_air', 'set_water')   # lo que lee P_1
# (delta, piso, techo) de P_1; igual que protocol.json['translation']
TRADUCCION = ((100, 500, 2000), (100, 300, 5000), (0.5, 11, 22), (0.5, 5.6, 10))
PULSO = range(9, 13)   # horas con 0.875 en ventilador y agua fria (F5.1)


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def ventana(j, estado):
    delta, piso, techo = TRADUCCION[j]
    return max(estado - delta, piso), min(estado + delta, techo)


def aplicar(j, estado, accion):
    lo, hi = ventana(j, estado)
    return (hi - lo) * accion + lo


def accion(j, estado, objetivo):
    """Accion binary32 mas cercana que lleva de `estado` a `objetivo`; fuera de la ventana falla."""
    lo, hi = ventana(j, estado)
    if not lo < hi:
        raise ValueError(f'ventana invertida o nula {CANALES[j]} {(estado, lo, hi)}')
    x = (objetivo - lo) / (hi - lo)
    if not (math.isfinite(x) and 0 <= f32(x) <= 1):
        raise ValueError(f'objetivo fuera de la ventana {CANALES[j]} {(estado, objetivo, lo, hi)}')
    return f32(x)


def objetivos_a(trayectoria):
    """Consignas fisicas horarias que R1 aplico."""
    if [h['hour'] for h in trayectoria] != list(range(1, 25)):
        raise ValueError('trayectoria de R1 incompleta')
    return [[h['applied'][c] for c in CANALES] for h in trayectoria]


def objetivos_b(a):
    """A hasta la hora 8; despues las ventanas del EMS con 0.875 (ventilador, agua) en 9-12 y 0.5 en el resto."""
    b = [list(fila) for fila in a[:8]]
    for h in range(9, 25):
        nominal = [0.875 if h in PULSO and j in (0, 3) else 0.5 for j in range(4)]
        b.append([aplicar(j, b[-1][j], nominal[j]) for j in range(4)])
    return b


def referencia(objetivos, T):
    """Reproduce la cadena del EMS: la accion de cada subpaso sale de lo aplicado en el anterior."""
    estado = list(objetivos[0])   # hora 1 nativa: los pisos
    pasos = []
    for h in range(1, 25):
        for k in range(1, T + 1):
            a = [0.0] * 4 if h == 1 else [accion(j, estado[j], objetivos[h - 1][j]) for j in range(4)]
            estado = [aplicar(j, estado[j], a[j]) for j in range(4)]
            pasos.append(dict(h=h, k=k, accion=a, aplicada=estado))
    return pasos


def earth(u, h, k, T):
    """u[h] rige la hora h: la carga de la hora siguiente se escribe en el ultimo subpaso (desfase de un paso)."""
    return u[min(h + (k == T), 24) - 1]


def planta(raw, T):
    """Planta efectiva de R1; con T=4 cambia un solo valor, sin reserializar el resto."""
    actual = b'"number_of_timesteps_per_hour": 1'
    if raw.count(actual) != 1:
        raise ValueError('Timestep de la planta no localizado una sola vez')
    return raw if T == 1 else raw.replace(actual, actual[:-1] + str(T).encode())


def horaria(puntos, T, suma):
    """(minutos, valor) por paso de zona -> 24 valores: energias sumadas, temperaturas ponderadas por duracion."""
    if len(puntos) != 24 * T:
        raise ValueError(f'{len(puntos)} pasos, se esperaban {24 * T}')
    horas = []
    for i in range(0, len(puntos), T):
        bloque = puntos[i:i + T]
        if suma:
            horas.append(math.fsum(v for _, v in bloque))
        else:
            horas.append(math.fsum(d * v for d, v in bloque) / math.fsum(d for d, _ in bloque))
    return horas
