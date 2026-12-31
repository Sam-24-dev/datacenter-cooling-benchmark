"""Comprueba, y si se pide descarga, los originales externos:

    python scripts/verificar_fuentes.py data/raw
    python scripts/verificar_fuentes.py data/raw --descargar

Compara cada archivo con data/fuentes_esperadas.csv. Un archivo ausente se informa y no es un error. Con --descargar baja de su
origen publico lo que falte, sin pisar nada. Los originales tienen sus propias condiciones y no se pueden redistribuir desde aqui:
leelas antes en data/README.md.
"""
import argparse
import csv
import hashlib
import io
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

TABLA = Path(__file__).resolve().parents[1] / 'data/fuentes_esperadas.csv'


def esperadas():
    with TABLA.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def comprobar(carpeta):
    """[(estado, archivo, uso)] con estado PASS, FAIL o NOT_RUN. Un mismo nombre puede tener dos ediciones validas."""
    filas = esperadas()
    validas, huellas = {}, {}
    for e in filas:
        validas.setdefault(e['archivo'], set()).add(e['sha256'])
    for p in sorted(Path(carpeta).rglob('*')):
        if p.is_file() and p.name in validas:
            huellas.setdefault(p.name, set()).add(hashlib.sha256(p.read_bytes()).hexdigest())

    def estado(e):
        halladas = huellas.get(e['archivo'], set())
        if e['sha256'] in halladas:
            return 'PASS'
        return 'FAIL' if halladas - validas[e['archivo']] else 'NOT_RUN'
    return [(estado(e), e['archivo'], e['uso']) for e in filas]


def descargar(carpeta):
    """Baja los que faltan a <carpeta>/<servidor>/. Solo guarda un archivo si su huella es la esperada."""
    for e, (estado, *_) in zip(esperadas(), comprobar(carpeta)):
        if estado == 'PASS':
            continue
        with urllib.request.urlopen(e['url'], timeout=60) as r:
            data = r.read()
        lugar = Path(carpeta) / (urllib.parse.urlsplit(e['url']).netloc or 'local')
        lugar.mkdir(parents=True, exist_ok=True)
        if e['url'].endswith('.zip'):       # el ZIP tambien hace falta: de el lee generar_figuras.py
            paquete = lugar / urllib.parse.unquote(e['url'].rsplit('/', 1)[1])
            if not paquete.exists():
                paquete.write_bytes(data)
            data = zipfile.ZipFile(io.BytesIO(data)).read(e['archivo'])
        if hashlib.sha256(data).hexdigest() != e['sha256']:
            print(f"AVISO: {e['archivo']} ya no es la edicion esperada en {e['url']}. No se guarda.")
            continue
        with (lugar / e['archivo']).open('xb') as f:
            f.write(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('carpeta', type=Path)
    ap.add_argument('--descargar', action='store_true', help='baja de su origen lo que falte')
    a = ap.parse_args()
    if a.descargar:
        a.carpeta.mkdir(parents=True, exist_ok=True)
        descargar(a.carpeta)
    if not a.carpeta.is_dir():
        ap.error(f'no existe la carpeta {a.carpeta}')
    filas = comprobar(a.carpeta)
    for estado, archivo, uso in filas:
        print(f'{estado:8} {archivo}  ({uso})')
    return any(estado == 'FAIL' for estado, *_ in filas)


if __name__ == '__main__':
    sys.exit(main())
