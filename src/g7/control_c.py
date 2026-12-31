"""Adaptador en lazo cerrado sobre la API de EnergyPlus 23.1. Un episodio por proceso."""
import hashlib
import json
import math
import os
import shutil
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import estados as es
import politicas
import rbc
import trayectoria as tr

OBJETIVOS = (('Fan', 'Fan Air Mass Flow Rate', 'CRAH Fan'),
             ('Pump', 'Pump Mass Flow Rate', 'Condenser Water Loop Constant Pump'),
             ('Schedule:Year', 'Schedule Value', 'AHU Supply Temp Sch'),
             ('Schedule:Year', 'Schedule Value', 'Chilled Water Loop Temp - 44F'))
CONSIGNAS = tuple(('Schedule:Constant', 'Schedule Value', c + '_Set') for c in tr.CANALES)
ITE = ('Schedule:Constant', 'Schedule Value', 'ITE_Set')
LECTURAS = ('fan_flow', 'pump_flow', 'set_air', 'set_water', 'cmd_fan', 'cmd_pump', 'cmd_air', 'cmd_water',
            'ite_set', 'charge_def', 'charge_set', 'excluded')
FLUJOS = ('fan_flow', 'pump_flow')
TERMICAS = ('zone', 'rh_zone')
INSTANTES = ('outdoor', 'wetbulb', 'util')
MEDIDORES = ('facility', 'cpu', 'water')
# Medidas que ve el controlador. Segun el TimestepType del SQL: de zona (una lectura al cierre),
# de sistema promediadas por duracion y de sistema sumadas.
DE_ZONA = ('inlet', 'rh_inlet', 'dew')
DE_SISTEMA = ('supply', 'cond_in', 'cond_out')
ACUMULADAS = ('secondary',)
NUEVAS = DE_ZONA + DE_SISTEMA + ACUMULADAS
# Con cond_in, los argumentos de las curvas de la enfriadora: se guarda cada subpaso, la media podria ocultar uno fuera
CURVAS = ('evap_out', 'plr')
ROCIO = dict(code='dew', name='ITE Air Inlet Dewpoint Temperature',
             key='LargeDataCenterHighITE StandaloneDataCenter IT equipment 1')
CALLBACKS = (('callback_begin_zone_timestep_before_init_heat_balance', 'on_earth'),
             ('callback_after_predictor_before_hvac_managers', 'on_p1_after'),
             ('callback_end_system_timestep_after_hvac_reporting', 'on_system'),
             ('callback_end_zone_timestep_after_zone_reporting', 'on_zone'))
BIBLIOTECA_SHA = 'a8d673fc2a20f1aee9151556255639f9b68c1dc489d954e6d74bfff045c1bc40'
MOTOR_DIR = Path('/lab/engine')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def senales(lista):
    """signals.json de R1 mas el rocio de entrada IT, que la planta ya reporta y R1 no listaba."""
    return lista if any(s['code'] == 'dew' for s in lista) else lista + [ROCIO]


def clima_de(U, ensayo):
    """C1-C3 historicos no declaran clima: son Singapur por definicion."""
    return U['climas']['SGP' if ensayo['nombre'] in ('C1', 'C2', 'C3') else ensayo['clima']]


def controlador_de(U, ensayo):
    """El de un ensayo.json: la politica del plan en el dataset, el de su nombre en C y T."""
    if ensayo['controlador'] == 'plan':
        return politicas.Episodio(U, ensayo['politica'])
    return controlador(ensayo['controlador'], U, ensayo['nombre'])


def controlador(nombre, U, ensayo):
    return {'lazo_abierto': lambda: es.LazoAbierto(U, ensayo), 'rbc': lambda: rbc.RBC(U)}[nombre]()


