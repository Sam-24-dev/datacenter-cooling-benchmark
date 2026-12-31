"""Comprueba, y si se pide descarga, los originales externos:

    python scripts/verificar_fuentes.py data/raw                 informa de lo que hay
    python scripts/verificar_fuentes.py data/raw --completo      exige que esten todos
    python scripts/verificar_fuentes.py data/raw --descargar     baja lo que falte y exige que esten todos

Compara cada archivo con data/fuentes_esperadas.csv y mira por dentro los ZIP, porque generar_figuras.py lee de ellos.
Codigo de salida: 0, bien; 1, algun archivo no es el esperado (FAIL); 3, faltan archivos y se exigian todos. Sin opciones, lo que
falta se informa y no es un error. La descarga solo guarda lo comprobado y no pisa nada. Los originales tienen sus propias
condiciones y no se pueden redistribuir desde aqui: leelas antes en data/README.md.
"""
import argparse
import csv
import hashlib
import http.client
import io
import sys
import urllib.parse
import urllib.request
import zipfile
import zlib
from pathlib import Path

TABLA = Path(__file__).resolve().parents[1] / 'data/fuentes_esperadas.csv'


def esperadas():
    with TABLA.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def huella(data):
    return hashlib.sha256(data).hexdigest()


def nombre_de(url):
    return urllib.parse.unquote(url.rsplit('/', 1)[1])


def paquetes():
    """{url: {archivo: huella}} de los originales que se distribuyen en un ZIP."""
    out = {}
    for e in esperadas():
        if (e.get('url') or '').endswith('.zip'):
            out.setdefault(e['url'], {})[e['archivo']] = e['sha256']
    return out


def abrir(data, dentro):
    """{archivo: bytes} del ZIP si trae todo lo esperado y ningun otro EPW: generar_figuras.py exige uno solo. Si no, None."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            contenido = {n: z.read(n) for n in dentro}
            epw = [n for n in z.namelist() if n.lower().endswith('.epw')]
    except (zipfile.BadZipFile, KeyError, EOFError, RuntimeError, NotImplementedError, zlib.error):
        return None
    return contenido if set(epw) <= set(dentro) and {n: huella(d) for n, d in contenido.items()} == dentro else None


def comprobar(carpeta):
    """[(estado, archivo, uso)] con estado PASS, FAIL o NOT_RUN: los originales sueltos y despues los ZIP.
    Un mismo nombre puede tener dos ediciones validas."""
    filas, zips = esperadas(), paquetes()
    validas, huellas, abiertos = {}, {}, {}
    for e in filas:
        validas.setdefault(e['archivo'], set()).add(e['sha256'])
    dentro_de = {nombre_de(url): dentro for url, dentro in zips.items()}
    for p in sorted(Path(carpeta).rglob('*')):
        if p.is_file() and p.name in validas:
            huellas.setdefault(p.name, set()).add(huella(p.read_bytes()))
        elif p.is_file() and p.name in dentro_de:
            abiertos.setdefault(p.name, []).append(abrir(p.read_bytes(), dentro_de[p.name]) is not None)

    def estado(e):
        halladas = huellas.get(e['archivo'], set())
        if e['sha256'] in halladas:
            return 'PASS'
        return 'FAIL' if halladas - validas[e['archivo']] else 'NOT_RUN'

    def estado_zip(nombre):
        return 'NOT_RUN' if nombre not in abiertos else 'PASS' if any(abiertos[nombre]) else 'FAIL'
    return [(estado(e), e['archivo'], e['uso']) for e in filas] + [
        (estado_zip(n), n, 'el ZIP del que lee generar_figuras.py') for n in dentro_de]


def guardar(destino, data):
    """Entero o nada, y nunca encima de un archivo que ya estaba."""
    if destino.exists():
        print(f'AVISO: {destino} ya existe y no es el esperado: no se sobrescribe. Muevelo y repite la descarga.')
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + '.parcial')
    parcial.write_bytes(data)
    parcial.replace(destino)


def descargar(carpeta):
    """Baja lo que falte a <carpeta>/<servidor>/. Solo guarda lo que ya se comprobo; un fallo no impide seguir con los demas."""
    filas, zips = esperadas(), paquetes()
    estados = [estado for estado, *_ in comprobar(carpeta)]
    sueltos = {(e['url'], e['archivo']): e for e, estado in zip(filas, estados) if estado != 'PASS'}
    faltan_zip = {url for url, estado in zip(zips, estados[len(filas):]) if estado != 'PASS'}
    for url in dict.fromkeys([u for u, _ in sueltos] + sorted(faltan_zip)):
        lugar = Path(carpeta) / (urllib.parse.urlsplit(url).netloc or 'local')
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read()
            if url in zips:
                contenido = abrir(data, zips[url])
            else:
                contenido = {n: data for u, n in sueltos if u == url and huella(data) == sueltos[u, n]['sha256']} or None
            if contenido is None:
                que = nombre_de(url)
                print(f'AVISO: {que} ya no es la edicion esperada en {url}, o llego incompleto. No se guarda.')
                continue
            if url in faltan_zip:
                guardar(lugar / nombre_de(url), data)
            for n, d in contenido.items():
                if (url, n) in sueltos:
                    guardar(lugar / n, d)
        except (OSError, http.client.HTTPException) as exc:      # sin red, corte a medias o disco
            print(f'AVISO: no se pudo obtener {url}: {type(exc).__name__}: {exc}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('carpeta', type=Path)
    ap.add_argument('--descargar', action='store_true', help='baja de su origen lo que falte; exige que quede todo')
    ap.add_argument('--completo', action='store_true', help='falla si falta algun original')
    a = ap.parse_args()
    if a.descargar:
        a.carpeta.mkdir(parents=True, exist_ok=True)
        descargar(a.carpeta)
    if not a.carpeta.is_dir():
        ap.error(f'no existe la carpeta {a.carpeta}')
    filas = comprobar(a.carpeta)
    for estado, archivo, uso in filas:
        print(f'{estado:8} {archivo}  ({uso})')
    n = {e: sum(f[0] == e for f in filas) for e in ('PASS', 'FAIL', 'NOT_RUN')}
    completo = n['PASS'] == len(filas)
    print(f"\n{'COMPLETO' if completo else 'INCOMPLETO'}: {n['PASS']} de {len(filas)} comprobados"
          + ('' if completo else f". {n['FAIL']} no son los esperados y {n['NOT_RUN']} no estan"))
    return 1 if n['FAIL'] else 3 if n['NOT_RUN'] and (a.completo or a.descargar) else 0


if __name__ == '__main__':
    sys.exit(main())
