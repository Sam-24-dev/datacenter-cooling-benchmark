"""Contrato comun a cualquier controlador: rampa, envolvente, retencion y NORMAL/PROTECCION/RECUPERACION.

Canales en el orden de trayectoria.CANALES: 0 ventilador, 1 condensacion, 2 suministro, 3 agua fria.
Sin motor: lo alimentan el adaptador en linea y la relectura del evaluador, con los mismos datos.
"""
import math
import time

import trayectoria as tr

NOMBRES = ('fan', 'cond', 'air', 'water')
FAN, COND, AIR, WATER = range(4)
MEDIAS = ('zone', 'rh_zone', 'inlet', 'rh_inlet', 'dew', 'supply', 'cond_in', 'cond_out', 'outdoor', 'wetbulb')
SUMAS = ('secondary', 'cpu')
# Lo unico del cierre que ve un controlador (protocolo v3.1, 4). Quedan fuera rh_zone y zona_max, que solo se auditan.
PERMITIDAS = ('zone', 'supply', 'inlet', 'cond_in', 'cond_out', 'rh_inlet', 'dew', 'outdoor', 'wetbulb', 'cpu', 'cpu_W',
              'secondary_W', 'set_air', 'desfase_it', 'sup', 'intervenidos', 'propuesta', 'limitada', 'aplicada')


def vista(cierre):
    return {k: list(cierre[k]) if isinstance(cierre[k], list) else cierre[k] for k in PERMITIDAS if k in cierre}


def por_canal(valores):
    return [valores[n] for n in NOMBRES]


def accion_recortada(j, estado, objetivo):
    """Accion binary32 hacia `objetivo` recortada a [0, 1]; ventana invertida o nula: 0."""
    lo, hi = tr.ventana(j, estado)
    if not lo < hi:
        return 0.0
    return tr.f32(min(max((objetivo - lo) / (hi - lo), 0.0), 1.0))


def limitar(propuesta, previa, U):
    """Primero la rampa desde la consigna anterior, despues la envolvente."""
    out = []
    for n, nuevo, antes in zip(NOMBRES, propuesta, previa, strict=True):
        paso, (piso, techo) = U['rampa'][n], U['envolvente'][n]
        out.append(min(max(min(max(nuevo, antes - paso), antes + paso), piso), techo))
    return out


class LazoAbierto:
    def __init__(self, U, ensayo):
        meta = U['lazo_abierto'][ensayo]
        self.meta = por_canal(meta)
        self.desde, self.meta2 = meta.get('desde_hora'), por_canal({**meta, **meta.get('etapa2', {})})

    def decidir(self, cierres, consigna):
        # se decide la hora len(cierres) + 1: la etapa 2 rige desde el primer paso de `desde_hora`
        return list(self.meta2 if self.desde and len(cierres) + 1 >= self.desde else self.meta), {}


class Trayectoria:
    """Solo para la regresion: consignas horarias prefijadas, sin rampa ni envolvente."""
    libre = True

    def __init__(self, objetivos):
        self.objetivos = objetivos

    def decidir(self, cierres, consigna):
        return list(self.objetivos[len(cierres)]), {}


