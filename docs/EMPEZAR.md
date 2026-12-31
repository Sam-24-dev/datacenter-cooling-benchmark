# Primeros pasos

## Elegir la copia correcta

| Caso | Quién | Qué copia |
|---|---|---|
| [A](#a-revisar-la-propuesta-antes-de-fusionarla) | Quien revisa el pull request | La rama de la propuesta. **`main` todavía tiene la versión de noviembre** |
| [B](#b-reproducir-la-versión-publicada) | Quien quiere la versión vigente | `main`, después de la fusión |
| [C](#c-reproducir-la-versión-de-un-artículo) | Quien parte de un artículo o de un informe | El commit que cita |

Los comandos de Git son los mismos en PowerShell y en Linux. Se necesita Git 2.23 o posterior. Usa una carpeta nueva; su ruta puede llevar espacios.

### A. Revisar la propuesta antes de fusionarla

```bash
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git revision-grupo7
cd revision-grupo7
git fetch origin pull/1/head
git switch --detach FETCH_HEAD
git rev-parse HEAD
```

Cambia el `1` por el número del pull request. La última línea debe ser **el commit más reciente de la pestaña *Commits*** del pull request. Si no coincide, no sigas: estarías revisando otra versión. Si llegan cambios nuevos, repite las tres últimas órdenes y anota el commit nuevo.

### B. Reproducir la versión publicada

```bash
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git
cd datacenter-cooling-benchmark
git log -1 --format="%H %cs %s"
```

Anota ese commit: es la versión que has usado. Si no existe `scripts/verificar.py`, la propuesta aún no se ha fusionado y necesitas el caso A.

### C. Reproducir la versión de un artículo

```bash
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git
cd datacenter-cooling-benchmark
git switch --detach COMMIT
git rev-parse HEAD
```

Cambia `COMMIT` por el identificador completo que da el artículo. La última línea debe ser ese mismo. Cada versión trae su propia documentación: sigue la que hay en esa copia.

## Instalar y comprobar

Se necesita Python 3.11 o posterior. Desde la raíz de la copia, en Windows PowerShell:

```powershell
py -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r requirements.txt
& $py scripts\verificar.py --json ..\revision-01.json
$LASTEXITCODE
```

En Linux o WSL:

```bash
python3 -m venv .venv
py="$PWD/.venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" scripts/verificar.py --json ../revision-01.json
echo $?
```

**En el resto de la documentación, `python` es siempre ese intérprete.** Escribe `& $py` en PowerShell o `"$py"` en Linux. Como guarda la ruta completa, sirve también desde `tests`:

| PowerShell | Linux |
|---|---|
| `cd tests; & $py -B -m unittest -v test_rbc; cd ..` | `cd tests; "$py" -B -m unittest -v test_rbc; cd ..` |

La variable dura lo que la terminal. Si abres otra, vuelve a definirla.

### Saber si ha terminado bien

| Lo que ves | Significado |
|---|---|
| Una línea `TOTAL` con `0 FAIL, 0 ERROR` y código de salida 0 | Verificación completa y correcta |
| `TOTAL` con algún `FAIL` o `ERROR`, y código 1 | Completa, con un problema. Se detalla encima |
| No hay línea `TOTAL` | **Incompleta:** se interrumpió. No cuenta como resultado, aunque no se vea ningún fallo |
| Líneas `NOT_RUN` | Comprobaciones que no se pueden hacer en ese equipo, con su motivo. No son fallos ni aprobados |

Tarda entre 4 y 8 minutos. Los totales de referencia están en [validación](VALIDACION.md#pruebas-de-este-repositorio). Puedes repetirla con otro nombre de informe, como `revision-02.json`: ningún archivo de la copia cambia, y `git status --short` no debe mostrar nada.

## En cinco minutos

1. Consigue la [copia correcta](#elegir-la-copia-correcta) e [instala](#instalar-y-comprobar).
2. Mira qué se puede hacer en tu equipo:

   ```bash
   python scripts/diagnostico.py
   ```

3. Ejecuta un ejemplo y léelo junto a su explicación:

   ```bash
   python examples/07_lazo_completo.py
   ```

4. Lanza la verificación completa cuando tengas unos minutos:

   ```bash
   python scripts/verificar.py
   ```

Todos los comandos se lanzan desde la raíz, salvo que se diga otra cosa.

## Qué leer según lo que busques

| Quiero… | Leer |
|---|---|
| Entender el problema y el diseño | [Metodología](METODOLOGIA.md) y, para el detalle normativo, [protocolo](PROTOCOLO.md) |
| Saber qué está hecho y qué falta | [Estado](CHECKPOINT.md) |
| Entender el RBC | [Metodología, apartado 3](METODOLOGIA.md#3-rbc) y [`src/g7/rbc.py`](../src/g7/rbc.py) |
| Saber cómo se construye el dataset | [Datos y muestras](DATOS.md) |
| Rehacer una figura o una tabla | [Reproducir el artículo](REPRODUCIR_ARTICULO.md) |
| Rehacer la planta | [Reproducción, nivel 2](REPRODUCIBILIDAD.md#nivel-2-con-los-originales-externos) |
| Saber hasta dónde valen los resultados | [Limitaciones](LIMITACIONES.md) |
| Cambiar algo | [Contribuir](../CONTRIBUTING.md) |
| No perderme con los términos | [Glosario](GLOSARIO.md) |

## Tres reglas que evitan confusiones

- **Sintético no es físico.** Las pruebas y los ejemplos usan datos inventados para comprobar el código. Las tablas de `results/` proceden de simulaciones de EnergyPlus.
- **Piloto no es comparación.** Los seis pilotos comprueban la planta y el control. No dicen qué controlador es mejor.
- **Poder no es estar autorizado.** Aunque prepares todo el entorno, cada campaña de simulación del grupo necesita su propia autorización escrita.
