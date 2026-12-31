# Resultados

Cada corte conserva su fecha y no se reescribe. Una corrección va en un corte nuevo.

| Corte | Contenido | Naturaleza |
|---|---|---|
| [29/11/2026](2026-11-29/README.md) | Carga Earth y climas: tablas, estadísticas y tres figuras | Descripción de las entradas. En ese momento no se había simulado |
| [29/12/2026](2026-12-29/README.md) | Seis pilotos, contraste de condensación, resolución, dimensionamiento y autoridad | Medido en EnergyPlus |

## Qué tipo de número es cada uno

| Tipo | Dónde | Qué permite decir |
|---|---|---|
| **Medido en simulación** | `results/2026-12-29/` | Cómo se comporta el modelo de EnergyPlus en esos ensayos |
| **Descriptivo** | `results/2026-11-29/` | Cómo son la carga y los climas |
| **Prueba de software** | `scripts/verificar.py` | Que el código hace lo especificado |
| **Sintético** | `examples/`, `tests/` | Nada sobre la planta. Solo ilustra la lógica |
| **Estimación del modelo rápido** | [Protocolo, apartado 10](../docs/PROTOCOLO.md#10-expectativa-previa) | Una expectativa previa. No es un resultado |
| **Previsto** | `src/plan/cobertura_prevista.txt` | Cobertura esperada del plan, sin medir |
| **Pendiente** | — | Dataset, calibración, predictor y comparación entre controladores |

Qué se puede inferir y qué no: [limitaciones](../docs/LIMITACIONES.md). Cómo rehacer cada tabla: [reproducir el artículo](../docs/REPRODUCIR_ARTICULO.md).
