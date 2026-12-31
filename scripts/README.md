# Programas

Se lanzan desde la raíz. Ninguno simula. Con `--help` cada uno explica sus opciones.

| Programa | Para qué | Necesita | Red |
|---|---|---|---|
| `verificar.py` | Comprobarlo todo con un comando. `--procesos N`, `--json ../informe.json` | Nada más | No |
| `verify_snapshot.py` | Integridad de los archivos. `--actualizar` reescribe el manifiesto tras un cambio propio | — | No |
| `diagnostico.py` | Decir qué niveles de reproducción permite tu equipo. `--fuentes`, `--energyplus`. Con `--laboratorio`, qué falta en una copia de la evidencia privada | — | No |
| `transferencia.py` | Tabla de energía de 400 a 300 kg/s. `--sql` la recalcula desde los originales | — | No |
| `redibujar_figuras.py` | Figuras de carga y clima desde los agregados | NumPy, Matplotlib | No |
| `verificar_fuentes.py` | Comprobar los originales por huella. `--completo` falla si falta alguno; `--descargar` los obtiene de sus proveedores | — | Solo con `--descargar` |
| `generar_figuras.py` | Caracterización completa desde los originales. Script del 29/11/2026, sin cambios | Originales, NumPy, Matplotlib | No |
| `derivar_planta.py` | Planta exacta de los pilotos | Originales | No |
| `preparar_episodio.py` | Carpeta de entradas de un piloto o de un episodio del plan. Se detiene antes de ejecutar | Originales | No |
