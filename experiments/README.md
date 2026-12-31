# Matriz de casos

| Caso | Controlador | Clima | Estado |
|---|---|---|---|
| SG-RBC | RBC calibrado | Singapur | Pendiente |
| SG-TGRU | Híbrido Transformer–GRU | Singapur | Pendiente |
| GYE-RBC | RBC calibrado | Guayaquil | Pendiente |
| GYE-TGRU | Híbrido Transformer–GRU | Guayaquil | Pendiente |

En cada clima se mantienen la planta, la carga, los periodos, los límites y la frecuencia de decisión. Cada comparación empareja dos episodios de 72 h con un prefijo común de 24 h. Hay 10 bloques por clima y dos ventanas por bloque: 80 episodios de prueba. El diseño completo está en la [metodología](../docs/METODOLOGIA.md).

## Campañas

| Campaña | Arranques | Estado |
|---|---:|---|
| Pilotos de puesta en marcha y transferencia | 30, con 27 completados | Hecha |
| Dataset, tanda 1 (división propuesta en la adenda) | 4 | Pendiente de autorización |
| Dataset, tanda 2 | 46 | Pendiente |
| Calibración del RBC | hasta 48 | Pendiente |
| Validación del híbrido | hasta 20 | Pendiente |
| Prueba | 80 | Cerrada hasta el sellado |

Los pilotos no son casos de esta matriz y no aportan datos a la comparación.
