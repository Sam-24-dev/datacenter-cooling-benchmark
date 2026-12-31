# Guía para los tres revisores

Cada persona revisa una parte y deja comentarios en GitHub. Aprobar aquí significa que la publicación es clara y funciona. **No es la revisión formal del código del dataset ni autoriza ninguna simulación.**

## Antes de empezar, los tres

1. **Consigue la rama de la propuesta, no `main`.** Sigue el [caso A de primeros pasos](EMPEZAR.md#a-revisar-la-propuesta-antes-de-fusionarla). Antes de la fusión, `main` contiene la versión de noviembre.
2. **Confirma el commit.** `git rev-parse HEAD` debe dar el más reciente de la pestaña *Commits* del pull request. Anótalo: va en tu informe.
3. [Instala y lanza la verificación](EMPEZAR.md#instalar-y-comprobar). Allí se explica cómo distinguir una ejecución completa de una interrumpida y qué significa `NOT_RUN`.

En las tablas, `python` es el intérprete del entorno virtual: `& $py` en PowerShell y `"$py"` en Linux. Los comandos se lanzan desde la raíz, salvo que se indique `tests`.

| Revisor | Parte |
|---|---|
| 1 | Instalación, reproducibilidad, dependencias, ejemplos, figuras y pruebas |
| 2 | Código, RBC, supervisor, causalidad, evaluador y arquitectura |
| 3 | Metodología, resultados, coherencia científica, limitaciones y correspondencia con el artículo |

## Revisor 1. Instalación y reproducción

**Archivos:** `README.md`, `docs/EMPEZAR.md`, `docs/REPRODUCIBILIDAD.md`, `requirements.txt`, `scripts/`, `examples/`, `results/2026-11-29/`, `SHA256SUMS.txt`.

| Comando | Resultado esperado |
|---|---|
| `python scripts/verificar.py --json ../revision-01.json` | `0 FAIL, 0 ERROR` |
| El mismo, con `../revision-02.json` | Igual: ejecutarlo dos veces no ensucia el repositorio |
| `python scripts/verify_snapshot.py` | `INTEGRIDAD_OK` |
| `python scripts/redibujar_figuras.py --out resultados_regenerados` | Tres PNG |
| `python examples/07_lazo_completo.py`, y los otros siete | Lo mismo que hay en `examples/esperado/` |
| `python scripts/diagnostico.py` | Nivel 1 completo; lo demás, según el equipo |

Preguntas:

1. ¿Pudiste instalar siguiendo solo la guía, sin preguntar a nadie?
2. ¿Las figuras nuevas muestran lo mismo que las publicadas?
3. ¿Cada `NOT_RUN` está explicado?

**Es un error:** un paso que falta, un `FAIL` o `ERROR`, una curva distinta, o un comando que pide datos privados. **No lo es:** que los PNG tengan otros bytes.

**Evidencia mínima:** sistema operativo, versión de Python, la línea `TOTAL`, la salida de un ejemplo y una figura regenerada.

## Revisor 2. RBC, supervisor, evaluador y causalidad

**Archivos:** `docs/ARQUITECTURA.md`, `src/README.md`; `src/g7/rbc.py`, `estados.py`, `politicas.py`, `evaluar_d.py`, `muestras.py`, `umbrales.json`; `src/contrato/variables.md`; ejemplos 01 a 07; `tests/test_rbc.py`, `test_supervisor.py`, `test_adaptador_dataset.py`, `test_evaluador_dataset.py`.

Desde `tests`:

| Comando | Resultado esperado |
|---|---|
| `python -B -m unittest -v test_rbc` | 12 pruebas, `OK` |
| `python -B -m unittest -v test_supervisor` | `OK` |
| `python -B -m unittest -v test_adaptador_dataset` | `OK` |
| `python -B -m unittest -v test_muestras` | `OK` |
| `python -B -m unittest -v test_evidencia` | `OK`. Evidencia ausente, alterada o ambigua |

Preguntas:

1. ¿El RBC decide con los dos últimos cierres y nada posterior?
2. ¿Alguna señal prohibida puede llegar al controlador? Comparar `variables.md` con `PERMITIDAS` en `estados.py`.
3. ¿Las rampas y la envolvente de `umbrales.json` coinciden con la [metodología](METODOLOGIA.md#1-planta-e-interfaz)?
4. ¿Las seis variantes difieren solo en lo que dice la metodología?
5. Tras una protección, ¿la vuelta a las consignas normales es gradual? El ejemplo 07 lo muestra.
6. ¿Algún camino del evaluador acepta un episodio al que le falta evidencia?
7. ¿La entrada de una muestra puede contener algo posterior a su hora de decisión?
8. ¿El diagrama y la tabla de módulos de la [arquitectura](ARQUITECTURA.md) describen el código que hay?

Prueba sugerida: en una copia, cambiar un umbral del RBC y comprobar que falla alguna prueba. No subir ese cambio.

**Es un error:** una regla que contradiga la metodología, un dato futuro que influya, o una prueba que pase con la regla rota.

**Evidencia mínima:** la salida de esas órdenes y la línea de código de cada duda.

## Revisor 3. Metodología, medición y resultados

**Archivos:** `docs/METODOLOGIA.md`, `PROTOCOLO.md`, `LIMITACIONES.md`, `REPRODUCIR_ARTICULO.md`, `CHECKPOINT.md`; `results/`; `src/g7/dominio.py`; `tests/test_resultados.py`, `test_dominio.py`.

| Comando | Resultado esperado |
|---|---|
| `python scripts/transferencia.py` | −0.962 % y −0.765 %; −0.949 % y −0.762 % |
| `python -B -m unittest -v test_resultados` (desde `tests`) | `OK` |
| `python -B -m unittest -v test_dominio` (desde `tests`) | `OK` |

Preguntas:

1. Con `pilotos.csv` y una hoja de cálculo, ¿salen los mismos porcentajes?
2. ¿Algún texto presenta el paso de 400 a 300 kg/s como ahorro de un controlador?
3. ¿Se declaran la torre fuera de dominio, la descarga mínima y la fiabilidad no concluyente donde hace falta?
4. ¿Los resultados negativos están a la vista?
5. ¿Las conclusiones previstas corresponden a los intervalos definidos?
6. ¿Las cifras del artículo o del avance coinciden con las de aquí?
7. ¿La metodología y el protocolo dicen lo mismo?

**Es un error:** una cifra que no salga de su tabla, una unidad o un signo equivocados, o una conclusión más fuerte que la evidencia.

**Evidencia mínima:** el cálculo propio de un porcentaje y la frase exacta de cada objeción.

## Cómo informar

- Una duda sobre una línea: comentario en esa línea del pull request.
- Un fallo reproducible o un tema amplio: un issue por problema.
- No adjuntar datos originales, SQL, claves ni rutas personales.

### Plantilla de comentario

```text
Parte revisada: (1, 2 o 3) y archivo o comando
Tipo: error / duda / mejora
Qué hice:
Qué esperaba:
Qué obtuve: (mensaje o cifra exacta)
Entorno: sistema, versión de Python y commit
Propuesta: (opcional)
¿Impide publicar?: sí / no
```

## Informe de cada revisor

Un comentario en el pull request:

```text
Parte revisada: 1 / 2 / 3
Commit: (git rev-parse HEAD)
Sistema operativo:
Versión de Python:
Comandos ejecutados:
Resultados: TOTAL: __ PASS, __ FAIL, __ ERROR, __ NOT_RUN
Problemas encontrados: (enlaces) / ninguno
Limitaciones de mi revisión: (qué no miré o no pude ejecutar)
Conclusión: apta / apta con cambios / no apta
```

## GitHub Actions

El repositorio trae un flujo, [`pruebas.yml`](../.github/workflows/pruebas.yml), que solo se lanza a mano. GitHub exige que el archivo esté en la rama por defecto para poder lanzarlo ([documentación oficial](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch)). Por eso hay tres momentos:

| Momento | Qué se hace | Estado |
|---|---|---|
| Antes de la primera fusión | Cada revisor ejecuta las pruebas en su equipo. Que no haya resultados en *Actions* es lo esperado | Esta revisión |
| Después de fusionar en `main` | Una persona con permiso de escritura lo lanza en *Actions* → *Pruebas portables* → *Run workflow* | Pendiente |
| Más adelante | Que corra solo en cada pull request, añadiendo `pull_request:` | Decisión del equipo. No está activado |

## Qué no es esta revisión

La revisión humana formal del código del dataset, que condiciona la primera campaña de simulación, es otro trámite, con su propio expediente. Este informe no la sustituye.
