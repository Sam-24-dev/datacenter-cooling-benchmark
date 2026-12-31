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
| Medición de los seis pilotos | Parcialmente reproducible: exige evidencia del laboratorio | `tests/privadas` |
| Imagen y ejecución de un episodio | Documentado sin verificar | [infra](../infra/README.md#ejecutar-un-episodio) |
| Dataset, calibración, predictor y comparación | Pendiente | — |

## Nivel 1. Solo con este repositorio

Instala con los comandos del [README](../README.md#instalación-rápida). Las dos únicas dependencias directas son NumPy 2.3.5 y Matplotlib 3.10.8, que admiten Python 3.11 a 3.14. Los entornos comprobados están en [validación](VALIDACION.md).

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
2. Descarga y comprueba. Solo se guarda lo que tenga la huella esperada:

   ```bash
   python scripts/verificar_fuentes.py data/raw --descargar
   ```

   Sin `--descargar`, comprueba lo que ya tengas. Deben salir 8 `PASS`. `data/raw/` está fuera de Git.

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

Solo para quien tenga evidencia del laboratorio. `G7_LAB`, la única variable de entorno del proyecto, apunta a esta carpeta:

```text
<G7_LAB>/
  Earth_hourly.csv
  dimensionamiento/      corrida de dimensionamiento: effective.json, planta y salidas
  pilotos/C1 … T3/       ensayo.json, medicion.json, plant.epJSON, run/s/
  avisos/                opcional: archivos .err de otras corridas
  fuentes/               opcional: originales, para comparar la planta
```

```bash
G7_LAB=/ruta/a/la/evidencia python scripts/verificar.py
```

Abre los SQL en solo lectura y escribe en carpetas temporales.

## Nivel 3. Repetir una simulación

Está documentado en [infra](../infra/README.md#ejecutar-un-episodio), con el contenedor, los montajes y la lectura del resultado. **Nadie lo ha verificado fuera del laboratorio** y no se debe presentar como reproducido. Falta una imagen fijada y repetir un piloto en otra máquina.
