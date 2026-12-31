#!/usr/bin/env python3
"""Verifica la integridad: cada archivo del repositorio esta una sola vez en SHA256SUMS.txt y conserva su huella.

Integridad no es validez cientifica: solo dice que los archivos son los publicados. Con --actualizar registra los archivos
actuales, para quien propone un cambio.
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'SHA256SUMS.txt'
# Lo que .gitignore deja fuera y aparece al trabajar
AJENOS = {'.git', '.venv', 'venv', '__pycache__', '.pytest_cache', '.idea', '.vscode', 'local', 'data/raw', 'vendor', 'sim',
          'resultados', 'resultados_regenerados', 'resultados_desde_fuentes'}


def presentes(root, d=None):
    for p in sorted((d or root).iterdir()):
        if p.name in AJENOS or p.relative_to(root).as_posix() in AJENOS:
            continue
        if p.is_dir():
            yield from presentes(root, p)
        elif p.name != MANIFEST:
            yield p.relative_to(root).as_posix()


def comprobar(root):
    """Lista de problemas; vacia si todo cuadra."""
    huellas, problemas = {}, []
    for line in (root / MANIFEST).read_text(encoding='utf-8').splitlines():
        digest, _, rel = line.partition('  ')
        if rel in huellas:
            problemas.append(f'repetido en el manifiesto: {rel}')
        huellas[rel] = digest
    for rel, digest in huellas.items():
        path = root / rel
        if not path.resolve().is_relative_to(root.resolve()) or not path.is_file():
            problemas.append(f'falta: {rel}')
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            problemas.append(f'alterado: {rel}')
    return problemas + [f'sin registrar: {rel}' for rel in presentes(root) if rel not in huellas]


def actualizar(root):
    """Reescribe el manifiesto con lo que hay ahora."""
    lineas = [f'{hashlib.sha256((root / rel).read_bytes()).hexdigest()}  {rel}\n' for rel in sorted(presentes(root))]
    (root / MANIFEST).write_bytes(''.join(lineas).encode())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--actualizar', action='store_true', help='reescribe SHA256SUMS.txt con los archivos actuales')
    if ap.parse_args().actualizar:
        actualizar(ROOT)
        print('Manifiesto reescrito. Revisa con git diff que solo esten tus cambios.')
    problemas = comprobar(ROOT)
    if problemas:
        raise SystemExit('INTEGRIDAD_FALLIDA\n' + '\n'.join(problemas))
    print(f'INTEGRIDAD_OK: {len(list(presentes(ROOT)))} archivos; no prueba la ejecución de simulaciones.')


if __name__ == '__main__':
    sys.exit(main())
