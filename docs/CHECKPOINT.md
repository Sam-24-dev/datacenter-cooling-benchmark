# Continuidad técnica — corte 29/11/2026

| Fase | Estado | Evidencia |
|---|---|---|
| F0 | PASS histórico | 14 comprobaciones de entorno |
| F1A | PASS histórico | 112 archivos versionados verificados; commit fijado |
| F1B | PASS histórico | 214 archivos extraídos; VERSION.txt 3.3.3 |
| F2A local y daemon | PASS histórico | Docker Engine 29.9.2; 16 CPU; 7,42 GiB; informe SHA-256 `70d85b082866bcab8d2459dacebf94c2ff48dced4ab296f139e661da3a87722e` |
| F2B | Preparada, sin ejecución confirmada | Script revisado y receta V2 |
| EnergyPlus 24 h | Pendiente | Sin registros de simulación verificados |
| RBC y Transformer–GRU | Pendiente | Sin entrenamiento ni evaluación completada |

Estos estados se basan en los registros de ejecución comunicados por el equipo, no en una nueva ejecución de la planta.

El paquete reproducible y los scripts operativos de F2A/F2B se conservan en el entorno del equipo; no forman parte del corte público. No se publican registros del equipo ni identificadores del motor.

Antes de F2B, verificar si Docker Desktop se actualizó y si el motor conserva la identidad y las capacidades esperadas. No cambiar globalmente Docker, no limpiar imágenes o volúmenes ajenos y no ejecutar procedimientos históricos a ciegas. La receta original V2 es Ubuntu 22.04/Python 3.10; el objetivo científico es EnergyPlus 23.1.0 con Sinergym modificado 3.3.3, cuya compatibilidad sigue pendiente de prueba.

Siguiente objetivo: construir el runtime mínimo bajo control, preparar EnergyPlus y comprobar 24 intervalos horarios reales en Singapur sin DRL. Luego identificar acciones y mediciones realmente disponibles, conectar Earth y extender el escenario a Guayaquil. No repetir adquisición ni extracción ya verificadas.


## Preparación del primer corte público

- F1A y F1B siguen aprobadas. F2A conserva la evidencia histórica: `F2A_LOCAL_PREFLIGHT_PASSED=true`, `F2A_PREFLIGHT_PASSED=true`, `ENGINE_ID_MATCH=true` y `F2A_EXIT_CODE=0`. El checkpoint registró cero contenedores activos; no se repitieron las comprobaciones.
- La entrega inicial incluye solamente la caracterización de entradas del 29/11/2026, con procedencia y [revisión de derechos](PUBLICACION.md). Quedan fuera los datos, el código y los modelos originales de terceros.
- El manifiesto público se rehace para el contenido versionado. El ZIP fuente y su manifiesto original permanecen intactos fuera del repositorio.
- F2B sigue pendiente. La próxima ejecución prevista es de 24 h en Singapur sin DRL; no hay resultados verificados de EnergyPlus, entrenamiento, desempeño comparativo ni ahorro.
