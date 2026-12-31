# Guía de reproducción

**Ningún comando de esta guía arranca EnergyPlus.**

```mermaid
flowchart LR
    N0["Clonar<br/>e instalar"] --> N1["<b>Nivel 1</b><br/>solo este repositorio<br/><i>verificado</i>"]
    N1 --> N2["<b>Nivel 2</b><br/>con los originales<br/><i>verificado</i>"]
    N2 -.-> N3["<b>Nivel 3</b><br/>con el motor<br/><i>sin verificar</i>"]
    N3 -.-> N4["Dataset y<br/>comparación<br/><i>pendiente</i>"]
```

| Componente | Clasificación | Prueba o comando |
|---|---|---|
| Integridad de los archivos | Reproducible y verificado | `scripts/verify_snapshot.py` |
| Contraste de 400 a 300 kg/s | Reproducible y verificado, desde agregados | `scripts/transferencia.py`, `examples/08_energia_pilotos.py` |
| Figuras de carga y clima | Reproducible y verificado | `scripts/redibujar_figuras.py` |
| Plan del dataset y partición | Reproducible y verificado | `src/g7/plan_acciones.py` |
| RBC, supervisor, evaluador y muestras | Reproducible y verificado con datos sintéticos | `scripts/verificar.py`, `examples/` |
| Caracterización desde los originales | Reproducible con entradas externas, verificado | `scripts/generar_figuras.py` |
| Planta y entradas de los episodios | Reproducible con entradas externas, verificado | `scripts/derivar_planta.py`, `scripts/preparar_episodio.py` |
| Medición de los seis pilotos | Verificado con una copia de la evidencia del laboratorio, que no es pública | `tests/privadas` |
| Imagen y ejecución de un episodio | Documentado sin verificar | [infra](../infra/README.md#ejecutar-un-episodio) |
| Dataset, calibración, predictor y comparación | Pendiente | — |

## Nivel 1. Solo con este repositorio

Consigue la [copia correcta](EMPEZAR.md#elegir-la-copia-correcta) e [instala](EMPEZAR.md#instalar-y-comprobar). En esta guía `python` es el intérprete del entorno virtual: `& $py` en PowerShell y `"$py"` en Linux. Las dos únicas dependencias directas son NumPy 2.3.5 y Matplotlib 3.10.8, que admiten Python 3.11 a 3.14. Los entornos comprobados están en [validación](VALIDACION.md).

### Un solo comando

```bash
python scripts/verificar.py
```

Usa hasta 8 procesos. En un equipo modesto, añade `--procesos 2`. Para guardar el detalle, elige un archivo **fuera del repositorio**:

```bash
python scripts/verificar.py --json ../revision-01.json
```

Dentro se rechaza, porque un archivo nuevo haría fallar la siguiente comprobación de integridad. Tampoco sobrescribe un informe existente.

| Estado | Significado |
|---|---|
| `PASS` | Se ejecutó y cumple |
| `FAIL` | Se ejecutó y el resultado no es el exigido |
| `ERROR` | No terminó de ejecutarse |
| `NOT_RUN` | No se ejecutó, y se dice por qué. **No cuenta como superado** |

El código de salida es 0 si no hay `FAIL` ni `ERROR`.

| `NOT_RUN` esperado | Windows | Linux |
|---|---|---|
| Regresión con evidencia privada | Sí | Sí |
| Simulación física | Sí | Sí |
| Registro de arranques | Sí: usa cerrojos de Linux | No |
| Barrido exhaustivo de avisos | Sí: usa procesos de Linux | No |

### Paso a paso

| Comando | Resultado esperado |
|---|---|
| `python scripts/verify_snapshot.py` | `INTEGRIDAD_OK` y el número de archivos |
| `python scripts/transferencia.py` | Singapur −0.962 % y −0.765 %; Guayaquil −0.949 % y −0.762 % |
| `python scripts/redibujar_figuras.py --out resultados_regenerados` | Tres PNG con el mismo contenido. Los bytes pueden variar con las fuentes del sistema |
| `python src/g7/plan_acciones.py --generar ../plan_nuevo.json` | El mismo plan, salvo las versiones de Python y NumPy anotadas |
| `python examples/07_lazo_completo.py` | Lo que recoge `examples/esperado/07_lazo_completo.txt` |

Una sola prueba, desde `tests`:

```bash
python -B -m unittest -v test_rbc
```

### Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `alterado: …` | Un archivo cambió o se convirtieron los finales de línea | Clonar de nuevo. `.gitattributes` desactiva esa conversión |
| `sin registrar: …` | Hay un archivo tuyo en el árbol | Moverlo fuera o a `local/`, que Git ignora |
| `falta instalar: …` | Faltan las dependencias | Instalar `requirements.txt` con el Python del entorno |
| `ensurepip is not available` | Ubuntu separa el módulo `venv` | `sudo apt install python3-venv` |
| Falla una prueba | Puede ser un defecto real | No cambiar la prueba. Informar con la [plantilla](GUIA_REVISION.md#plantilla-de-comentario) |

### Qué demuestra y qué no

Las pruebas dicen que el código hace lo especificado con datos **sintéticos**. No son simulaciones. Las tablas de `results/` sí proceden de simulaciones, y en este nivel se comprueba su aritmética, no su origen.

## Nivel 2. Con los originales externos

1. Lee las [condiciones de cada fuente](../data/README.md#condiciones-de-uso). Descargarlas es decisión tuya.
2. Descarga y comprueba:

   ```bash
   python scripts/verificar_fuentes.py data/raw --descargar
   ```

   Debe acabar en `COMPLETO: 10 de 10 comprobados`, con código de salida 0. Con cualquier otro final faltan entradas para los pasos siguientes. Si ya tienes los archivos, usa `--completo` en lugar de `--descargar`. Qué significa cada código: [datos externos](../data/README.md#conseguirlos).

3. Rehaz la caracterización desde los datos horarios con el comando de [data/README.md](../data/README.md#rehacer-la-caracterización).

4. Deriva la planta de los pilotos:

   ```bash
   python scripts/derivar_planta.py data/raw ../dia66.epJSON --dia-inicial 66
   ```

5. Prepara la carpeta de un episodio, sin ejecutarlo:

   ```bash
   python scripts/preparar_episodio.py C1 data/raw ../episodio_C1
   ```

Los pasos 4 y 5 exigen que el resultado sea idéntico al del laboratorio y se detienen si no lo es. Qué cambia en la planta y por qué: [infra](../infra/README.md#cómo-se-deriva-la-planta).

### Si falta un original

| Situación | Qué hacer |
|---|---|
| El enlace ya no responde | Buscar la misma edición por su nombre y comprobar la huella. Otra edición no sirve para repetir los pilotos |
| La huella es otra | El proveedor lo actualizó. Se puede usar para un estudio propio, no para reproducir este |
| No aceptas sus condiciones | El nivel 1 no los necesita |

### Regresión con los pilotos

> **Esta parte necesita evidencia privada del laboratorio.** No se distribuye y no hace falta para nada de lo anterior. Sin ella, `verificar.py` la declara `NOT_RUN`. Aquí se documenta para quien la tenga y para que se sepa qué se comprobó.

Vuelve a leer y a medir los seis pilotos desde sus salidas originales. La carpeta se puede copiar a otro equipo y a cualquier ruta. `G7_LAB`, la única variable de entorno del proyecto, dice dónde está:

```text
<G7_LAB>/
  Earth_hourly.csv
  dimensionamiento/        carpeta run/ref de la corrida que fijó los tamaños
    effective.json, trajectory.json
    …/plant.epJSON, …/output/eplusout.sql, .err, .end
  pilotos/C1, C2, C3, T1, T2, T3/
    freeze.json            qué se congeló antes de ejecutar, con sus huellas
    ensayo.json, earth.json, plant.epJSON, runtime-lock.json, umbrales.json, signals.json
    control_c.py, estados.py, rbc.py, trayectoria.py
    *.epw, *.stat          solo en T1, T2 y T3
    S_run/                 receipt.json, outputs.json, payload.py, plan.json, inspect-after.json
    run/                   outputs.json, guard/, s/ con las salidas del motor
    medicion.json, lectura.json, validacion/
  referencias/<expediente>/   lo demás que anclan los pilotos, con sus subcarpetas
  avisos/                  opcional: archivos .err de otras corridas
  fuentes/                 opcional: los originales del nivel 2, para comparar la planta
```

Copia las carpetas **enteras**. La cadena de huellas incluye cada archivo de `run/`, y uno de más o de menos la rompe. Ocupa unos 80 MB.

**Qué va en `referencias/`.** Cada `freeze.json` ancla, con su ruta en el equipo de origen, entre 24 y 41 archivos anteriores. Son 45 distintos entre los seis pilotos. El evaluador usa esa ruta para saber qué archivo es, y lo busca en su lugar de esta carpeta:

| Archivo anclado | Dónde se busca |
|---|---|
| La traza Earth | `Earth_hourly.csv` |
| Salidas del dimensionamiento (`…/run/ref/…`) | `dimensionamiento/` |
| Recibo, salidas, medición y lectura de un piloto anterior | `pilotos/<piloto>/` |
| Los demás: 17 del expediente de dimensionamiento y 5 de la primera campaña de transferencia | `referencias/<expediente>/`, con el nombre original de la carpeta |

Entre los últimos está el recibo de un primer intento de T3. No es el del piloto T3, y por eso no se busca en `pilotos/`.

**Preparar y comprobar.** Copia o enlaza las carpetas y pregunta qué falta:

```bash
python scripts/diagnostico.py --laboratorio /ruta/a/la/evidencia
```

| Resultado por piloto | Significado | En el evaluador |
|---|---|---|
| `PASS` | Están la cadena y todas las anclas, y cada huella coincide | Control `cadena` superado |
| `FALTA` | La evidencia está ausente o incompleta. Dice cuántas anclas faltan y cuáles | `SIN_RESOLVER` |
| `DISTINTO`, «alterada» | Un archivo no conserva su huella, aunque se llame igual | `NO_VALIDO` |
| `DISTINTO`, «ambigua» | Dos anclas con huellas distintas apuntan al mismo lugar | `SIN_RESOLVER` |

De `medicion.json`, `lectura.json` y `validacion/` el diagnóstico solo mira que estén. Su contenido lo comprueba la regresión, que los recalcula.

Ningún caso se acepta por el nombre: siempre decide la huella. `freeze.json` no se modifica.

En el equipo de origen no hace falta `referencias/`: si un ancla no está en esta carpeta, se usa la original, con la misma huella exigida. El evaluador lo da por bueno, pero el diagnóstico lo marca como `FALTA`, porque esa copia no serviría en otro equipo. Un archivo alterado en la copia no se tapa con el original.

Con todo en `PASS`, lanza la verificación completa:

```bash
G7_LAB=/ruta/a/la/evidencia python scripts/verificar.py
```

En PowerShell, `$env:G7_LAB = 'C:\ruta\a\la evidencia'` antes del comando y `Remove-Item Env:G7_LAB` al acabar. Abre los SQL en solo lectura y escribe en carpetas temporales.

**Límites.** Demuestra que el código publicado mide lo mismo que midió el laboratorio. No repite ninguna simulación ni demuestra que los resultados físicos sean correctos.

## Nivel 3. Repetir una simulación

Está documentado en [infra](../infra/README.md#ejecutar-un-episodio), con el contenedor, los montajes y la lectura del resultado. **Nadie lo ha verificado fuera del laboratorio** y no se debe presentar como reproducido. Falta una imagen fijada y repetir un piloto en otra máquina.
