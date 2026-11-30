# Validación de esta base local

- Procesamiento de los dos ZIP EPW originales mediante `generar_figuras.epw`: correcto; sus SHA-256, número de registros, estadísticas y medias mensuales coinciden con los resultados conservados.
- Reproducción de las tres figuras desde agregados mediante `redibujar_figuras.py`: correcta (tres PNG generados). Los bytes de las imágenes pueden variar por versiones de fuentes y bibliotecas.
- Consistencia del mínimo, media y máximo de Earth a partir de las tablas agregadas con el resumen: correcta dentro de la precisión de redondeo. No equivale a comprobar los 8.760 valores originales.
- Reejecución integral de Earth desde el archivo bruto: pendiente. La fuente fue consultada anteriormente por el conector GitHub; el archivo bruto no está incluido en esta base.
- Docker/EnergyPlus/Sinergym: no ejecutados durante esta preparación del repositorio. No se entrenó ningún modelo.
- La [revisión de publicación](PUBLICACION.md) registra las fuentes atribuidas y los archivos originales excluidos. La coincidencia de huellas no acredita que se hayan ejecutado simulaciones.

Entorno de comprobación del análisis: NumPy 2.3.5 y Matplotlib 3.10.8. El entorno científico Docker es independiente.
