# Resultados de la planta simulada · 29 de diciembre de 2026

Son mediciones de pilotos de EnergyPlus 23.1.0, hechas para comprobar la planta, la medición y el control. **No comparan el RBC con el controlador híbrido**, que todavía no está entrenado, y no son una estimación de ahorro.

Las tablas salen de los archivos SQL originales, que no se distribuyen. Las fichas de cada piloto usan estos nombres:

| Piloto | Clima | Control | Días de la carga | Consigna de condensación |
|---|---|---|---|---|
| C1 | Singapur | Consignas fijas | 66–68 | 400 kg/s |
| T2 | Singapur | Consignas fijas | 66–68 | 300 kg/s desde la hora 25 |
| T1 | Guayaquil | Consignas fijas | 66–68 | 400 kg/s |
| T3 | Guayaquil | Consignas fijas | 66–68 | 300 kg/s desde la hora 25 |
| C2 | Singapur | Consignas fijas | 129–131 | 400 kg/s |
| C3 | Singapur | RBC con realimentación | 129–131 | la decide el RBC |

Los seis duran 72 h con 4 pasos por hora. Los resultados usan las horas 25–72: 192 intervalos de 15 min.

## 1. Reducir la condensación de 400 a 300 kg/s

| Clima | 400 kg/s | 300 kg/s | Cambio, seis componentes | Cambio sin ventilador de torre |
|---|---:|---:|---:|---:|
| Singapur | 516,545 GJ | 511,574 GJ | −0,962 % | −0,765 % |
| Guayaquil | 517,450 GJ | 512,539 GJ | −0,949 % | −0,762 % |

```bash
python scripts/transferencia.py
```

El programa parte de [transferencia.csv](transferencia.csv). El cambio es 100 × (E300 / E400 − 1) y cada columna usa su propia energía como denominador. Los seis componentes son enfriadora, ventilador CRAH, bombas primaria, secundaria y de condensación, y ventilador de torre. Quien tenga los SQL originales puede cotejarlos:

```bash
python scripts/transferencia.py --sql C1.sql T2.sql T1.sql T3.sql
```

**Cómo leerlo**

- Es el efecto de cambiar una consigna fija en un tramo concreto. Ningún controlador lo decidió: no es ahorro del RBC ni del híbrido.
- La mejora se explica sobre todo por la bomba de condensación, que baja unos 3,93 GJ. El ventilador de torre aporta de forma directa alrededor de una quinta parte (21,0 % en Singapur y 20,2 % en Guayaquil).
- La enfriadora trabajó los 192 intervalos en su descarga mínima (PLR 0,25). El resultado no se puede extender a otros regímenes.
- La salida del condensador subió de 39,62 a 43,01 °C.
- El caudal por celda quedó fuera del dominio de la correlación de la torre en los seis pilotos: véase el apartado 6.
- 300 kg/s es una acción del simulador, no una recomendación para una instalación real.

## 2. Los seis pilotos, por componente

[pilotos.csv](pilotos.csv) trae la energía de cada componente, los extremos de la entrada a los equipos, la zona y el condensador, y el caudal de condensación.

C3 fue la primera prueba del RBC en lazo cerrado. Consumió 313,868 GJ frente a los 315,102 GJ de C2 (−0,39 %). Es una **comprobación de funcionamiento** en una sola ventana de calibración, con otras consignas y sin réplica. No sirve para afirmar que el RBC ahorra.

## 3. Resolución temporal

[resolucion.csv](resolucion.csv) compara 1, 4 y 12 pasos por hora en dos trayectorias de consignas de un día (A, referencia; B, con un pulso de aire y agua).

| Pasos por hora | Energía de A | Contraste B − A |
|---:|---:|---:|
| 1 | 201,986 GJ | −2,966 GJ (−1,468 %) |
| 4 | 202,040 GJ | −4,288 GJ (−2,122 %) |
| 12 | 201,946 GJ | −4,590 GJ (−2,273 %) |

