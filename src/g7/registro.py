"""Registro unico de arranques (protocolo v3.1, 12.2): JSONL de solo adicion, encadenado por huellas y con espejo.

Cada linea se escribe antes, entera, en el espejo del expediente (espejo/<n>.json) y despues se anade al registro. Si el
registro y los espejos no dicen lo mismo, nada se lanza: ni una linea borrada ni una escritura a medias pasan inadvertidas.
"""
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

CAMPOS = ('n', 'anterior', 'utc', 'evento', 'campana', 'expediente', 'ensayo', 'intento', 'autorizacion', 'cupo', 'contenedor',
          'inicio', 'fin', 'motor_arrancado', 'lectura', 'acumulado', 'detalle')
EVENTOS = ('reserva', 'contenedor', 'inicio_motor', 'terminacion', 'lectura', 'cierre', 'conciliacion')
LIMITES = dict(dataset=50, puesta_en_marcha=2, reserva_tecnica=5)
HISTORICO = 'historico'
CERO = '0' * 64
# Dictamenes que cierran un intento, y los que lo dejan abierto para completar solo su evaluacion
CIERRAN = ('PENDIENTE', 'FALLO_EXTERNO', 'DEFECTO_ADAPTADOR')
COMPLETAN = ('TERMINADO', 'DEFECTO_EVALUADOR', 'DEFECTO_LANZADOR')
LECTURAS = ('VALIDO', 'NO_VALIDO', 'SIN_RESOLVER')


class Roto(RuntimeError):
    """El registro no cuadra: no se lanza nada."""


def need(ok, message):
    if not ok:
        raise Roto('registro: ' + message)


def ahora():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def canonico(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(',', ':'))


def huella(evento):
    return hashlib.sha256(canonico({k: v for k, v in evento.items() if k != 'huella'}).encode()).hexdigest()


def linea(evento):
    return (canonico(dict(evento, huella=huella(evento))) + '\n').encode()


def sincronizar(directorio):
    fd = os.open(directorio, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def escribir(path, data):
    """Archivo nuevo, completo y persistente, o nada: temporal, fsync y enlace exclusivo."""
    path = Path(path)
    if not isinstance(data, bytes):
        data = (json.dumps(data, indent=1, sort_keys=True, allow_nan=False) + '\n').encode()
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp, path)       # falla si ya existe
    finally:
        os.unlink(tmp)
    sincronizar(path.parent)


def leer(data):
    """Los eventos de unos bytes completos: formato canonico, numeracion y cadena."""
    need(data.endswith(b'\n') or not data, 'la ultima linea esta cortada')
    eventos, anterior = [], CERO
    for n, bruto in enumerate(data.split(b'\n')[:-1], 1):
        try:
            e = json.loads(bruto)
        except ValueError:
            raise Roto(f'registro: linea {n} ilegible') from None
        need(isinstance(e, dict) and set(e) == {*CAMPOS, 'huella'} and linea(e) == bruto + b'\n', f'linea {n} alterada')
        need(e['n'] == n and e['anterior'] == anterior, f'linea {n}: cadena rota')
        need(e['evento'] in EVENTOS, f'linea {n}: evento desconocido')
        anterior = e['huella']
        eventos.append(e)
    return eventos


