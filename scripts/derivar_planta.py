"""Construye la planta de los pilotos a partir de los originales de cada usuario. No simula ni descarga nada.

    python scripts/derivar_planta.py data/raw planta_dimensionamiento.epJSON
    python scripts/derivar_planta.py data/raw planta_dia66.epJSON --dia-inicial 66

Lee Baseline_DC.epJSON (Xiao-You) y el DDY de Singapur, comprueba sus huellas, aplica los cambios de `CAMBIOS` y escribe un
archivo nuevo. Si el resultado es una de las plantas conocidas, exige que sus bytes sean identicos a los del laboratorio.
"""
import argparse
import copy
import datetime
import hashlib
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SENALES = RAIZ / 'src/g7/signals.json'
BASE = 'Baseline_DC.epJSON'
DDY = 'SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023.ddy'
ENTRADAS = {BASE: 'a7b394f7252b22a598680e58bd9cf5f14a58178262d5140b0d09f98bcfb39d77',
            DDY: 'b79496a2249debea8078e007ad19a99f89778d1564dd94269dd1438f22bc6641'}
# Huellas de las plantas que ejecuto el laboratorio. Clave: (dia inicial, dias, pasos por hora)
CONOCIDAS = {None: '4cafb584e76b3ab13a4b74d15d87cac6ccf6d28bba89f5700e5385a3d6864fee',           # dimensionamiento
             (66, 3, 4): '1eb97129f0b3ac0f2bf95554cbca09ea96eeedbe20b93d74c1dcbac4b11c8f8a',      # C1, T1, T2 y T3
             (129, 3, 4): 'fcf800b62317c2bc1ff8abd9d78efb5bd3b318c1a3a98af9100c7a2286a4eac7'}     # C2 y C3
VIENTO = 2.1            # m/s, media anual que da el STAT de Singapur ("annual (standard) wind speed")
DIAS_DE_DISENO = ('Ann Clg .4% Condns DB=>MWB', 'Ann Htg 99.6% Condns DB')
# Campos de los dos objetos del DDY que se usan, en el orden del formato IDF de EnergyPlus 23.1
LUGAR = ('latitude', 'longitude', 'time_zone', 'elevation')
DIA = ('month', 'day_of_month', 'day_type', 'maximum_dry_bulb_temperature', 'daily_dry_bulb_temperature_range',
       'dry_bulb_temperature_range_modifier_type', 'dry_bulb_temperature_range_modifier_day_schedule_name',
       'humidity_condition_type', 'wetbulb_or_dewpoint_at_maximum_dry_bulb', 'humidity_condition_day_schedule_name',
       'humidity_ratio_at_maximum_dry_bulb', 'enthalpy_at_maximum_dry_bulb', 'daily_wet_bulb_temperature_range',
       'barometric_pressure', 'wind_speed', 'wind_direction', 'rain_indicator', 'snow_indicator',
       'daylight_saving_time_indicator', 'solar_model_indicator', 'beam_solar_day_schedule_name',
       'diffuse_solar_day_schedule_name', 'ashrae_clear_sky_optical_depth_for_beam_irradiance_taub_',
       'ashrae_clear_sky_optical_depth_for_diffuse_irradiance_taud_', 'sky_clearness')
# Senales de diagnostico que el controlador no usa: rocio de entrada e iteraciones del motor
DIAGNOSTICO = (('LargeDataCenterHighITE StandaloneDataCenter IT equipment 1', 'ITE Air Inlet Dewpoint Temperature', 'Timestep'),
               ('SimHVAC', 'HVAC System Solver Iteration Count', 'Detailed'),
               ('SimHVAC', 'Air System Solver Iteration Count', 'Detailed'),
               ('SimHVAC', 'Plant Solver Sub Iteration Count', 'Detailed'),
               ('SimHVAC', 'Plant Solver Half Loop Calls Count', 'Detailed'),
               ('SimAir', 'Air System Simulation Maximum Iteration Count', 'Detailed'),
               ('SimAir', 'Air System Simulation Iteration Count', 'Detailed'))


class Incompatible(ValueError):
    """La entrada no es la esperada: se para antes de escribir."""


def exigir(ok, mensaje):
    if not ok:
        raise Incompatible(mensaje)


def huella(data):
    return hashlib.sha256(data).hexdigest()


def objetos_ddy(texto):
    """[(clase, [campos])] de un DDY: los comentarios empiezan por '!' y cada objeto acaba en ';'."""
    limpio = '\n'.join(linea.split('!', 1)[0] for linea in texto.splitlines())
    partes = [[campo.strip() for campo in objeto.split(',')] for objeto in limpio.split(';')]
    return [(p[0], p[1:]) for p in partes if len(p) > 1]