class Controlador:
    """Callbacks del motor. Cualquier anomalia lanza ValueError; la proteccion del EMS no es una anomalia."""

    def __init__(self, ex, contrato, u, lista, dia_inicial):
        self.ex, self.contrato, self.u, self.dia_inicial = ex, contrato, u, dia_inicial
        self.T = contrato.T
        need(len(u) == contrato.horas, 'carga y episodio de distinta longitud')
        s = {x['code']: x for x in senales(lista)}
        self.variables = {k: (s[k]['name'], s[k]['key']) for k in LECTURAS + TERMICAS + INSTANTES + NUEVAS + CURVAS}
        self.medidores = {k: s[k]['name'] for k in MEDIDORES}
        self.h = {}
        self.pasos, self.earth, self.warmup, self.sub = [], [], [], []
        self.calentado, self.zonas = [], []      # por paso de calentamiento, y sus subpasos
        self.aplicadas = None
        self.accion = [0.0] * 4
        self.ite = None
        self.estado_inicial, self.tomados_iniciales = None, []

    def _real(self, st):
        return self.ex.kind_of_sim(st) == 3 and not self.ex.warmup_flag(st)

    def _handles(self, st):
        if self.h:
            return
        ex = self.ex
        need(ex.api_data_fully_ready(st), 'API no lista')
        h = {k: ex.get_variable_handle(st, *v) for k, v in self.variables.items()}
        h.update({k: ex.get_meter_handle(st, v) for k, v in self.medidores.items()})
        act = {t[2]: ex.get_actuator_handle(st, *t) for t in OBJETIVOS + CONSIGNAS + (ITE,)}
        need(all(type(x) is int and x > 0 for x in [*h.values(), *act.values()])
             and len(set(act.values())) == len(act) and not ex.api_error_flag(st), 'handle invalido')
        self.h = {**h, **act}

    def _leer(self, st, code):
        read = (self.ex.get_meter_value if code in MEDIDORES else self.ex.get_variable_value)
        value = read(st, self.h[code])
        need(math.isfinite(value) and not self.ex.api_error_flag(st), 'lectura ' + code)
        return value

    def _actuador(self, st, name):
        return self.ex.get_actuator_value(st, self.h[name])

    def _escribir(self, st, name, value):
        self.ex.set_actuator_value(st, self.h[name], value)
        need(self._actuador(st, name) == value and not self.ex.api_error_flag(st), 'escritura no confirmada ' + name)

    def _reloj(self, st):
        """(dia del episodio, hora del dia, hora del episodio, subpaso), en secuencia estricta."""
        dia = self.ex.day_of_year(st) - self.dia_inicial
        h, k = self.ex.hour(st) + 1, self.ex.zone_time_step_number(st)
        hora = dia * 24 + h
        need(dia >= 0 and 1 <= h <= 24 and 1 <= k <= self.T and hora <= self.contrato.horas
             and (hora - 1) * self.T + k == len(self.pasos) + 1,
             f'paso fuera de secuencia {(dia, h, k, len(self.pasos))}')
        return dia + 1, h, hora, k

    def on_earth(self, st):
        if self.ex.kind_of_sim(st) == 1:   # dimensionamiento: manda el ITE_Set=1 de la planta
            return
        need(self.ex.kind_of_sim(st) == 3, 'fase desconocida')
        self._handles(st)
        need(self.ex.num_time_steps_in_hour(st) == self.T, 'Timestep distinto del previsto')
        if self.ex.warmup_flag(st):
            need(not self.pasos, 'calentamiento despues del periodo real')
            hora = k = None
            value = self.u[0]
        else:
            _, _, hora, k = self._reloj(st)
            need(len(self.earth) == len(self.pasos), 'escritura Earth duplicada')
            need(self.warmup and self._actuador(st, 'ITE_Set') == self.ite, 'ITE_Set no persistio')
            # u[h+1] en el ultimo subpaso, tambien entre dias; en la ultima hora se retiene
            value = self.u[min(hora + (k == self.T), len(self.u)) - 1]
        self._escribir(st, 'ITE_Set', value)
        self.ite = value
        if hora is None:
            self.warmup.append(value)
        else:
            self.earth.append([hora, k, value])

    def on_p1_after(self, st):
        if self.ex.kind_of_sim(st) != 3:
            return
        values = [self._actuador(st, t[2]) for t in OBJETIVOS]
        need(self.aplicadas is None or values == self.aplicadas, 'P_1 cambio dentro del paso de zona')
        self.aplicadas = values

    def on_system(self, st):
        if not self._real(st):
            if self.ex.kind_of_sim(st) == 3:
                self.zonas.append(self._leer(st, 'zone'))
            return
        codigos = TERMICAS + FLUJOS + DE_SISTEMA + ACUMULADAS + CURVAS
        self.sub.append((self.ex.system_time_step(st), {n: self._leer(st, n) for n in codigos}))

    def _actuar(self, st, accion):
        if accion is None:
            return
        self.accion = accion
        for target, value in zip(CONSIGNAS, accion):
            self._escribir(st, target[2], value)

    def on_zone(self, st):
        if self.ex.kind_of_sim(st) != 3:
            return
        estado = [self._leer(st, n) for n in tr.ESTADOS]
        if self.ex.warmup_flag(st):
            need(self.aplicadas is not None, 'calentamiento sin P_1')
            self.calentado.append(dict(zona_max=max([self._leer(st, 'zone')] + self.zonas),
                                       proteccion=self.contrato.es_proteccion(self.aplicadas)))
            self.zonas = []
            accion = self.contrato.calentamiento(self.aplicadas, estado, self.ex.zone_time_step_number(st))
            self.estado_inicial, self.tomados_iniciales = estado, sorted(self.contrato.tomado)
            self.aplicadas = None
            self._actuar(st, accion)
            return
        dia, h, _, k = self._reloj(st)
        need(len(self.earth) == len(self.pasos) + 1, 'falta la escritura Earth del paso')
        need(self.aplicadas is not None and self.sub, 'paso sin P_1 o sin subpasos HVAC')
        dur = math.fsum(d for d, _ in self.sub)
        need(abs(dur - 1 / self.T) < 1e-8, 'cobertura HVAC del paso')
        media = {n: math.fsum(v[n] * d for d, v in self.sub) / dur
                 for n in TERMICAS + FLUJOS + DE_SISTEMA + CURVAS}
        readbacks = {n: media[n] if n in FLUJOS else self._leer(st, n) for n in LECTURAS}
        api = {n: media[n] for n in TERMICAS + DE_SISTEMA + CURVAS}
        api.update({n: math.fsum(v[n] for _, v in self.sub) for n in ACUMULADAS})
        api.update({n: self._leer(st, n) for n in INSTANTES + MEDIDORES + DE_ZONA})
        zona = max([self._leer(st, 'zone')] + [v['zone'] for _, v in self.sub])
        fila = dict(dia=dia, h=h, k=k, api=api, readbacks=readbacks, aplicadas=self.aplicadas,
                    accion=self.accion, estado=estado, zona_max=zona, subpasos=len(self.sub),
                    curvas=[[v['evap_out'], v['cond_in'], v['plr']] for _, v in self.sub])
        medida = {n: api[n] for n in es.MEDIAS + es.SUMAS}
        r = self.contrato.paso(self.aplicadas, estado, dict(medida, zona_max=zona))
        fila.update(sup=r['sup'], tomados=r['tomados'], intervenidos=r['intervenidos'])
        self.pasos.append(fila)
        self.aplicadas, self.sub = None, []
        self._actuar(st, r['accion'])

    def fin(self):
        n = self.contrato.horas * self.T
        need(len(self.pasos) == len(self.earth) == n and not self.sub
             and self.warmup and len(self.warmup) % (24 * self.T) == 0, 'episodio incompleto')

    def registro(self):
        return dict(T=self.T, horas=self.contrato.horas, pasos=self.pasos, earth=self.earth, warmup=self.warmup,
                    calentamiento=self.calentado,
                    decisiones=self.contrato.decisiones, cierres=self.contrato.cierres, estado_inicial=self.estado_inicial,
                    tomados_iniciales=self.tomados_iniciales)


