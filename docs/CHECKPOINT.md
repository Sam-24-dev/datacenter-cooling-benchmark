# Estado del proyecto

## Corte del 31/12/2026

| Trabajo | Estado | Límite |
|---|---|---|
| Entorno con EnergyPlus 23.1.0 | Funciona | Solo en el laboratorio |
| Medición por la API | Comprobada contra SQL, ESO y MTR | En los pilotos ejecutados |
| Autoridad de los cuatro controles | Confirmada | La temperatura de suministro responde solo en parte |
| Carga Earth sincronizada | Comprobada | El primer ensayo quedó sin cierre formal por un fallo del recibo, ya corregido |
| Dimensionamiento | Corregido | El límite provisional de 580 kg/s se retiró |
| Resolución temporal | 4 pasos por hora | No demuestra convergencia |
| Transferencia a Guayaquil | Terminada | 300 kg/s aceptado solo dentro del simulador |
| RBC, supervisor y evaluador | Programados y probados | RBC sin calibrar |
| Generador del dataset y muestras | Programados y probados con datos sintéticos | El adaptador ampliado no ha corrido con el motor real |
| Revisión del código del dataset | Revisión técnica asistida por IA favorable | **Falta la revisión humana formal** |
| Protocolo v3.1 | Adoptado según declaración del responsable | **Falta el acta escrita** |
| Adenda 1, revisión B | Revisión técnica favorable | **Falta decidir su adopción** |
| Dataset | 0 de 50 episodios | Dos tandas pendientes: 4 y 46 |
| Transformer–GRU | Diseñado | Sin programar, entrenar ni evaluar |
| Comparación RBC–híbrido | Pendiente | Sin resultados |

El registro del laboratorio cuenta **30 arranques del motor y 27 completados**, incluidos los de diagnóstico. La fiabilidad numérica para comparar estrategias sigue como `NUMERICALLY_INCONCLUSIVE`.

### Pendiente, en orden

1. Revisar el código del dataset por parte de una persona y dejar por escrito la adopción del protocolo.
2. Decidir la adenda que divide el dataset en dos tandas.
3. Autorizar y ejecutar la tanda 1 (4 episodios), evaluarla y auditarla.
4. Ejecutar la tanda 2 (46 episodios) y cerrar el dataset.
5. Calibrar el RBC y elegir una variante.
6. Fijar la arquitectura del predictor, entrenarlo, elegir en validación y sellarlo todo.
7. Abrir la prueba, analizar y escribir el artículo.

Cada campaña necesita autorización propia. Ningún paso es automático.

### Cómo continuar

| Quieres trabajar en… | Se puede hoy | Punto de partida |
|---|---|---|
| Revisar código o metodología | Sí | [Guía para revisores](GUIA_REVISION.md) |
| Entender el tratamiento de los datos | Sí, con datos sintéticos | [Datos](DATOS.md), `examples/05_muestras.py` |
| Programar el predictor | Sí, contra muestras sintéticas. Sin entrenar con ventanas de validación o prueba | [Metodología, apartado 4](METODOLOGIA.md#4-controlador-híbrido) |
| Construir la imagen de simulación | Sí, sin arrancar el motor | [infra](../infra/README.md) |
| Generar episodios | No: falta autorización | — |

## Corte del 29/11/2026 (histórico)

Al cierre de ese corte solo estaba hecha la caracterización de la carga y los climas. No se había ejecutado EnergyPlus. Esa afirmación describe aquel momento, no el actual. Los [resultados de ese corte](../results/2026-11-29/README.md) se conservan sin cambios.