def _valor(campo, texto):
    if campo in ('month', 'day_of_month') or re.fullmatch(r'[-+]?\d+', texto):
        return int(texto)
    if re.fullmatch(r'[-+]?\d*\.\d*', texto):
        return float(texto)
    return {'Wetbulb': 'WetBulb'}.get(texto, texto)     # la grafia que exige el esquema epJSON


def _campos(nombres, valores):
    return {k: _valor(k, v) for k, v in sorted(zip(nombres, valores)) if v}


def clima_de_diseno(ddy):
    """(Site:Location, SizingPeriod:DesignDay) en epJSON, leidos del DDY."""
    todos = objetos_ddy(ddy)
    lugares = [c for clase, c in todos if clase.lower() == 'site:location']
    dias = [c for clase, c in todos if clase.lower() == 'sizingperiod:designday' and c[0].endswith(DIAS_DE_DISENO)]
    exigir(len(lugares) == 1 and len(dias) == 2, 'el DDY no trae una ubicacion y los dos dias de diseno')
    lugar = {k: float(v) for k, v in _campos(LUGAR, lugares[0][1:]).items()}
    return ({lugares[0][0]: lugar}, {c[0]: _campos(DIA, c[1:]) for c in sorted(dias, key=lambda c: c[0])})


# ---- Los cambios, uno por funcion. Cada uno recibe la planta y la modifica. ----

def carga_reproducible(p, _):
    """P_2 generaba una utilizacion aleatoria. Ahora copia ITE_S, que el adaptador fija con la hora de la traza."""
    p['EnergyManagementSystem:Program']['P_2']['lines'] = [{'program_line': 'SET ITE_rate = ITE_S'}]


def consignas_activas(p, _):
    """Los programas que aplican consignas (P_1) y bateria (P_3, P_4) existian, pero nadie los llamaba."""
    p['EnergyManagementSystem:ProgramCallingManager'] = {
        'P1': {'energyplus_model_calling_point': 'BeginTimestepBeforePredictor',
               'programs': [{'program_name': n} for n in ('P_2', 'P_1', 'P_3')]},
        'P4': {'energyplus_model_calling_point': 'InsideHVACSystemIterationLoop', 'programs': [{'program_name': 'P_4'}]}}


def viento_local(p, _):
    """Media anual del viento de Singapur para los aerogeneradores. No entra en la energia de refrigeracion."""
    for turbina in ('WT1', 'WT2', 'WT3'):
        p['Generator:WindTurbine'][turbina]['annual_local_average_wind_speed'] = VIENTO


def detalle_ems(p, _):
    """Traza completa de los programas de consignas, para poder auditarlos."""
    salida, = p['Output:EnergyManagementSystem'].values()
    salida['ems_runtime_language_debug_output_level'] = 'Verbose'


def medidor_repetido(p, _):
    """El medidor electrico por paso duplicaba el que ya pide el adaptador."""
    del p['Output:Meter:MeterFileOnly']['Output:Meter:MeterFileOnly 2']


def senales(p, _):
    """Sustituye las salidas por las de signals.json, en su orden, mas las de diagnostico."""
    lista = [s for s in json.loads(SENALES.read_bytes()) if not s.get('meter')]
    # los nombres de objeto son los del laboratorio: solo etiquetan, pero cambian los bytes
    nombres = [f'Output:Variable {i}' for i in range(1, 17)]
    nombres += [f"F4 {s['code']}" for s in lista[16:30]] + [f"F5 {s['code']}" for s in lista[30:]]
    filas = [(s['key'], s['name'], 'Timestep') for s in lista] + list(DIAGNOSTICO)
    nombres += [f'F7B diagnostic {i}' for i in range(len(DIAGNOSTICO))]
    p['Output:Variable'] = {n: dict(key_value=k, variable_name=v, reporting_frequency=f)
                            for n, (k, v, f) in zip(nombres, filas, strict=True)}


def dia_de_dimensionamiento(p, _):
    """Un solo dia de 2025. `episodio` pone despues los dias de cada ensayo."""
    periodo, = p['RunPeriod'].values()
    periodo.update(begin_year=2025, end_year=2025, day_of_week_for_start_day='Wednesday', begin_month=1, end_month=1,
                   begin_day_of_month=1, end_day_of_month=1)