def comprobar_reemplazo(e, anterior, donde):
    d, cupo = e['detalle'], e['cupo']
    previo = anterior['reserva'] if anterior else None
    if anterior and anterior['estado']=='PENDIENTE':
        need(cupo == previo['cupo'], f'{donde}: pendiente cambio de cupo')
    if anterior and anterior['estado']=='FALLO_EXTERNO':
        need(cupo=='reserva_tecnica', f'{donde}: fallo externo exige reserva tecnica')
    if anterior and anterior['estado']=='DEFECTO_ADAPTADOR':
        need(cupo=='puesta_en_marcha', f'{donde}: defecto de adaptador sin puesta en marcha')
    if cupo == 'reserva_tecnica':
        need(previo and d.get('condiciones') and d['condiciones']==previo['detalle'].get('condiciones')
             and d.get('versiones',{}).get('adaptador') and
             d['versiones']['adaptador']==previo['detalle'].get('versiones',{}).get('adaptador'),
             f'{donde}: reemplazo externo con otro adaptador o condiciones')
    if cupo == 'puesta_en_marcha':
        need(type(d.get('tanda')) is int and d['tanda']==1 and e['ensayo'] in ('D001_SGP','D001_GYE','D057_SGP','D057_GYE'),
             f'{donde}: la puesta en marcha solo cubre la tanda 1')
        c = d.get('cambio') or {}
        j = c.get('justificaciones', {}).get(e['ensayo'], {})
        need(previo and c.get('aceptado') is True and c.get('evidencia_sha256') and c.get('revisor')
             and c.get('pruebas') and j.get('recuperable_offline') is False
             and j.get('intento') == c.get('afectados', {}).get(e['ensayo'])
             and all(isinstance(j.get(k),str) and j[k].strip()
                     for k in ('defecto','evidencia','no_recuperable','exclusion'))
             and c.get('clasificacion')=='DEFECTO_ADAPTADOR' and c.get('dictamen')
             and d.get('tipo')=='CONTINUAR' and e['autorizacion'] and e['autorizacion']==d.get('puesta_autorizada')
             and d.get('adenda_adoptada')=='920ff087ec40961cb2e0b10a40c5a09acf1335007d021b6b863ce83c4ac45e61'
             and c.get('afectados',{}).get(e['ensayo']) and len(c['afectados'])<=2
             and c.get('corregida')==d.get('versiones') and c['anterior']['adaptador']!=c['corregida']['adaptador']
             and (anterior['estado']=='PENDIENTE' and previo['detalle'].get('cambio')==c or
                  c['afectados'][e['ensayo']]==previo['intento'] and
                  c['anterior']['adaptador']==previo['detalle']['versiones']['adaptador']),
             f'{donde}: puesta en marcha sin defecto acreditado o autorizacion especifica')


