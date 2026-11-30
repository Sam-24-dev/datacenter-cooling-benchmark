#!/usr/bin/env python3
"""Verifica la integridad de los archivos de evidencia de este corte."""
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    manifest=ROOT/'SHA256SUMS.txt'
    count=0
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest, rel=line.split('  ',1)
        path=ROOT/rel
        if not path.resolve().is_relative_to(ROOT.resolve()) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise SystemExit(f'INTEGRIDAD_FALLIDA: {rel}')
        count+=1
    print(f'INTEGRIDAD_OK: {count} archivos; no prueba la ejecución de simulaciones.')

if __name__=='__main__':
    main()
