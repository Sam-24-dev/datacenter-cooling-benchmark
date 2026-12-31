# Código científico

Código propio del Grupo 7, tomado del laboratorio en su estado del 30/12/2026. Solo usa la biblioteca estándar; NumPy hace falta únicamente para volver a generar el plan.

| Ruta | Contenido |
|---|---|
| `g7/` | Controladores, adaptador, evaluador, plan y muestras. Descripción por módulo en la [arquitectura](../docs/ARQUITECTURA.md) |
| `plan/` | Plan congelado del dataset, su huella y la cobertura prevista |
| `contrato/` | Variables que ve el controlador, su unidad y su disponibilidad, y parámetros de la torre |
| `mapa_particion.csv`, `mapa_particion.json` | Hora de origen y partición de cada hora del año |
| `procedencia.json` | Huella original y publicada de cada archivo portado y sus adaptaciones |

## Usar el RBC

```python
import json, sys
sys.path.insert(0, 'src/g7')
import rbc

umbrales = json.load(open('src/g7/umbrales.json', encoding='utf-8'))
control = rbc.RBC(umbrales, 'R1')      # R1 a R6
```

[examples/01_decision_rbc.py](../examples/01_decision_rbc.py) es el ejemplo completo. `tests/test_rbc.py` comprueba cada regla.

## Lo que no hace

- No simula. `control_c.py` y `payload_c.py` son la interfaz con EnergyPlus y solo funcionan dentro de un contenedor preparado como el de [infra](../infra/README.md).
- No incluye ningún modelo entrenado ni código del híbrido, que está pendiente.
- `registro.py` solo funciona en Linux.
- Leer un episodio con `evaluar_d.py` exige las salidas originales: [regresión con los pilotos](../docs/REPRODUCIBILIDAD.md#regresión-con-los-pilotos).
