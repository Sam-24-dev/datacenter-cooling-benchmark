# Reproducir las figuras y tablas del artículo

Cada resultado publicado, con su origen, su comando y lo que se espera. Los comandos se lanzan desde la raíz con el Python del entorno virtual.

> **Sobre la numeración.** Las tres figuras de carga y clima son las del avance en formato IEEE del 29/11/2026. El artículo final no está escrito, así que aquí **no se asigna ningún número de figura o tabla**.

## Resumen

| Resultado | Comando | Entradas | Clasificación |
|---|---|---|---|
| [A. Carga Earth](#a-carga-earth) | `redibujar_figuras.py` | Incluidas | Reproducible y verificado |
| [B. Climas](#b-climas) | `redibujar_figuras.py` | Incluidas | Reproducible y verificado |
| [C. Caracterización desde datos horarios](#c-caracterización-desde-datos-horarios) | `generar_figuras.py` | Externas | Con entradas externas, verificado |
| [D. Contraste de 400 a 300 kg/s](#d-contraste-de-400-a-300-kgs) | `transferencia.py` | Agregados incluidos | Aritmética verificada; origen, solo con los SQL |
| [E. Resolución temporal](#e-resolución-temporal) | Tabla | Agregados incluidos | Aritmética verificada |
| [F. Dimensionamiento y autoridad](#f-dimensionamiento-y-autoridad) | Tablas | Agregados incluidos | Consulta |
| [G. Diseño del dataset](#g-diseño-del-dataset) | `plan_acciones.py` | Incluidas | Reproducible y verificado |
| [H. Diagrama metodológico](#h-diagrama-metodológico) | Ninguno | — | Archivo histórico |
| Comparación RBC–híbrido | — | — | **Pendiente: no existe** |

## A. Carga Earth

- **Qué es:** mínimo, media y máximo de la utilización en 73 bloques de 120 h.
- **Entrada:** [Earth_bloques_120h.csv](../results/2026-11-29/Earth_bloques_120h.csv), con 6 decimales.
- **Transformación:** ninguna. El script dibuja los agregados.

```bash
python scripts/redibujar_figuras.py --out resultados_regenerados
```

- **Salida:** `resultados_regenerados/Figura_Earth.png`.
- **Esperado:** el mismo perfil que la [figura publicada](../results/2026-11-29/figures/Figura_Earth.png). Media anual 0,4963, sin unidad.
- **Límite:** es descriptiva. Las simulaciones usan los valores horarios.

## B. Climas

- **Qué es:** temperatura y humedad medias de cada mes en Singapur y Guayaquil.
- **Entrada:** [EPW_resumen_mensual.csv](../results/2026-11-29/EPW_resumen_mensual.csv), 24 filas.
- **Comando:** el mismo de A.
- **Salida:** `Figura_Temperatura_EPW.png` y `Figura_Humedad_EPW.png`.
- **Esperado:** medias anuales de 27,95 °C y 81,51 % en Singapur, y de 26,01 °C y 74,86 % en Guayaquil. Están en [resumen.json](../results/2026-11-29/resumen.json).
- **Límite:** un año típico por ciudad, sin variabilidad entre años.

## C. Caracterización desde datos horarios

- **Qué es:** el origen de A y B.
- **Entrada:** la traza Earth y los dos ZIP climáticos, comprobados por huella.
- **Comando:** en [data/README.md](../data/README.md#rehacer-la-caracterización).
- **Transformación:** 8.760 horas en 73 bloques de 120; medias mensuales de cada EPW.
- **Salida:** los dos CSV, `resumen.json` y las tres figuras.
- **Esperado:** los mismos valores publicados. Comprobado el 31/12/2026: la tabla climática salió idéntica byte a byte, y la de Earth con los mismos números y otros finales de línea.

## D. Contraste de 400 a 300 kg/s

- **Qué es:** cambio de energía de refrigeración al bajar la condensación, con todo lo demás igual. Horas 25–72, 192 intervalos.
- **Entrada:** [transferencia.csv](../results/2026-12-29/transferencia.csv), en GJ.
- **Transformación:** `100 × (E300 / E400 − 1)`, con y sin ventilador de torre. Cada columna usa su propio denominador.

```bash
python scripts/transferencia.py
```

| Clima | 400 kg/s (GJ) | 300 kg/s (GJ) | Seis componentes | Sin ventilador de torre |
|---|---:|---:|---:|---:|
| Singapur | 516,545 | 511,574 | −0,962 % | −0,765 % |
| Guayaquil | 517,450 | 512,539 | −0,949 % | −0,762 % |

- **Precisión:** tres decimales para comparar. No indican precisión física.
- **Segunda comprobación:** `python examples/08_energia_pilotos.py` suma los componentes de [pilotos.csv](../results/2026-12-29/pilotos.csv) por otro camino.
- **Desde los SQL:** `python scripts/transferencia.py --sql C1.sql T2.sql T1.sql T3.sql`. No se distribuyen.
- **Límite:** es una consigna fija, en la descarga mínima de la enfriadora y con la torre fuera de dominio. **No es ahorro de un controlador.**

## E. Resolución temporal

- **Qué es:** por qué se usan 4 pasos por hora.
- **Entrada:** [resolucion.csv](../results/2026-12-29/resolucion.csv), energía por componente de seis ensayos de un día.
- **Transformación:** suma de componentes y diferencia entre las trayectorias B y A.

| Pasos por hora | A (GJ) | B − A (GJ) |
|---:|---:|---:|
| 1 | 201,986 | −2,966 |
| 4 | 202,040 | −4,288 |
| 12 | 201,946 | −4,590 |

- **Comprobación:** `python -B -m unittest -v test_resultados`, desde `tests`.
- **Límite:** dos trayectorias de un día. No demuestra convergencia.

## F. Dimensionamiento y autoridad

- [dimensionamiento.csv](../results/2026-12-29/dimensionamiento.csv): tamaño de los equipos antes y después de corregir la carga de diseño, de 0,3577 (primera hora de Earth) a 1.
- [autoridad.csv](../results/2026-12-29/autoridad.csv): respuesta de la planta al mover cada consigna.

Salen de salidas del laboratorio y no hay un comando que las rehaga desde aquí. Su lectura está en los [resultados](../results/2026-12-29/README.md#4-dimensionamiento).

## G. Diseño del dataset

- **Qué es:** 50 episodios, 167 días útiles por clima y su reparto por políticas.
- **Entrada:** semilla 72026 y las reglas del [protocolo](PROTOCOLO.md#61-calendario-y-acciones).

```bash
python src/g7/plan_acciones.py --generar ../plan_nuevo.json
```

- **Esperado:** el contenido de [plan_acciones.json](../src/plan/plan_acciones.json). Solo cambian las versiones de Python y NumPy anotadas.
- **Cobertura prevista:** [cobertura_prevista.txt](../src/plan/cobertura_prevista.txt) sale de un motor simulado. **No es una medición.**

## H. Diagrama metodológico

[metodologia.png](figures/metodologia.png) es el dibujo del avance del 29/11/2026. No se genera con código. El flujo vigente está en la [metodología](METODOLOGIA.md).

## Para el artículo final

Cuando exista la comparación, cada figura y tabla nueva deberá añadirse aquí con su comando antes de enviarse. El artículo citará el commit exacto: véase [cómo citar](PUBLICACION.md#como-citar).
