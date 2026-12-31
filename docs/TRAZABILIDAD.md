# Mapa de trazabilidad

Relaciona los nombres públicos con los identificadores internos del laboratorio. Solo hace falta para auditar el origen de un resultado.

| Trabajo | Identificador interno | Dónde se ve |
|---|---|---|
| Entorno, motor y API | F2B, F2C | [infra](../infra/README.md) |
| Primer piloto de 24 h en Singapur | F3 | [Validación](VALIDACION.md) |
| Puente con Sinergym y medición | F4 | [Validación](VALIDACION.md) |
| Autoridad de los cuatro controles | F5 | `results/2026-12-29/autoridad.csv` |
| Sincronización de la carga Earth | F6 | `results/2026-12-29/README.md`, apartado 5 |
| Límite provisional de 580 kg/s, retirado | F7B, cadena CRAH | `results/2026-12-29/README.md`, apartado 4 |
| Dimensionamiento corregido | F7B, R1 | `results/2026-12-29/dimensionamiento.csv` |
| Resolución temporal | F7B, series S (S1–S4) y T12 (S5–S6) | `results/2026-12-29/resolucion.csv` |
| Pilotos C1, C2 y C3 | F7C, candidato 4 | `results/2026-12-29/pilotos.csv` |
| Pilotos T1 y T2 | F8, candidato 4 | `results/2026-12-29/transferencia.csv` |
| Piloto T3 | F8, candidato 6 | `results/2026-12-29/transferencia.csv` |
| Dataset, evaluador y muestras | F9, candidato 5 | `src/` |

Los pilotos «R» y «R1» internos son corridas de referencia. **No** son las variantes R1–R6 del RBC.

## Código

[src/procedencia.json](../src/procedencia.json) da la huella original y la publicada de cada archivo. El candidato 5 solo cambió dos respecto del 4, `transferencia.py` y `evaluar_d.py`, para reconocer los avisos del motor en sus formas reales. Los demás son iguales en los dos.

Son propios de este repositorio, sin equivalente en el laboratorio: `scripts/`, `examples/`, `src/g7/rutas.py` y las pruebas que los comprueban.

## Documentos y registros

| Documento o registro interno | SHA-256 | Aquí |
|---|---|---|
| Protocolo de comparación v3.1 | `c323dd4024eb2df4b7fce50f5633349528b794f83d48575cd09c85b2f2d91d32` | [Edición pública](PROTOCOLO.md), con su tabla de correspondencia |
| Adenda 1, revisión B (propuesta, sin adoptar) | `920ff087ec40961cb2e0b10a40c5a09acf1335007d021b6b863ce83c4ac45e61` | [Resumen](PROTOCOLO.md#propuesta-pendiente-adenda-1-revisión-b) |
| Registro de 30 arranques | `be3f3d2290d41f00c8f1d2abc0353a3ae8d81b714a369661ac823be45bc1d7af` | No se publica |

Las huellas permiten comprobar, si se comparten, que son los mismos.
