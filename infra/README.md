# Entorno de simulación

Cómo es el entorno que ejecutó los pilotos, cómo rehacer sus entradas y qué falta para repetir una simulación.

> **Nada de esta carpeta se ejecuta solo.** Preparar el entorno no autoriza a simular. Cada campaña del grupo necesita su propia autorización escrita. Quien trabaje por su cuenta usa sus propios recursos y sus resultados no son los del grupo.

## Qué se puede rehacer

| Pieza | Estado | Cómo |
|---|---|---|
| Archivos originales | Verificado | `python scripts/verificar_fuentes.py data/raw --descargar`. Falla si no quedan todos |
| Planta de dimensionamiento y de los pilotos | Verificado: idénticas byte a byte a las del laboratorio | `python scripts/derivar_planta.py` |
| Carpeta de entradas de un episodio | Verificado: planta, carga, señales y ensayo idénticos en los seis pilotos | `python scripts/preparar_episodio.py` |
| Paquete de EnergyPlus | Huella comprobada con la publicada por el proyecto | Descarga oficial |
| Imagen del contenedor | **Parcial.** Hay receta, pero no la imagen original ni la lista cerrada de paquetes | [Dockerfile.runtime](Dockerfile.runtime) |
| Ejecución de un episodio | **Documentada, sin verificar** fuera del laboratorio | [Más abajo](#ejecutar-un-episodio) |
| Lectura de un episodio | Verificada con los seis pilotos | `src/g7/evaluar_c.py`, `evaluar_d.py` |

El diagnóstico dice qué tienes y qué te falta. No abre procesos ni usa la red:

```bash
python scripts/diagnostico.py --fuentes data/raw --energyplus /ruta/a/EnergyPlus
```

## Entradas externas

Cada usuario las consigue por su cuenta. Las huellas, los enlaces y las condiciones de los datos están en [data/README.md](../data/README.md).

| Programa | Versión | Dónde | SHA-256 |
|---|---|---|---|
| EnergyPlus, paquete para Ubuntu 22.04 x86_64 | 23.1.0, compilación `87ed9199d4` | [Versión oficial](https://github.com/NREL/EnergyPlus/releases/tag/v23.1.0): `EnergyPlus-23.1.0-87ed9199d4-Linux-Ubuntu22.04-x86_64.tar.gz` | `b8ad78829dc8e6999a7e1b3f805b2bd93631b4a523aeaa5c0c6ac89527773097` |
| Biblioteca `libenergyplusapi.so.23.1.0` | La del paquete | — | `a8d673fc2a20f1aee9151556255639f9b68c1dc489d954e6d74bfff045c1bc40` |
| Python | 3.10.12, exacto | Ubuntu 22.04 | — |

EnergyPlus tiene licencia propia: véase el [aviso de terceros](../THIRD_PARTY_NOTICES.md). Este repositorio no lo incluye. Si falta o su huella es otra, no sigas: otra compilación puede dar otros números.

> **Corrección.** Una versión de trabajo anterior de este documento daba como huella del paquete la de un recibo interno (`0b4cf3e1…`). La correcta es la de la tabla, que coincide con el `sha256sums.txt` de la versión oficial.

## Cómo se deriva la planta

[`scripts/derivar_planta.py`](../scripts/derivar_planta.py) parte de `Baseline_DC.epJSON`, el modelo de Xiao–You. Aplica diez cambios, uno por función. No se modifican los equipos, las curvas ni la geometría.

| Función | Qué cambia | Por qué |
|---|---|---|
| `carga_reproducible` | El programa que generaba una utilización aleatoria copia ahora la que fija el adaptador | Sin esto no se puede aplicar la carga Earth ni repetir un ensayo |
| `consignas_activas` | Se activan los programas de consignas y de batería | Existían en el modelo, pero nadie los llamaba |
| `viento_local` | Viento medio de 2,1 m/s en tres aerogeneradores | Es la media anual del STAT de Singapur. No entra en la energía de refrigeración |
| `detalle_ems` | Traza completa de los programas internos | Auditoría |
| `medidor_repetido` | Se quita un medidor eléctrico duplicado | El adaptador ya lo pide |
| `senales` | Las salidas son las de `signals.json`, más siete de diagnóstico | Medir lo que hace falta y nada más |
| `dia_de_dimensionamiento` | Un día de 2025 | Corrida para dimensionar |
| `carga_de_diseno` | `ITE_Set` pasa de 0,45 a 1 | Dimensionar con la carga completa, el valor que usa el modelo de evaluación de Xiao–You. Véase la nota |
| `singapur` | Ubicación y días de diseño de Singapur, tomados del DDY | El modelo original está situado en Sídney |
| `avisos_detallados` | El motor escribe el detalle de cada aviso | El evaluador los clasifica |

**Nota sobre la carga de diseño.** 0,45 es el valor del archivo de partida, donde la carga la fijaba el programa aleatorio que `carga_reproducible` sustituye. No es el valor con el que se dimensionó la planta que los resultados llaman `antes`: aquella llevaba 0,3577, la primera hora de Earth. Los cuatro valores que intervienen están en los [resultados](../results/2026-12-29/README.md#4-dimensionamiento).

Para cada episodio, `episodio` cambia además los pasos por hora (de 1 a 4) y los días. En Guayaquil la planta es la misma y cambian solo EPW y STAT.

```bash
python scripts/derivar_planta.py data/raw ../dimensionamiento.epJSON
python scripts/derivar_planta.py data/raw ../dia66.epJSON --dia-inicial 66 --dias 3 --pasos 4
```

| Planta | SHA-256 |
|---|---|
| Dimensionamiento | `4cafb584e76b3ab13a4b74d15d87cac6ccf6d28bba89f5700e5385a3d6864fee` |
| Días 66–68: C1, T1, T2 y T3 | `1eb97129f0b3ac0f2bf95554cbca09ea96eeedbe20b93d74c1dcbac4b11c8f8a` |
| Días 129–131: C2 y C3 | `fcf800b62317c2bc1ff8abd9d78efb5bd3b318c1a3a98af9100c7a2286a4eac7` |

La planta de dimensionamiento tiene una segunda huella en la evidencia del laboratorio, `88ca16093412ea8a73bdeccca7f67ec714f50ac776b5be00877bfcf868751b8e`. Es el mismo JSON escrito con cuatro espacios de sangría en vez de dos: la copia que leyó el motor. Se obtiene de la primera sin tocar la evidencia:

```bash
python -c "import hashlib, json; print(hashlib.sha256(json.dumps(json.load(open('../dimensionamiento.epJSON')), indent=4).encode()).hexdigest())"
```

El programa rechaza originales con otra huella y falla si una planta conocida no sale idéntica. La planta derivada contiene material de terceros: no la publiques.

## Preparar un episodio

```bash
python scripts/preparar_episodio.py C1 data/raw ../episodio_C1
```

Crea una carpeta nueva, fuera del repositorio, con 13 archivos: código, umbrales, señales, planta, clima, carga, definición del ensayo y `runtime-lock.json` con sus huellas. Acepta los seis pilotos y los episodios del plan, como `D001_SGP`.

**Diferencia conocida.** Las entradas físicas son idénticas a las que usaron los pilotos. El código del control es posterior: se amplió para el dataset. No se publica la versión exacta con la que corrió cada piloto. Al releer sus salidas, el código actual da las mismas mediciones.

## El entorno del laboratorio

- Docker Engine 29.9.2 sobre WSL 2.
- Imagen local de Ubuntu 22.04 linux/amd64, `sha256:490213595fa37a14a2a29912e50f4ac94a35c8924f6713f03756546c55d59a5b`. No está publicada.
- 4 CPU, 4 GiB de memoria, 256 procesos, sin red, raíz en solo lectura y sin privilegios.
- El control solo usa la biblioteca estándar y `pyenergyplus`. Sinergym 3.3.3 modificado intervino únicamente en la primera integración.

`Dockerfile.runtime` y `requirements-probe.in` son la receta preliminar del 29/11/2026, sin cambios. La segunda lista solo hacía falta para Sinergym. Reconstruir hoy la imagen puede dar otras versiones de los paquetes del sistema.

## Ejecutar un episodio

> **Documentado, sin verificar.** Es la forma en que se lanzaron los pilotos, escrita para que se entienda y se pueda adaptar. Nadie la ha ejecutado desde este repositorio. No la uses para una campaña del grupo sin autorización.

Hacen falta tres carpetas propias:

| Carpeta | Contenido | Destino en el contenedor |
|---|---|---|
| `$ENTRADAS` | La que crea `preparar_episodio.py` | `/lab/input/…`, cada archivo en solo lectura |
| `$MOTOR` | EnergyPlus 23.1.0 descomprimido | `/lab/engine`, solo lectura |
| `$ENTORNO` | Entorno virtual de Python 3.10.12, sin paquetes | `/lab/venvs/probe`, solo lectura |
| `$SALIDA` | Carpeta vacía del usuario 1000 | `/lab/work` |

```bash
montajes=()
for f in "$ENTRADAS"/*; do
  montajes+=(--mount "type=bind,src=$f,dst=/lab/input/$(basename "$f"),readonly")
done

docker create --pull never --platform linux/amd64 --user 1000:1000 \
  --cpus 4 --memory 4g --memory-swap 4g --pids-limit 256 \
  --read-only --network none --cap-drop ALL --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,nosuid,nodev,size=1536m,mode=1777 --env HOME=/tmp \
  --mount "type=bind,src=$MOTOR,dst=/lab/engine,readonly" \
  --mount "type=bind,src=$ENTORNO,dst=/lab/venvs/probe,readonly" \
  --mount "type=bind,src=$SALIDA,dst=/lab/work" \
  "${montajes[@]}" "$IMAGEN" \
  /usr/bin/python3.10 -I -B -X pycache_prefix=/tmp/pycache -c "$(cat src/g7/payload_c.py)"
```

`docker create` prepara el contenedor pero no lo arranca. Al arrancarlo, [`payload_c.py`](../src/g7/payload_c.py) hace dos cosas:

1. **`guard`** (60 s): comprueba huellas, permisos y biblioteca. No simula.
2. **`episodio`** (900 s): llama una vez al motor. Aquí se consume un arranque.

Si algo no coincide —versión de Python, usuario, un montaje con escritura o una carpeta de salida con archivos—, se detiene antes del motor.

### Leer el resultado

Las salidas quedan en `$SALIDA/s`: `eplusout.sql`, `.eso`, `.mtr`, `.err` y el registro del adaptador. Los módulos `evaluar_c.py` y `evaluar_d.py` las miden sin usar el motor. La referencia para comparar un piloto es [pilotos.csv](../results/2026-12-29/pilotos.csv).

`evaluar_d.py` necesita además el piloto de referencia de cada clima (C1 y T1) y la corrida de dimensionamiento. Quien reconstruya todo desde cero tendrá que generarlos primero.

## Qué falta para una reproducción física completa

| Falta | Por qué no está | Cómo se resolvería |
|---|---|---|
| Imagen con digest y paquetes fijados | La original solo existe en el laboratorio | Construir una, anotar su digest y repetir C1 |
| Comparación en otra máquina | Exige arranques no autorizados | Repetir C1 y comparar con `pilotos.csv` |
| Ejecución nativa sin contenedor | Las rutas `/lab/…` están fijas en el adaptador | Decidir si merece la pena después de validar el contenedor |
| Código exacto de cada piloto | Se amplió después | Conservado en el laboratorio con sus huellas |