class Contrato:
    def __init__(self, U, controlador, T, horas, nativo=False):
        """nativo: como la serie S, sin escrituras en el calentamiento ni en la hora 1."""
        self.U, self.controlador, self.T, self.horas, self.nativo = U, controlador, T, horas, nativo
        self.consigna = list(controlador.objetivos[0]) if nativo else por_canal(U['inicial'])
        self.emergencia = por_canal(U['emergencia'])
        self.ultima_cond = self.consigna[COND]
        self.tomado, self.alcanzado = set(), {}
        self.pasos, self.bloque, self.cierres, self.decisiones = 0, [], [], []
        self.propuesta, self.limitada = list(self.consigna), list(self.consigna)     # de la hora en curso
        self.suministro_previo = None       # el del calentamiento no cuenta: el primer desfase queda ausente

    def accion_para(self, estado):
        out = []
        for j in range(4):
            if j not in self.tomado:
                out.append(accion_recortada(j, estado[j], self.consigna[j]))
            else:
                out.append(self._recuperar(j, estado[j]))
        return out

    def _cumple(self, j, valor):
        r = self.U['recuperacion']
        if j == FAN:
            return valor <= r['fan_max'] + r['tol_flujo']
        if j == AIR:
            return valor >= r['air_min'] - r['tol_temp']
        if j == WATER:
            return valor <= r['water'] + r['tol_temp']
        return valor <= self.ultima_cond + r['tol_flujo']

    def _recuperar(self, j, estado):
        """Toda la ventana de P_1 hacia el limite; alcanzado el limite se retiene."""
        if j in self.alcanzado:
            return accion_recortada(j, estado, self.alcanzado[j])
        lo, hi = tr.ventana(j, estado)
        if j == COND:
            return accion_recortada(j, estado, self.ultima_cond)    # recortada: ventana entera hasta llegar
        if not lo < hi:
            return 0.0
        return 1.0 if j == AIR else 0.0

    def es_proteccion(self, aplicada):
        return all(math.isclose(a, e, rel_tol=0, abs_tol=1e-9) for a, e in zip(aplicada, self.emergencia))

    def _avanzar(self, aplicada, estado, fin_de_hora):
        """Clasifica el paso cerrado y actualiza que canales son del supervisor."""
        if self.es_proteccion(aplicada):
            if COND not in self.tomado:
                self.ultima_cond = self.consigna[COND]
            self.tomado, self.alcanzado = {FAN, COND, AIR, WATER}, {}
            return 'PROTECCION'
        estado_paso = 'RECUPERACION' if self.tomado else 'NORMAL'
        for j in self.tomado - set(self.alcanzado):
            if self._cumple(j, estado[j]):
                self.alcanzado[j] = self.ultima_cond if j == COND else estado[j]
        if COND in self.tomado and COND in self.alcanzado:
            self.tomado.discard(COND)
            self.consigna[COND] = self.ultima_cond
        rest = self.tomado & {FAN, AIR, WATER}
        if fin_de_hora and rest and all(self._cumple(j, estado[j]) for j in rest):
            for j in rest:
                piso, techo = self.U['envolvente'][NOMBRES[j]]
                self.consigna[j] = min(max(estado[j], piso), techo)
            self.tomado -= rest
        return estado_paso

    def calentamiento(self, aplicada, estado, k):
        """Sin maquina de estados: cada paso ordena las consignas iniciales, tambien tras una proteccion."""
        return None if self.nativo else self.accion_para(estado)

    def paso(self, aplicada, estado, medida):
        """Cierra un paso real y devuelve la accion del siguiente (None: no se escribe)."""
        self.pasos += 1
        fin_de_hora = self.pasos % self.T == 0
        hora = self.pasos // self.T
        intervenidos, vigente = set(self.tomado), list(self.consigna)     # los que mandaban durante el paso cerrado
        sup = self._avanzar(aplicada, estado, fin_de_hora)
        if sup == 'PROTECCION':
            intervenidos = {FAN, COND, AIR, WATER}
        previo, self.suministro_previo = self.suministro_previo, medida.get('supply')
        desfase = None if previo is None or 'inlet' not in medida else medida['inlet'] - previo
        self.bloque.append(dict(medida, set_air=aplicada[AIR], sup=sup, intervenidos=intervenidos,
                                aplicada=list(aplicada), desfase_it=desfase))
        if fin_de_hora:
            self._cerrar_hora()
            if hora < self.horas:
                self._decidir(hora + 1)
        nativa = self.nativo and self.pasos < self.T
        accion = None if nativa or self.pasos == self.T * self.horas else self.accion_para(estado)
        return dict(sup=sup, tomados=sorted(self.tomado), consigna=list(self.consigna), accion=accion,
                    intervenidos=sorted(intervenidos), vigente=vigente)

    def _cerrar_hora(self):
        b, self.bloque = self.bloque, []
        c = {k: math.fsum(m[k] for m in b) / len(b) for k in MEDIAS + ('set_air',) if k in b[0]}
        c.update({k: math.fsum(m[k] for m in b) for k in SUMAS if k in b[0]})
        if 'secondary' in c:
            c['secondary_W'] = c.pop('secondary') / 3600
        if 'cpu' in c:
            c['cpu_W'] = c['cpu'] / 3600
        desfases = [m['desfase_it'] for m in b]
        c.update(sup=[m['sup'] for m in b], intervenidos=sorted(set().union(*(m['intervenidos'] for m in b))),
                 propuesta=self.propuesta, limitada=self.limitada,
                 aplicada=[math.fsum(m['aplicada'][j] for m in b) / len(b) for j in range(4)],
                 desfase_it=None if None in desfases else math.fsum(desfases) / len(b))
        c['zona_max'] = max(m['zona_max'] for m in b)
        self.cierres.append(c)

    def _decidir(self, hora):
        previa = list(self.consigna)
        inicio = time.perf_counter()
        propuesta, info = self.controlador.decidir([vista(c) for c in self.cierres], list(previa))
        latencia = (time.perf_counter() - inicio) * 1000
        final = list(propuesta) if getattr(self.controlador, 'libre', False) else limitar(propuesta, previa, self.U)
        for j in self.tomado:
            final[j] = previa[j]
        self.consigna = final
        self.propuesta, self.limitada = list(propuesta), list(final)
        decision = dict(hora=hora, previa=previa, propuesta=list(propuesta), final=list(final),
                        seguridad=bool(info.get('seguridad', False)), tomados=sorted(self.tomado), latencia_ms=latencia)
        if 'politica' in info:
            decision['politica'] = info['politica']
        self.decisiones.append(decision)
