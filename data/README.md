# Datos externos

Ningún dato original está en el repositorio. Aquí se dice qué son, dónde conseguirlos, cómo comprobarlos y qué condiciones tienen.

## Conseguirlos

```bash
python scripts/verificar_fuentes.py data/raw --descargar
```

Lee antes las [condiciones](#condiciones-de-uso). `data/raw/` está fuera de Git; sirve cualquier otra carpeta.

Se comprueban diez elementos: los ocho archivos y los dos ZIP climáticos, porque `generar_figuras.py` lee dentro de ellos. De un ZIP se comprueba lo que contiene: los archivos esperados y un solo EPW.

Si hay varias copias de un ZIP o de `Earth_hourly.csv`, deben valer **todas**, porque a `generar_figuras.py` se le indica la ruta y podría recibir cualquiera. Dos copias iguales no molestan. Mueve fuera de la carpeta la que no valga. En los demás archivos basta una copia buena: los programas la eligen por su huella.

| Orden | Para qué | Código de salida |
|---|---|---|
| `verificar_fuentes.py CARPETA` | **Informar** de lo que hay. Lo que falta no es un error | 0, o 1 si algo no es lo esperado |
| `verificar_fuentes.py CARPETA --completo` | **Exigir** que esté todo antes de trabajar | 0 solo si está todo; 3 si falta algo; 1 si algo no es lo esperado |
| `verificar_fuentes.py CARPETA --descargar` | Bajar lo que falte y exigir que quede todo | Los mismos que `--completo` |

| Resultado | Significado |
|---|---|
| `PASS` | Es el mismo contenido |
| `FAIL` | Hay un archivo con ese nombre, pero es otra versión o está dañado. La línea dice cuál |
| `NOT_RUN` | No está |

La última línea dice `COMPLETO` o `INCOMPLETO`. La descarga comprueba cada archivo **antes** de guardarlo, no deja archivos a medias con su nombre definitivo y no sobrescribe los tuyos: si uno estorba, lo dice. Tras un corte, vuelve a lanzarla.

Comprobado el 31/12/2026: los diez se descargan y coinciden.

## Qué son

| Archivo | Para qué | Origen |
|---|---|---|
| `Earth_hourly.csv` | Carga: 8.760 valores horarios de utilización | [Repositorio de Xiao–You](https://github.com/PEESEgroup/AI-Data-Center-Analysis/blob/9ae176ba43835fe033defd7a43fe79c3aa79c9f2/Data/AI%20Trace%20Data/Earth_hourly.csv) |
| `Baseline_DC.epJSON` | Planta de referencia, sin modificar | Mismo repositorio y commit |
| Singapur–Changi 486980: `.epw`, `.stat`, `.ddy` | Clima, estadísticas y días de diseño de los pilotos | Mismo repositorio y commit |
| Singapur–Changi 486980: `.epw` del proveedor | Caracterización del 29/11/2026 | [Climate.OneBuilding](https://climate.onebuilding.org/WMO_Region_5_Southwest_Pacific/SGP_Singapore/index.html) |
| Guayaquil–Olmedo 842030: `.epw`, `.stat` | Clima y estadísticas | [Climate.OneBuilding](https://climate.onebuilding.org/WMO_Region_3_South_America/ECU_Ecuador/index.html) |

- Todos los climas son TMYx 2009–2023. No los sustituyas por otro periodo.
- El commit de Xiao–You es `9ae176ba43835fe033defd7a43fe79c3aa79c9f2`.
- Las huellas y los enlaces exactos están en [fuentes_esperadas.csv](fuentes_esperadas.csv). [sources.json](sources.json) conserva el registro del 29/11/2026.

**Dos ediciones del clima de Singapur.** El EPW que distribuye Xiao–You y el del proveedor se llaman igual y tienen huellas distintas. Cambia la cabecera; los datos meteorológicos son los mismos. Los pilotos usan el primero (`9e756a97…`) y la caracterización, el segundo (`7db0f298…`). Por eso la descarga los guarda en subcarpetas por servidor.

## Condiciones de uso

Revisadas el 31/12/2026. No sustituyen un consejo legal.

| Fuente | Lo que se encontró | Consecuencia |
|---|---|---|
| Planta, traza y archivos climáticos de Xiao–You | El repositorio no tiene licencia. Su README pide citar el trabajo | No se redistribuyen. Cada usuario los obtiene del original |
| Climate.OneBuilding | Descarga pública y forma de citar. No se encontró una licencia explícita de redistribución | No se redistribuyen. Se citan |
| EnergyPlus | Licencia propia, de tipo BSD con una condición sobre el nombre | No se incluye. [Aviso](../THIRD_PARTY_NOTICES.md) |

Cita climática que pide el proveedor: Lawrie, Linda K. y Drury B. Crawley (2026), [*Development of Global Typical Meteorological Years (TMYx)*](https://climate.onebuilding.org/).

El repositorio sí contiene agregados propios —73 bloques de 120 h y medias mensuales—, que no permiten recuperar los datos horarios.

## Rehacer la caracterización

Con lo que deja la descarga en `data/raw/`, en una sola línea:

```bash
python scripts/generar_figuras.py --earth data/raw/raw.githubusercontent.com/Earth_hourly.csv --singapur data/raw/climate.onebuilding.org/SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023.zip --guayaquil data/raw/climate.onebuilding.org/ECU_GY_Guayaquil-Olmedo.Intl.AP.842030_TMYx.2009-2023.zip --out resultados_desde_fuentes
```

- Debe reproducir las tablas y figuras de [results/2026-11-29](../results/2026-11-29/README.md). Se comprobó el 31/12/2026: mismos valores.
- No uses `python -O`: el script comprueba con `assert`.
- Los valores de Earth no se normalizan de nuevo ni se quitan los bloques repetidos.

## Identificadores Git del original

Para quien clone el repositorio de Xiao–You, estos son los objetos en ese commit (`git rev-parse "HEAD:<ruta>"`):

| Ruta | Blob Git |
| --- | --- |
| `Data/buildings/Baseline_DC.epJSON` | `058aa4b28ae4af54162e04eaa1f2166df8930f5d` |
| `Code/DRL_evaluate.py` | `861779e63009d0b718d491128f3fa6600ff612f0` |
| `Code/DRL_training.py` | `aa86a857ef945761b560aaabfc4fc3c6d411fd08` |

El código de aprendizaje por refuerzo de ese repositorio no se usa aquí.
