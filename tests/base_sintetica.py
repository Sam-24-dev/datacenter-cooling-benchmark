"""Evidencia SINTETICA para las pruebas publicas. Ningun valor de aqui es una medicion ni sale de un archivo de terceros.

Escribe en un directorio temporal lo minimo que lee el evaluador: una planta con solo los campos que se consultan, una corrida
de 24 h con el esquema SQLite de EnergyPlus, una carga horaria inventada y dos climas de relleno. Los campos numericos que
coinciden con el modelo real son los que el protocolo publica (limites de las curvas, potencia IT de diseno, torre).
"""
import json
import math
import sqlite3
from pathlib import Path

VERSION = 'EnergyPlus, Version 23.1.0-87ed9199d4, YMD=SINTETICO'
CPU_DISENO_W = 15000013.354752
CLIMAS = {'SGP': 'SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023',
          'GYE': 'ECU_GY_Guayaquil-Olmedo.Intl.AP.842030_TMYx.2009-2023'}
CONTADORES = ('HVAC System Solver Iteration Count', 'Air System Solver Iteration Count', 'Plant Solver Sub Iteration Count',
              'Plant Solver Half Loop Calls Count', 'Air System Simulation Maximum Iteration Count',
              'Air System Simulation Iteration Count')
# Medias horarias inventadas, dentro del dominio de las curvas y de la torre: asi cada prueba provoca su propio incumplimiento
VALORES = dict(outdoor=28.0, wetbulb=24.0, condenser=29.0, cond_in=29.0, cond_out=36.0, zone=23.0, return_air=23.0, supply=11.0,
               evap_out=5.6, inlet=18.0, rh_inlet=50.0, rh_zone=50.0, dew=10.0, plr=0.25, cycling=1.0, cop=5.0)
FIN = 'EnergyPlus Completed Successfully-- 7 Warning; 0 Severe Errors; Elapsed Time=00hr 00min  1.00sec\n'
ERR = f'''Program Version,{VERSION},
   ** Warning ** Timestep: aviso sintetico previo a la simulacion.
   **   ~~~   ** Continuacion sintetica.
   ************* Beginning Zone Sizing Calculations
   ** Warning ** ProcessScheduleInput: Schedule:Constant="SINTETICO", aviso previo.
   ** Warning ** CheckZoneAirDistribution: ZoneAirDistribution sintetico, aviso previo.
   ** Warning ** SizeFan: Potential issue with equipment sizing for Fan:VariableVolume VENTILADOR SINTETICO
   **   ~~~   ** User-Specified maximum_flow_rate [m3/s] = 5000.00000
   ** Warning ** Weather file location will be used rather than entered (IDF) Location object.
   **   ~~~   ** ..Location object=SINTETICA
   ************* Beginning Simulation
   ** Warning ** Data Exchange API: aviso sintetico durante la simulacion.
   ** Warning ** CurveManager: curva "COMMERCIAL-COAL" sintetica, aviso durante la simulacion.
   ************* Simulation Error Summary *************
   ************* EnergyPlus Warmup Error Summary. During Warmup: 0 Warning; 0 Severe Errors.
   ************* {FIN}'''


def carga(horas=8760):
    """Utilizacion inventada, entre 0,3 y 0,7 y distinta en cada hora de un mismo dia."""
    return [round(0.5 + 0.15 * math.sin(2 * math.pi * h / 24) + 0.05 * math.sin(h * h % 97), 6) for h in range(horas)]