def intentos(eventos):
    """Estado de cada intento, comprobando que la secuencia de eventos sea posible. {(ensayo, numero): dict}."""
    out, arrancados = {}, 0
    for e in eventos:
        donde = f"linea {e['n']}"
        if e['cupo'] == HISTORICO:
            need(e['evento'] == 'conciliacion' and e['motor_arrancado'] is True, f'{donde}: historico sin conciliar')
            arrancados += 1
            need(e['acumulado'] == arrancados, f'{donde}: arranque acumulado')
            continue
        k, x = (e['ensayo'], e['intento']), None
        if e['evento'] == 'reserva':
            need(e['cupo'] in LIMITES, f'{donde}: cupo desconocido')
            abiertos = [a for a, y in out.items() if y['estado'] == 'ABIERTO']
            need(not abiertos, f'{donde}: reserva con {abiertos} sin cerrar')
            need(e['intento'] == 1 + sum(a[0] == e['ensayo'] for a in out), f'{donde}: numero de intento')
            ultimo = next((y['estado'] for a, y in reversed(out.items()) if a[0] == e['ensayo']), None)
            need(ultimo != 'VALIDO' or e['cupo'] == 'puesta_en_marcha', f'{donde}: un episodio valido no se repite')
            need(e['cupo'] != 'reserva_tecnica' or ultimo in ('FALLO_EXTERNO', 'PENDIENTE'),
                 f'{donde}: la reserva tecnica solo reemplaza un fallo externo')
            comprobar_reemplazo(e, out.get((k[0], k[1]-1)), donde)
            if out:
                previa = next(reversed(out.values()))['reserva']
                if previa['expediente'] != e['expediente']:
                    cambio = e['detalle'].get('cambio') or {}
                    need(cambio.get('aceptado') is True and cambio.get('dictamen')
                         and cambio.get('origen') == previa['expediente'] and cambio.get('destino') == e['expediente']
                         and cambio.get('anterior') == previa['detalle'].get('versiones')
                         and cambio.get('corregida') == e['detalle'].get('versiones')
                         and cambio.get('clasificacion') in ('DEFECTO_LANZADOR','DEFECTO_EVALUADOR','DEFECTO_ADAPTADOR'),
                         f'{donde}: otro expediente sin dictamen acreditado')
            x = out[k] = dict(estado='ABIERTO', reserva=e, eventos=[], contenedor=None, motor=None, lectura=None)
        else:
            need(k in out, f'{donde}: evento sin reserva')
            x = out[k]
            hechos = [y['evento'] for y in x['eventos']]
            need(all(e[c] == x['reserva'][c] for c in ('campana', 'cupo')), f'{donde}: no es de su reserva')
            if e['evento'] == 'conciliacion':
                dictamen = e['detalle'].get('clasificacion')
                need(dictamen in CIERRAN + COMPLETAN, f'{donde}: conciliacion sin dictamen')
                need(x['estado'] in ('ABIERTO', 'NO_VALIDO', 'SIN_RESOLVER'), f'{donde}: el intento ya estaba cerrado')
                if dictamen == 'PENDIENTE':
                    need(e['motor_arrancado'] is False and not x['motor'] and 'inicio_motor' not in hechos
                         and not e['inicio'] and not any(y['inicio'] for y in x['eventos']),
                         f'{donde}: pendiente con el motor arrancado (B3_INICIO)')
                    d = e['detalle']
                    documentado = d.get('no_inicio') == 'DICTAMEN' and d.get('dictamen_sha256')
                    rechazo = (d.get('no_inicio') == 'RECHAZO_PREVIO' and d.get('recibo_sha256')
                               and not (x['contenedor'] or e['contenedor'] or 'contenedor' in hechos)
                               and all(y['detalle'].get('recibo_sha256') == d['recibo_sha256']
                                       for y in x['eventos'] if y['evento'] == 'terminacion'))
                    need(all(isinstance(v, str) and len(v) == 64 and set(v) <= set('0123456789abcdef')
                             for v in (d.get('evidencia_sha256'), documentado or (d.get('recibo_sha256') if rechazo else None))),
                         f'{donde}: B3_PRUEBA: sin evidencia positiva de no inicio')
                x['estado'] = dictamen if dictamen in CIERRAN else 'ABIERTO'
            else:
                need(x['estado'] == 'ABIERTO', f'{donde}: el intento ya estaba cerrado')
                previo = dict(contenedor='reserva', inicio_motor='contenedor', cierre='lectura').get(e['evento'])
                need(previo in (None, *hechos), f"{donde}: {e['evento']} sin {previo}")
                if e['evento'] == 'cierre':
                    need(e['lectura'] in LECTURAS and e['lectura'] == x['lectura'], f'{donde}: lectura del cierre')
                    x['estado'] = e['lectura']
        if e['motor_arrancado'] and not x['motor']:
            arrancados += 1
        x['motor'] = x['motor'] or e['motor_arrancado']
        x['contenedor'] = e['contenedor'] or x['contenedor']
        x['lectura'] = e['lectura'] or x['lectura']
        x['eventos'].append(e)
        need(e['acumulado'] == arrancados, f'{donde}: arranque acumulado')
    return out


def saldos(eventos):
    """Cupos libres. Toda reserva inmoviliza el suyo; solo lo devuelve una conciliacion que la declare pendiente."""
    usados = Counter(x['reserva']['cupo'] for x in intentos(eventos).values() if x['estado'] != 'PENDIENTE')
    libres = {c: n - usados[c] for c, n in LIMITES.items()}
    need(min(libres.values()) >= 0, f'saldo negativo {libres}')
    return libres


@contextlib.contextmanager
def propietario(ruta):
    """Un solo proceso lanza o escribe. El cerrojo muere con el proceso; la reserva queda en disco."""
    need(Path(ruta).is_file(), f'no existe {ruta}')
    with open(ruta, 'rb') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Roto('registro: hay otra orden en marcha; no se toco nada') from None
        yield


def ocupado(ruta):
    with open(ruta, 'rb') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


