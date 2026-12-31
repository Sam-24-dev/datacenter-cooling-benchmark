# Pruebas

```bash
python scripts/verificar.py
```

| Categoría | Archivos | Se ejecuta en |
|---|---|---|
| Unitaria portable | `test_rbc`, `test_supervisor`, `test_dominio`, `test_plan`, `test_muestras`, `test_repositorio`, `test_resultados` | Cualquier equipo |
| Unitaria portable, solo Linux | `test_registro` | Linux |
| Integración sintética | `test_adaptador`, `test_adaptador_dataset`, `test_evaluador`, `test_evaluador_dataset`, `test_transferencia` y sus variantes, `test_avisos` | Cualquier equipo |
| Reconstrucción y ejemplos | `test_reconstruccion`, `test_ejemplos` | Cualquier equipo |
| Traslado de la evidencia, con archivos inventados | `test_evidencia` | Cualquier equipo |
| Integración sintética, solo Linux | `test_transferencia_barrido`: 72.576 casos | Linux |
| Regresión con evidencia privada | `privadas/test_pilotos` | Solo con `G7_LAB` |
| Integración física | Ninguna en este repositorio | Laboratorio |

Las de integración sintética recorren el adaptador y el evaluador completos contra un motor simulado. **No prueban la física ni miden energía.**

## Datos sintéticos

`base_sintetica.py` escribe en una carpeta temporal una planta mínima, una carga, dos climas de relleno y una base SQLite con el formato de EnergyPlus. Todo es inventado y está rotulado así. `motor.py` imita las llamadas del motor. `comun.py` hace que las pruebas vean solo esos datos, aunque exista evidencia real en el equipo.

## Origen

La mayoría procede de la batería del laboratorio, en la versión del 30/12/2026. `test_reconstruccion`, `test_evidencia`, `test_ejemplos`, `test_repositorio` y `test_resultados` se escribieron para este repositorio. Las que dependían de evidencia real se separaron: las trasladables pasaron a `privadas/` y las de operación interna no se publican. Cambió de dónde sale el dato de entrada, no lo que se exige. Hay una excepción: el laboratorio regeneraba el plan con un Python fijo y pedía los mismos bytes. Aquí se piden los mismos bytes solo si coinciden las versiones de Python y NumPy; si no, el mismo contenido salvo esas dos versiones anotadas. El laboratorio tiene su propia batería, más amplia. Sus cifras no son las de este repositorio.

## Reglas

- No cambiar lo que exige una prueba para que pase.
- Un cambio de lógica empieza por una prueba que falle.
- Una prueba omitida es `NOT_RUN`, nunca `PASS`.
- Las pruebas no escriben fuera de carpetas temporales.