def planta():
    """Solo los campos que lee el codigo publicado. No es un modelo que EnergyPlus pueda ejecutar."""
    limites = dict(minimum_value_of_x=5, maximum_value_of_x=10, minimum_value_of_y=17.78, maximum_value_of_y=46.11)
    it = dict(coefficient1_constant=-0.05, coefficient2_x=1, coefficient3_x_2=0, coefficient4_y=0.002, coefficient5_y_2=0,
              coefficient6_x_y=0)
    esquinas = [(0, 0), (20, 0), (20, 10), (0, 10)]
    return {
        'BuildingSurface:Detailed': {'PISO SINTETICO': dict(surface_type='Floor', vertices=[
            dict(vertex_x_coordinate=x, vertex_y_coordinate=y, vertex_z_coordinate=0) for x, y in esquinas])},
        'Chiller:Electric:EIR': {'ENFRIADORA SINTETICA': dict(
            cooling_capacity_function_of_temperature_curve_name='CAPFT SINTETICA',
            electric_input_to_cooling_output_ratio_function_of_temperature_curve_name='EIRFT SINTETICA',
            electric_input_to_cooling_output_ratio_function_of_part_load_ratio_curve_name='EIRFPLR SINTETICA')},
        'CoolingTower:VariableSpeed': {'TORRE SINTETICA': dict(
            model_type='YorkCalc', cell_control='MaximalCell', number_of_cells=2, cell_minimum_water_flow_rate_fraction=0.33,
            design_inlet_air_wet_bulb_temperature=25.6, design_range_temperature=5.6, design_approach_temperature=3.9)},
        'Curve:Biquadratic': {'CAPFT SINTETICA': limites, 'EIRFT SINTETICA': limites, 'IT SINTETICA': it},
        'Curve:Quadratic': {'EIRFPLR SINTETICA': dict(minimum_value_of_x=0.1, maximum_value_of_x=1)},
        'ElectricEquipment:ITE:AirCooled': {'IT SINTETICO': dict(
            cpu_loading_schedule_name='Always On Discrete', design_power_input_schedule_name='DataCenter Equipment_SCH',
            cpu_power_input_function_of_loading_and_air_temperature_curve_name='IT SINTETICA', design_fan_power_input_fraction=0,
            watts_per_zone_floor_area=CPU_DISENO_W / 200)},
        'RunPeriod': {'Run Period 1': dict(
            begin_day_of_month=1, begin_month=1, begin_year=2025, day_of_week_for_start_day='Wednesday', end_day_of_month=1,
            end_month=1, end_year=2025, use_weather_file_daylight_saving_period='No')},
        'RunPeriodControl:DaylightSavingTime': {'RunPeriodControl:DaylightSavingTime 1': dict(
            end_date='1st Sunday in November', start_date='2nd Sunday in March')},
        'Timestep': {'Timestep 1': dict(number_of_timesteps_per_hour=1)}}


def tamanos(bomba_W, escala=1.0):
    """54 registros como los de ComponentSizes, con un campo repetido y un cero. Solo cuatro valores tienen significado."""
    filas = [('AirTerminal:SingleDuct:VAV:NoReheat', 'TERMINAL SINTETICA', 'Design Size Maximum Air Flow Rate', 1380.0, 'm3/s'),
             ('Pump:VariableSpeed', 'CHILLED WATER LOOP SECONDARY PUMP', 'Design Power Consumption', bomba_W, 'W'),
             ('PlantLoop', 'CONDENSER WATER LOOP', 'Maximum Loop Flow Rate', 3.26, 'm3/s'),
             ('PlantLoop', 'CONDENSER WATER LOOP', 'Plant Loop Volume', 390.0, 'm3'),
             ('CoolingTower:VariableSpeed', 'TORRE SINTETICA', 'Design Water Flow Rate', 3.2594239632658004, 'm3/s'),
             ('CoolingTower:VariableSpeed', 'TORRE SINTETICA', 'Fan Power at Design Air Flow Rate', 790000.0, 'W'),
             ('CoolingTower:VariableSpeed', 'TORRE SINTETICA', 'Nominal Capacity', 75000000.0, 'W'),
             ('Pump:VariableSpeed', 'CONDENSER WATER LOOP CONSTANT PUMP', 'Design Minimum Flow Rate', 0.0, 'm3/s')]
    filas += [('Relleno:Sintetico', f'COMPONENTE {i:02d}', 'Design Size', 10.0 + i, 'm3/s') for i in range(44)]
    filas += [('PlantEquipmentOperation:ComponentSetpoint', 'CHILLED WATER LOOP SETPOINT OPERATION SCHEME',
               'Design Water Flow Rate', 1.6, 'm3/s')] * 2
    return [(i, *f[:3], f[3] * escala, f[4]) for i, f in enumerate(filas, 1)]