def obj(path):
    return json.loads(path.read_bytes())


def save(path, value):
    with path.open('x') as out:
        json.dump(value, out, allow_nan=False)


def biblioteca(api):
    path = Path(api.exchange.api._name).resolve(strict=True)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def prohibido(*args):
    raise RuntimeError('run_energyplus prohibido en la etapa guard')


def main(modo):
    """'guard' carga y registra todo sin simular; 'episodio' simula una vez."""
    need(modo in ('guard', 'episodio'), 'modo desconocido')
    os.umask(0o077)
    inputs, work = Path(__file__).resolve().parent, Path.cwd()
    need(not any(work.iterdir()), 'directorio de trabajo no vacio')
    ensayo, U = obj(inputs / 'ensayo.json'), obj(inputs / 'umbrales.json')
    epw = clima_de(U, ensayo)['archivo']
    if modo == 'episodio':
        shutil.copyfile(inputs / 'plant.epJSON', work / 'plant.epJSON')
        for ext in ('.epw', '.stat'):       # montados solo lectura y verificados por runtime-lock
            shutil.copyfile(inputs / (epw + ext), work / (epw + ext))
    sys.path.insert(0, str(MOTOR_DIR))
    from pyenergyplus.api import EnergyPlusAPI
    api = EnergyPlusAPI()
    if modo == 'guard':
        api.runtime.run_energyplus = prohibido
    contrato = es.Contrato(U, controlador_de(U, ensayo), ensayo['T'], 24 * ensayo['dias'])
    ctl = Controlador(api.exchange, contrato, obj(inputs / 'earth.json')['u'], obj(inputs / 'signals.json'),
                      ensayo['dia_inicial'])
    state = api.state_manager.new_state()
    api.runtime.set_console_output_status(state, False)
    for name, key in ctl.variables.values():
        api.exchange.request_variable(state, name, key)

    def fatal(fn):
        def callback(st):
            try:
                fn(st)
            except BaseException:   # ctypes se tragaria la excepcion: parar el proceso
                traceback.print_exc()
                sys.stderr.flush()
                os._exit(71)
        return callback

    for metodo, nombre in CALLBACKS:
        getattr(api.runtime, metodo)(state, fatal(getattr(ctl, nombre)))
    if modo == 'guard':
        path, digest = biblioteca(api)
        need(digest == BIBLIOTECA_SHA, 'biblioteca distinta de la del contrato')
        api.state_manager.delete_state(state)
        need(not any(work.glob('eplusout*')), 'la etapa guard dejo salidas del motor')
        save(work / 'guard.json', dict(guard=True, physical=False, run_energyplus_llamado=False, estado_liberado=True,
                                       callbacks=[m for m, _ in CALLBACKS], variables=len(ctl.variables),
                                       biblioteca=str(path), library_sha256=digest))
        return
    save(work / 'motor.json', dict(run_energyplus_llamado=True))
    code = api.runtime.run_energyplus(state, ['-w', str(work / (epw + '.epw')), '-d', str(work / 'output'),
                                              str(work / 'plant.epJSON')])
    api.state_manager.delete_state(state)
    need(code == 0, f'EnergyPlus salio {code}')
    ctl.fin()
    save(work / 'records.json', ctl.registro())
    save(work / 'effective.json', dict(building='plant.epJSON', output='output'))
    save(work / 'result.json', dict(engine_exit=code, pasos=len(ctl.pasos), library_sha256=biblioteca(api)[1]))


if __name__ == '__main__':
    need(len(sys.argv) == 2, 'uso: control_c.py guard|episodio')
    main(sys.argv[1])