def carga_de_diseno(p, _):
    """Dimensionar con la carga completa. 0,45 es lo que trae este archivo; el de evaluacion de Xiao-You ya trae 1.
    La carga Earth se aplica despues, por la API, y no interviene en los tamanos."""
    p['Schedule:Constant']['ITE_Set']['hourly_value'] = 1


def singapur(p, ddy):
    """La planta original esta situada en Sidney. Ubicacion y dias de diseno de Singapur, del DDY del usuario."""
    p['Site:Location'], p['SizingPeriod:DesignDay'] = clima_de_diseno(ddy)


def avisos_detallados(p, _):
    """Pide al motor el detalle de cada aviso; el evaluador los clasifica."""
    p['Output:Diagnostics'] = {'F7B': {'diagnostics': [{'key': 'DisplayExtraWarnings'}]}}


CAMBIOS = (carga_reproducible, consignas_activas, viento_local, detalle_ems, medidor_repetido, senales,
           dia_de_dimensionamiento, carga_de_diseno, singapur, avisos_detallados)


def dimensionamiento(base, ddy):
    """La planta con la que se dimensionan los equipos, como diccionario. No modifica `base`."""
    p = copy.deepcopy(base)
    for cambio in CAMBIOS:
        cambio(p, ddy)
    return p


def episodio(planta, dia_inicial, dias, T):
    """La misma planta con T pasos por hora y los dias del ensayo. Nada mas cambia."""
    exigir(1 <= dia_inicial and dias >= 1 and dia_inicial + dias - 1 <= 365, 'los dias no caben en 2025')
    exigir(T > 0 and 60 % T == 0, 'pasos por hora no admitidos')
    p = copy.deepcopy(planta)
    ini = datetime.date(2025, 1, 1) + datetime.timedelta(dia_inicial - 1)
    fin = ini + datetime.timedelta(dias - 1)
    periodo, = p['RunPeriod'].values()
    periodo.update(begin_month=ini.month, begin_day_of_month=ini.day, end_month=fin.month, end_day_of_month=fin.day,
                   day_of_week_for_start_day=ini.strftime('%A'))
    paso, = p['Timestep'].values()
    paso['number_of_timesteps_per_hour'] = T
    return p


def original(carpeta, nombre, esperada):
    """Bytes de un original, elegido por su huella: puede haber otra edicion con el mismo nombre."""
    hallados = [p.read_bytes() for p in sorted(Path(carpeta).rglob(nombre)) if p.is_file()]
    exigir(hallados, f'falta {nombre}: vease data/README.md')
    buenos = [d for d in hallados if huella(d) == esperada]
    exigir(buenos, f'{nombre} es otra version: huella {huella(hallados[0])}')
    return buenos[0]


def leer(carpeta):
    """Los dos originales, solo si son exactamente los esperados."""
    base, ddy = (original(carpeta, n, h) for n, h in ENTRADAS.items())
    return json.loads(base), ddy.decode('utf-8', errors='replace')


def construir(carpeta, dia_inicial=None, dias=3, T=4):
    """(bytes de la planta, huella conocida o None). Sin dia inicial, la de dimensionamiento."""
    p = dimensionamiento(*leer(carpeta))
    if dia_inicial is None:
        clave, sangria = None, 2
    else:
        clave, sangria, p = (dia_inicial, dias, T), 4, episodio(p, dia_inicial, dias, T)
    data = json.dumps(p, indent=sangria).encode()       # la misma serializacion que uso el laboratorio
    conocida = CONOCIDAS.get(clave)
    exigir(conocida in (None, huella(data)), 'la planta no coincide con la del laboratorio')
    return data, conocida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('fuentes', type=Path, help='carpeta con los originales, por ejemplo data/raw')
    ap.add_argument('salida', type=Path, help='archivo nuevo; no se sobrescribe')
    ap.add_argument('--dia-inicial', type=int, help='dia de 2025 en que empieza el episodio (1 a 365)')
    ap.add_argument('--dias', type=int, default=3)
    ap.add_argument('--pasos', type=int, default=4, help='pasos de zona por hora')
    a = ap.parse_args()
    try:
        data, conocida = construir(a.fuentes, a.dia_inicial, a.dias, a.pasos)
        with a.salida.open('xb') as f:
            f.write(data)
    except (Incompatible, FileExistsError) as exc:
        raise SystemExit(f'NO SE CONSTRUYO: {exc}')
    print(f'{a.salida}: {huella(data)}')
    print('IDENTICA a la del laboratorio' if conocida else 'sin referencia del laboratorio para estos dias: solo se comprobaron las entradas')


if __name__ == '__main__':
    main()
