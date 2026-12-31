# Validación

Este documento separa cuatro cosas: que los archivos estén íntegros, que el código haga lo especificado, que lo publicado equivalga a lo del laboratorio y que las simulaciones sean fiables.

## Corte del 31/12/2026

### Pruebas de este repositorio

Orden: `python scripts/verificar.py`, en copias limpias, en carpetas con espacios en el nombre, sin acceso al laboratorio ni variables de entorno. Entornos virtuales nuevos, con `pip install -r requirements.txt`: NumPy 2.3.5 y Matplotlib 3.10.8.

| Entorno | PASS | FAIL | ERROR | NOT_RUN |
|---|---:|---:|---:|---:|
| Windows 11, Python 3.11.9 | 305 | 0 | 0 | 4 |
| Windows 11, Python 3.14.0 | 305 | 0 | 0 | 4 |
| Ubuntu 24.04 en WSL, Python 3.12.3 | 320 | 0 | 0 | 2 |

- **No ejecutado en Windows:** registro de arranques y barrido (necesitan Linux), regresión privada y simulación.
- **No ejecutado en Linux:** regresión privada y simulación.
- En Windows con Python 3.11 y en Linux se ejecutó dos veces seguidas en la misma copia, con dos informes fuera del árbol: mismo resultado y repositorio íntegro después.
- Con la evidencia privada hay 26 pruebas más. Pasan en Windows y en Linux.
- Las cifras cuentan también la integridad, la tabla de energía y las figuras.
- No se ha probado en macOS, ni con Python 3.12 en Windows, ni con otras versiones de las dependencias.
- El flujo de GitHub Actions es una propuesta. **No se ha ejecutado en GitHub**, y no se puede lanzar a mano hasta que esté en `main`.

### Reconstrucción desde los originales

| Comprobación | Resultado |
|---|---|
| Descarga de los ocho originales y los dos ZIP desde sus proveedores | Las huellas coinciden, también dentro de los ZIP |
| Caracterización completa de carga y clima | Mismos valores publicados. La tabla climática, idéntica byte a byte |
| Planta de dimensionamiento, días 66–68 y días 129–131 | Idénticas byte a byte a las del laboratorio |
| Entradas de los seis pilotos | Planta, carga, señales y definición del ensayo idénticas. El código del control es posterior al que los ejecutó |
| Paquete de EnergyPlus | Su huella coincide con la publicada por el proyecto |

### Equivalencia con el laboratorio

Comprobada en solo lectura sobre los seis pilotos reales, en una copia de la evidencia situada en otra ruta. En Windows las rutas de origen no existen; en Linux se ocultaron durante la prueba.

- La medición recalculada con el código publicado coincide en todos los campos con la que guardó el laboratorio.
- Las cuatro energías del contraste de condensación, recalculadas desde los SQL, coinciden con la tabla publicada.
- Los seis pilotos se leen como `VALIDO`.
- Cada piloto se acredita como lo hacía el laboratorio: se recalcula, y los posteriores anclan sus archivos. La planta de dimensionamiento publicada y la que leyó el motor son el mismo JSON con otra sangría.
- El reconocimiento de avisos del motor da lo mismo que el código del laboratorio sobre 32 archivos de avisos reales: 6.186 bloques y 4.176 variantes alteradas, sin diferencias.

Quien tenga la evidencia puede repetirlo con `G7_LAB`: véase la [guía](REPRODUCIBILIDAD.md#regresión-con-los-pilotos).

### Coherencia de las mediciones de los primeros ensayos

| Ensayo | API–SQL | SQL–ESO | SQL–MTR |
|---|---|---|---|
| Piloto de 24 h en Singapur | No aplicaba | 504 de 504 | 120 de 120 |
| Integración con Sinergym | 192 de 192 | 840 de 840 | 121 de 121 |
| Autoridad de los controles | 960 de 960 | 5880 de 5880 | 605 de 605 |
| Sincronización de Earth | 192 de 192 | 1176 de 1176 | 121 de 121 |

Son valores coincidentes entre las salidas del mismo motor. Demuestran que se lee bien, no que el modelo represente una instalación real.

### Lo que no está validado

- La fiabilidad numérica para comparar estrategias sigue como `NUMERICALLY_INCONCLUSIVE`.
- La simulación no se ha repetido en otra máquina ni desde este repositorio.
- El adaptador ampliado para el dataset no ha corrido con el motor real.
- No hay validación frente a un centro de datos real.
- La torre trabaja fuera del dominio de su correlación.
- La base SQLite de EnergyPlus deja en falso sus marcas de finalización, aunque el motor terminó bien. El cierre se acredita con el código de salida y el resto de archivos.
- 18 formatos de detalle de convergencia no se reconocen: véase [limitaciones](LIMITACIONES.md#avisos-del-motor).

## Corte del 29/11/2026 (histórico)

- Procesamiento de los dos ZIP EPW originales mediante `generar_figuras.epw`: correcto; sus SHA-256, número de registros, estadísticas y medias mensuales coinciden con los resultados conservados.
- Reproducción de las tres figuras desde agregados mediante `redibujar_figuras.py`: correcta (tres PNG generados). Los bytes de las imágenes pueden variar por versiones de fuentes y bibliotecas.
- Consistencia del mínimo, media y máximo de Earth a partir de las tablas agregadas con el resumen: correcta dentro de la precisión de redondeo. No equivale a comprobar los 8.760 valores originales.
- Reejecución integral de Earth desde el archivo bruto: pendiente en ese corte; completada el 31/12/2026. La fuente fue consultada anteriormente por el conector GitHub; el archivo bruto no está incluido en esta base.
- Docker/EnergyPlus/Sinergym: no ejecutados durante esta preparación del repositorio. No se entrenó ningún modelo.
- La [revisión de publicación](PUBLICACION.md) registra las fuentes atribuidas y los archivos originales excluidos. La coincidencia de huellas no acredita que se hayan ejecutado simulaciones.

Entorno de comprobación del análisis: NumPy 2.3.5 y Matplotlib 3.10.8. El entorno científico Docker es independiente.