class Registro:
    """`prefijo`: los bytes del historico, sellados en el manifiesto. `expediente`: donde van los espejos nuevos."""

    def __init__(self, ruta, prefijo, expediente):
        self.ruta, self.prefijo, self.expediente = Path(ruta), prefijo, Path(expediente)

    def espejos(self):
        """{numero de linea: bytes} de todos los expedientes: cada uno guarda las lineas que escribio."""
        out = {}
        for p in self.expediente.parent.glob('*/espejo/[0-9]*.json'):
            need(int(p.stem) not in out, f'dos espejos de la linea {p.stem}')
            out[int(p.stem)] = p.read_bytes()
        return out

    def estado(self):
        """(eventos en disco, linea que quedo a medias o None). Rechaza cualquier otra diferencia con los espejos."""
        data = self.ruta.read_bytes()
        need(data.startswith(self.prefijo), 'el prefijo historico no es el sellado')
        corte = data.rfind(b'\n') + 1
        eventos, cola, espejos = leer(data[:corte]), data[corte:], self.espejos()
        base = len(leer(self.prefijo))
        propias = {e['n']: linea(e) for e in eventos[base:]}
        a_medias = espejos.pop(len(eventos) + 1, None)
        need(espejos == propias, 'no coincide con sus espejos: falta o sobra una linea')
        if a_medias is None:
            need(not cola, 'la ultima linea esta cortada')
        else:       # el apagon cayo entre el espejo y el registro
            need(a_medias.startswith(cola), 'la linea cortada no es la de su espejo')
            leer(data[:corte] + a_medias)
        saldos(eventos)
        return eventos, a_medias

    def leer(self):
        eventos, a_medias = self.estado()
        need(a_medias is None, 'una escritura quedo a medias: hay que conciliar')
        return eventos

    def _anadir(self, data, tamano):
        need(self.ruta.stat().st_size == tamano, 'otro proceso escribio en el registro')
        fd = os.open(self.ruta, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
        try:
            need(os.write(fd, data) == len(data), 'escritura incompleta')
            os.fsync(fd)
        finally:
            os.close(fd)

    def completar(self, linea=None):
        """Anade lo que falto de la linea a medias, tal como quedo en su espejo. `linea`: la unica que se admite completar."""
        _, a_medias = self.estado()
        need(linea in (None, a_medias), 'la linea a medias no es la comprobada')
        if a_medias is not None:
            data = self.ruta.read_bytes()
            self._anadir(a_medias[len(data) - data.rfind(b'\n') - 1:], len(data))
        return self.leer()

    def anotar(self, evento, reserva=None, **campos):
        """Un evento nuevo; `reserva`: la linea de su intento, de la que hereda la identidad. Exige ser el propietario."""
        need(ocupado(self.ruta), 'se escribe sin el cerrojo')
        eventos = self.leer()
        hereda = {k: reserva[k] for k in ('campana', 'ensayo', 'intento', 'autorizacion', 'cupo')} if reserva else {}
        e = dict(dict.fromkeys(CAMPOS), **hereda)
        e.update(campos, n=len(eventos) + 1, anterior=eventos[-1]['huella'] if eventos else CERO, utc=ahora(), evento=evento,
                 expediente=self.expediente.name, detalle=campos.get('detalle') or {})
        previo = intentos(eventos).get((e['ensayo'], e['intento'])) if reserva else None
        e['acumulado'] = eventos[-1]['acumulado'] + bool(e['motor_arrancado'] and not (previo and previo['motor']))
        e['huella'] = huella(e)
        saldos(leer(self.ruta.read_bytes() + linea(e)))        # formato, secuencia y cupos, antes de escribir nada
        if evento == 'reserva' and e['detalle'].get('tipo') in ('CONTINUAR', 'TANDA'):
            # Ultimo cotejo tras reconstruir la cadena y antes de escribir el espejo.
            ruta = self.expediente / 'autorizaciones' / (e['detalle'].get('documento') or '')
            need(ruta.is_file() and not ruta.is_symlink() and
                 hashlib.sha256(ruta.read_bytes()).hexdigest()==e['autorizacion'], 'orden sustituida antes de reservar')
        espejo = self.expediente / 'espejo'
        espejo.mkdir(mode=0o700, exist_ok=True)
        tamano = self.ruta.stat().st_size
        escribir(espejo / f"{e['n']:06d}.json", linea(e))
        self._anadir(linea(e), tamano)
        need(self.leer()[-1] == e, 'relectura')
        return e