def base_de_datos(path, senales, bomba_W, escala=1.0):
    """24 h con las tablas y columnas de eplusout.sql que lee el evaluador."""
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript('''
create table Simulations (SimulationIndex integer primary key, EnergyPlusVersion text, TimeStamp text, NumTimestepsPerHour integer,
 Completed bool, CompletedSuccessfully bool);
create table EnvironmentPeriods (EnvironmentPeriodIndex integer primary key, SimulationIndex integer, EnvironmentName text,
 EnvironmentType integer, foreign key(SimulationIndex) references Simulations(SimulationIndex));
create table Time (TimeIndex integer primary key, Year integer, Month integer, Day integer, Hour integer, Minute integer, Dst integer,
 Interval integer, IntervalType integer, SimulationDays integer, DayType text, EnvironmentPeriodIndex integer, WarmupFlag integer);
create table ReportDataDictionary (ReportDataDictionaryIndex integer primary key, IsMeter integer, Type text, IndexGroup text,
 TimestepType text, KeyValue text, Name text, ReportingFrequency text, ScheduleName text, Units text);
create table ReportData (ReportDataIndex integer primary key, TimeIndex integer, ReportDataDictionaryIndex integer, Value real,
 foreign key(TimeIndex) references Time(TimeIndex),
 foreign key(ReportDataDictionaryIndex) references ReportDataDictionary(ReportDataDictionaryIndex));
create table ComponentSizes (ComponentSizesIndex integer primary key, CompType text, CompName text, Description text, Value real, Units text);
''')
    db.execute('insert into Simulations values (1,?,?,1,?,?)', (VERSION, 'SINTETICO', 'FALSE', 'FALSE'))
    db.execute("insert into EnvironmentPeriods values (3,1,'RUN PERIOD 1',3)")
    # el rocio se anadio despues a la lista y solo trae codigo, nombre y clave
    dd = [(s.get('meter', 0), s.get('aggregation', 'Avg'), s['key'] or None, s['name'], 'Zone Timestep', s.get('unit', 'C'))
          for s in senales]
    dd += [(1, 'Sum', None, 'Electricity:Facility', 'Daily', 'J')]
    dd += [(0, 'Sum', 'SimHVAC', n, 'HVAC System Timestep', '') for n in CONTADORES]
    db.executemany("insert into ReportDataDictionary values (?,?,?,'SINTETICO','Zone',?,?,?,null,?)",
                   [(i, *f) for i, f in enumerate(dd, 7)])
    db.executemany("insert into Time values (?,2025,1,1,?,0,0,60,-1,1,'Wednesday',3,0)", [(h, h) for h in range(1, 25)])
    codigo = {(s['name'], s['key'] or None): s['code'] for s in senales}
    filas = [(h, i, 1e8 * (1 + i % 5) + 1e5 * h if f[-1] == 'J' else VALORES.get(codigo[f[3], f[2]], 1.0) + 0.01 * h)
             for i, f in enumerate(dd, 7) if f[4] == 'Zone Timestep' for h in range(1, 25)]
    db.executemany('insert into ReportData values (?,?,?,?)', [(n, *f) for n, f in enumerate(filas, 1)])
    db.executemany('insert into ComponentSizes values (?,?,?,?,?,?)', tamanos(bomba_W, escala))
    db.commit()
    db.close()


def crear(lab, senales, bomba_W):
    """lab/ con la misma disposicion que describe rutas.py, mas climas/."""
    lab = Path(lab)
    (lab / 'Earth_hourly.csv').write_text('\n'.join(map(str, carga())) + '\n')
    (lab / 'climas').mkdir()
    for clima, nombre in CLIMAS.items():
        for ext in ('epw', 'stat'):
            (lab / 'climas' / f'{nombre}.{ext}').write_text(f'ARCHIVO CLIMATICO SINTETICO {clima} {ext}: sin datos\n')
    # una corrida de dimensionamiento y otra de Guayaquil, con tamanos algo distintos
    for run, escala in ((lab / 'dimensionamiento', 1.0), (lab / 'pilotos/T1/run/s', 1.002)):
        (run / 'output').mkdir(parents=True)
        (run / 'effective.json').write_text(json.dumps(dict(building='plant.epJSON', output='output')))
        (run / 'plant.epJSON').write_text(json.dumps(planta(), indent=4))
        base_de_datos(run / 'output/eplusout.sql', senales, bomba_W, escala)
        (run / 'output/eplusout.err').write_text(ERR)
        (run / 'output/eplusout.end').write_text(FIN)