- **Resultado negativo:** con un paso por hora la energía total casi no cambia, pero el contraste entre trayectorias sí: difiere 1,322 GJ del de cuatro pasos y el límite era 0,404 GJ. Por eso se descartó el paso horario.
- Entre 4 y 12 pasos el contraste difiere 0,302 GJ, dentro del límite de 0,429 GJ. Se adoptaron 4 pasos por hora.
- Son dos trayectorias de un día. No demuestran convergencia: la fiabilidad numérica sigue declarada como **no concluyente** (`NUMERICALLY_INCONCLUSIVE`).

## 4. Dimensionamiento

[dimensionamiento.csv](dimensionamiento.csv) compara la planta antes y después de corregir la carga de diseño.

Intervienen cuatro valores de carga que no se deben confundir. Todos son `ITE_Set`, la utilización que lee la planta:

| Dónde | Valor | Papel |
|---|---|---|
| Archivo original de Xiao–You, `Baseline_DC.epJSON` | 0,45 | Punto de partida. Allí la carga la genera un programa aleatorio. El modelo de evaluación de los mismos autores trae 1 |
| Planta de los primeros ensayos con la carga Earth, columna `antes` | 0,35765734265734284 | Primera hora de Earth. Se usó en el dimensionamiento y en el calentamiento |
| Planta corregida, columna `despues` | 1 | Solo durante el dimensionamiento |
| Calentamiento y operación de los pilotos | La carga Earth de cada hora; en el calentamiento, la primera del episodio | La escribe el adaptador por la API. No cambia los tamaños |

- **Error encontrado:** la planta se dimensionaba con la primera hora de la traza Earth y no con la carga completa. El terminal de aire quedaba en 487 m³/s, unos 586 kg/s, y el motor registró 45 incidencias de convergencia en un ensayo que pedía hasta 600 kg/s.
- Primero se probó un techo de aire de 580 kg/s, que las eliminó en un episodio. Al corregir el dimensionamiento, el terminal pasó a 1382 m³/s y las incidencias también fueron cero. **El techo de 580 kg/s se retiró y no es una restricción vigente.**
- El arranque corregido cambió a la vez el dimensionamiento y el calentamiento. No separa el efecto de cada parte. Que el tamaño siga a la carga de diseño sí está apoyado aparte: entre dos ensayos con 0,5 y 0,3577 y el mismo programa de carga, el terminal cambió en una razón de 1,3978 y la carga, de 1,3980.

## 5. Autoridad y sincronización

[autoridad.csv](autoridad.csv) resume si cada consigna mueve la planta. Se perturbó un canal cada vez durante cuatro horas, en Singapur.

- Aire, condensación y agua responden en la misma hora.
- La temperatura de suministro no respondió en las dos primeras horas y llegó a 0,727 °C de los 1,497 °C pedidos. Tiene autoridad, pero incompleta en esas condiciones.
- La carga Earth se aplica con un paso de adelanto porque el modelo usa el valor del paso anterior. Con esa corrección, el error máximo de utilización fue del orden de 10⁻¹⁶.
- El motor de ese ensayo terminó bien, pero el programa que emitía el recibo falló. El ensayo quedó sin cierre formal y el defecto se corrigió después.

## 6. Límites que afectan a todo lo anterior

- **Torre.** La correlación YorkCalc admite una relación de caudal de 0,75 a 1,25. A 300 y 400 kg/s se opera con una celda y una relación de 0,19 y 0,25. Los 288 pasos de los seis pilotos quedan fuera. EnergyPlus recorta la entrada y sigue. Por eso la energía se clasifica siempre con y sin el ventilador de torre. Restarlo no elimina el efecto indirecto de la torre sobre la enfriadora.
- **Equipos.** La enfriadora de referencia es de 50 MW térmicos, muy por encima de la carga. De ahí la descarga mínima constante.
- **Mediciones.** Los decimales sirven para reproducir el cálculo. No indican precisión física.
- **Arranques.** El registro cuenta 30 arranques del motor y 27 completados, incluidos los de diagnóstico. No son la muestra de la comparación.

## 7. Dataset

El plan de 50 episodios está generado y comprobado, pero hay **0 de 50** episodios ejecutados. La [cobertura prevista](../../src/plan/cobertura_prevista.txt) sale de un motor simulado con las rampas del controlador y no es una medición.
