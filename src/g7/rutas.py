"""Evidencia externa opcional (niveles 2 y 3 de docs/REPRODUCIBILIDAD.md). Aqui solo se nombran rutas: no se lee nada al importar.

G7_LAB apunta a la carpeta con esa evidencia; si no existe la variable, se usa local/laboratorio, que Git ignora.
Ninguna prueba publica la necesita.
"""
import os
from pathlib import Path

LAB = Path(os.environ.get('G7_LAB') or Path(__file__).resolve().parents[2] / 'local/laboratorio')
CSV = LAB / 'Earth_hourly.csv'              # carga horaria original
RUN_R1 = LAB / 'dimensionamiento'           # corrida de dimensionamiento: effective.json y sus salidas
PREVIA = LAB / 'pilotos'                    # C1, C2, C3, T1, T2 y T3
# LAB / 'referencias': lo demas que anclan los pilotos, con el nombre de su expediente (evaluar_c.ubicar)
C1 = PREVIA / 'C1'                          # 400 kg/s en Singapur, referencia de su clima
