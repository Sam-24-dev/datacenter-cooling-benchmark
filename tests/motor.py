"""Motor simulado: orden de callbacks, EMS P_1 (con proteccion) y P_2, desfase de la carga IT. No es EnergyPlus."""
import comun
import trayectoria as tr
from science import expected_it

SET = ('CRAH_Fan_Set', 'CT_Pump_Set', 'CRAH_T_Set', 'Chiller_T_Set')
ACT = ('CRAH Fan', 'Condenser Water Loop Constant Pump', 'AHU Supply Temp Sch', 'Chilled Water Loop Temp - 44F')
EMERGENCIA = (2000.0, 5000.0, 10.0, 5.6)
# factores IT de la planta sintetica
FACTORES = expected_it(comun.obj(comun.RUN / 'plant.epJSON'))
NODOS = {'CRAH Supply Outlet Node': 'supply', 'Chiller Condenser Inlet Temperature': 'cond_in',
         'Chiller Condenser Outlet Temperature': 'cond_out'}


def fisica_fija(m):
    """Valores del paso: constantes salvo el suministro, que sigue a su consigna."""
    return dict(zone=23.0, rh_zone=45.0, inlet=22.0 + 0.01 * m.h, rh_inlet=44.0, dew=9.5,
                supply=m.act['AHU Supply Temp Sch'], cond_in=29.0, cond_out=37.0, secondary_W=30000.0)


class Motor:
    def __init__(self, T, dias_calentamiento=2, subpasos=lambda i: 1 + i % 3, malo=None, dias=1, dia_inicial=1,
                 fisica=fisica_fija):
        self.T, self.calentamiento, self.subpasos, self.malo = T, dias_calentamiento, subpasos, malo
        self.dias, self.dia_inicial, self.fisica = dias, dia_inicial, fisica
        self.act = {**{n: 0.0 for n in SET}, 'ITE_Set': 1.0, **dict(zip(ACT, (500.0, 300.0, 11.0, 5.6)))}
        self.kind, self.warm, self.h, self.k, self.d, self.dt = 1, False, 0, 1, 0, 1.0 / T
        self.ite_rate, self.zona = 1.0, 23.0
        self.v = None
        self.cpu, self.fis, self.log, self.ems = [], [], [], []
        self.bomba = None                                                      # caudal real del paso anterior

    # --- API de intercambio ---
    def kind_of_sim(self, st): return self.kind
    def warmup_flag(self, st): return self.warm
    def api_data_fully_ready(self, st): return self.kind == 3
    def api_error_flag(self, st): return False
    def hour(self, st): return self.h
    def day_of_year(self, st): return self.dia_inicial + self.d
    def zone_time_step_number(self, st): return self.k
    def num_time_steps_in_hour(self, st): return self.T
    def system_time_step(self, st): return self.dt
    def request_variable(self, st, name, key): pass
    def get_variable_handle(self, st, name, key): return -1 if self.malo == key else self._h((name, key))
    def get_meter_handle(self, st, name): return self._h(('meter', name))
    def get_actuator_handle(self, st, ctype, control, key): return -1 if self.malo == key else self._h(('act', key))

    def _h(self, what):
        if not hasattr(self, 'handles'):
            self.handles = []
        if what not in self.handles:
            self.handles.append(what)
        return self.handles.index(what) + 1

    def get_actuator_value(self, st, h): return self.act[self.handles[h - 1][1]]

    def set_actuator_value(self, st, h, v):
        self.log.append((self.kind, self.warm, self.h, self.k, self.handles[h - 1][1], v))
        self.act[self.handles[h - 1][1]] = v

    def get_variable_value(self, st, h):
        name, key = self.handles[h - 1]
        v = self.v or self.fisica(self)
        if name == 'Schedule Value':
            return self.ite_rate if key == 'DataCenter Equipment_SCH' else self.act.get(key, 0.0)
        if name == 'Fan Air Mass Flow Rate':
            return self.act['CRAH Fan']
        if name == 'Pump Mass Flow Rate':
            return self._caudal(v)
        if name == 'Pump Electricity Energy':
            return v['secondary_W'] * self.dt * 3600
        if name == 'System Node Temperature':
            return v[NODOS[key]]
        if name == 'Chiller Evaporator Outlet Temperature':       # argumentos de las curvas (F9)
            return v.get('evap_out', self.act['Chilled Water Loop Temp - 44F'])
        if name == 'Chiller Part Load Ratio':
            return v.get('plr', 0.25)
        if name == 'Site Outdoor Air DryBulb Temperature':
            return v.get('outdoor', 25.0)
        if name.startswith('Chiller Condenser'):
            return v[NODOS[name]]
        if name == 'Site Outdoor Air WetBulb Temperature':
            return v.get('wetbulb', 25.0)
        campo = {'Zone Air Temperature': 'zone', 'Zone Air Relative Humidity': 'rh_zone',
                 'ITE Air Inlet Dry-Bulb Temperature': 'inlet', 'ITE Air Inlet Relative Humidity': 'rh_inlet',
                 'ITE Air Inlet Dewpoint Temperature': 'dew'}.get(name)
        return v[campo] if campo else 25.0

    def get_meter_value(self, st, h): return self.cpu[-1] if self.handles[h - 1][1].startswith('ITE') else 1.0

    def _caudal(self, v):
        """Caudal real de la bomba: el pedido con su tope, salvo que la prueba lo fuerce."""
        return v.get('pump_flow', min(self.act['Condenser Water Loop Constant Pump'], v.get('pump_cap', float('inf'))))

    # --- bucle del motor ---
    def _ems(self):
        self.ite_rate = self.act['ITE_Set']                                    # P_2
        for j, (s, a) in enumerate(zip(SET, ACT)):                              # P_1
            previo = self.bomba if j == 1 and self.bomba is not None else self.act[a]     # P_1 lee el caudal real
            self.act[a] = tr.aplicar(j, previo, self.act[s])
        if self.zona > 30:
            self.act.update(zip(ACT, EMERGENCIA))

    def _paso(self, ctl, real):
        ctl.on_earth(self)
        consumo = self.carga = self.ite_rate                                    # carga fijada por el P_2 anterior
        self._ems()
        self.v = self.fisica(self)
        self.bomba = self._caudal(self.v)
        n = self.subpasos(len(self.cpu) + 1)
        self.dt = 1.0 / self.T / n
        for _ in range(n):
            ctl.on_p1_after(self)
            ctl.on_system(self)
        if real:
            design, base, slope = FACTORES
            self.cpu.append(consumo * 3600 / self.T * design * (base + slope * self.v['inlet']))
            self.fis.append(dict(self.v))
            self.ems.append([self.act[a] for a in ACT])
        ctl.on_zone(self)
        self.zona = self.v['zone']
        self.v = None

    def correr(self, ctl, omitir=None, duplicar=None):
        for kind, warm, dias in ((1, False, 2), (3, True, self.calentamiento), (3, False, self.dias)):
            self.kind, self.warm = kind, warm
            for d in range(dias):
                self.d = d if not warm and kind == 3 else 0
                for h in range(24):
                    for k in range(1, self.T + 1):
                        self.h, self.k = h, k
                        real = kind == 3 and not warm
                        if real and omitir == (h + 1, k):
                            continue
                        self._paso(ctl, real)
                        if real and duplicar == (h + 1, k):
                            ctl.on_zone(self)
        ctl.fin()
        return ctl
