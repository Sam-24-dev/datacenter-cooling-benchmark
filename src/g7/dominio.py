"""Dominio de las curvas activas de la enfriadora y caudal de la torre (protocolo v3.1, 6.3 y 9). Sin motor.

Argumentos segun el fuente de EnergyPlus 23.1.0 (ChillerElectricEIR.cc y CondenserLoopTowers.cc); limites, los de la planta.
El motor recorta los argumentos al limite sin avisar: por eso se comprueba el valor de entrada.
"""
import math

TOL = 1e-6      # en la unidad del argumento
ENFRIADORA, TORRE = 'Chiller:Electric:EIR', 'CoolingTower:VariableSpeed'
# (nombre corto, campo de la enfriadora, ((argumento, senal), ...)). La capacidad usa la CONSIGNA de agua; el EIR, la real.
CURVAS = (
    ('CAPFT', 'cooling_capacity_function_of_temperature_curve_name', (('x', 'consigna_agua'), ('y', 'cond_in'))),
    ('EIRFT', 'electric_input_to_cooling_output_ratio_function_of_temperature_curve_name',
     (('x', 'evap_out'), ('y', 'cond_in'))),
    ('EIRFPLR', 'electric_input_to_cooling_output_ratio_function_of_part_load_ratio_curve_name', (('x', 'plr'),)))
YORK_CAUDAL = (0.75, 1.25)
T_DISENO = 5.05         # C a que el motor pasa el caudal de diseno a masa (InitConvTemp)
MARGEN = 1e-3           # relativo: la densidad de aqui es una formula, la del motor una tabla
# Coeficientes YorkCalc del motor: approach = suma de k * (L/G)^i * rango^j * bulbo^k
YORK = (-0.359741205, -0.055053608, 0.0023850432, 0.173926877, -0.0248473764, 0.00048430224, -0.005589849456,
        0.0005770079712, -0.00001342427256, 2.84765801111111, -0.121765149, 0.0014599242, 1.680428651, -0.0166920786,
        -0.0007190532, -0.025485194448, 0.0000487491696, 0.00002719234152, -0.0653766255555556, -0.002278167,
        0.0002500254, -0.0910565458, 0.00318176316, 0.000038621772, -0.0034285382352, 0.00000856589904,
        -0.000001516821552)


def limites(planta):
    """{curva: {argumento: (senal, minimo, maximo)}} tal como estan en la planta congelada."""
    enfriadora, = planta[ENFRIADORA].values()
    todas = {n: c for tipo, x in planta.items() if tipo.startswith('Curve:') for n, c in x.items()}
    return {corto: {a: (senal, todas[enfriadora[campo]][f'minimum_value_of_{a}'],
                        todas[enfriadora[campo]][f'maximum_value_of_{a}']) for a, senal in args}
            for corto, campo, args in CURVAS}


def causas(subpasos, consigna_agua, lim):
    """Causas de exclusion de un paso. `subpasos`: [[evap_out, cond_in, plr], ...] de cada subpaso HVAC."""
    if not subpasos or consigna_agua is None:
        return {'dominio_desconocido'}
    out = set()
    for evap_out, cond_in, plr in subpasos:
        v = dict(consigna_agua=consigna_agua, evap_out=evap_out, cond_in=cond_in, plr=plr)
        if any(x is None or not math.isfinite(x) for x in v.values()):
            out.add('dominio_desconocido')
        elif plr != 0:      # parada: el motor vuelve antes de evaluar ninguna curva
            out |= {f'dominio:{c}.{a}' for c, args in lim.items() for a, (s, lo, hi) in args.items()
                    if not lo - TOL <= v[s] <= hi + TOL}
    return out


def densidad(t):
    """Agua, kg/m3 (Tilton-Taylor)."""
    return 1000 * (1 - (t + 288.9414) / (508929.2 * (t + 68.12963)) * (t - 3.9863) ** 2)


def york(bulbo, rango, lg):
    return math.fsum(YORK[9 * i + 3 * j + k] * lg ** i * rango ** j * bulbo ** k
                     for i in range(3) for j in range(3) for k in range(3))


class Torre:
    def __init__(self, planta, caudal_diseno):
        """`caudal_diseno`: 'Design Water Flow Rate' de ComponentSizes, m3/s."""
        t, = planta[TORRE].values()
        if (t['model_type'], t['cell_control']) != ('YorkCalc', 'MaximalCell'):
            raise ValueError('torre distinta de la del contrato')
        self.celdas, self.diseno = t['number_of_cells'], caudal_diseno
        self.minimo_celda = caudal_diseno * densidad(T_DISENO) * t['cell_minimum_water_flow_rate_fraction'] / self.celdas
        # el motor calibra: relacion de caudal que a plena corriente de aire da el approach de diseno
        bajo, alto = YORK_CAUDAL
        for _ in range(100):
            medio = (bajo + alto) / 2
            f = york(t['design_inlet_air_wet_bulb_temperature'], t['design_range_temperature'], medio)
            bajo, alto = (medio, alto) if f < t['design_approach_temperature'] else (bajo, medio)
        self.relacion_diseno = bajo
        self.calibrado = caudal_diseno / bajo       # m3/s, las dos celdas

    def paso(self, caudal, entrada):
        """Celdas activas, caudal calibrado por celda (kg/s a la temperatura de entrada), relacion y dictamen."""
        if any(x is None or not math.isfinite(x) for x in (caudal, entrada)):
            return dict(caudal=caudal, celdas=None, calibrado_celda=None, relacion=None, dominio='DOMINIO_NO_COMPROBADO')
        x = caudal / self.minimo_celda
        n = max(1, min(int(x + 0.9999), self.celdas))
        celda = self.calibrado * densidad(entrada) / self.celdas
        r, (lo, hi) = caudal / n / celda, YORK_CAUDAL
        if any(abs(r / y - 1) <= MARGEN for y in (lo, hi)):
            dictamen = 'DOMINIO_NO_COMPROBADO'      # a menos del margen de la formula de densidad
        else:
            dictamen = 'EN_DOMINIO' if lo < r < hi else 'FUERA_DE_DOMINIO'
        return dict(caudal=caudal, celdas=n, calibrado_celda=celda, relacion=r, dominio=dictamen)
