# Metodología

El estudio compara dos formas de controlar la misma planta simulada: un RBC con realimentación y un controlador que elige consignas con un único predictor Transformer–GRU. No se presupone que gane ninguno.

Este documento explica el diseño. El [protocolo](PROTOCOLO.md) es la especificación completa: si algo difiere, manda el protocolo.

```mermaid
flowchart TB
    subgraph H["Hecho"]
        direction LR
        A["Caracterizar<br/>carga y climas"] --> B["Preparar y medir<br/>la planta"] --> C["Pilotos y<br/>transferencia"]
    end
    subgraph D["Pendiente: datos y ajuste"]
        direction LR
        D1["Dataset<br/>50 episodios"] -.-> D2["Calibrar<br/>el RBC"] -.-> D3["Entrenar y elegir<br/>el híbrido"]
    end
    subgraph P["Pendiente: comparación"]
        direction LR
        P1["Sellar<br/>todo"] -.-> P2["Abrir la prueba<br/>80 episodios"] -.-> P3["Analizar"]
    end
    H -.-> D -.-> P
```

El [diagrama histórico](figures/metodologia.png) del 29/11/2026 resume las mismas fases.

## 1. Planta e interfaz

- Planta de referencia Xiao–You sobre EnergyPlus 23.1.0, con la carga horaria Earth y los climas de Singapur y Guayaquil.
- 4 pasos de zona por hora. Una decisión por hora.
- Los dos controladores comparten planta, adaptador, límites y protecciones. Solo cambia el módulo que decide.
- La planta se dimensiona con la carga completa (utilización 1) y los días de diseño de Singapur en los dos climas. En Guayaquil cambian solo los archivos climáticos.
- La carga Earth se aplica después: la primera hora del episodio durante el calentamiento y, desde ahí, el valor de cada hora. No interviene en el tamaño de los equipos.

| Canal | Envolvente | Cambio máximo por hora | Valor inicial |
|---|---|---:|---:|
| Aire del CRAH | 900–1500 kg/s | 100 | 900 |
| Agua de condensación | 300–2400 kg/s | 100 | 400 |
| Temperatura de suministro | 11–15,5 °C | 0,5 | 11 |
| Temperatura del agua enfriada | 5,6–10 °C | 0,5 | 5,6 |

La consigna se limita en este orden, con *c* la consigna vigente, *p* la propuesta, *r* la rampa y [*m*, *M*] la envolvente:

```text
c' = min(max( min(max(p, c − r), c + r), m), M)
```

Si la zona pasa de 30 °C, la planta aplica su propia protección y un supervisor común a los dos controladores devuelve las consignas poco a poco. Véase la [arquitectura](ARQUITECTURA.md#quién-manda-planta-observación-y-control).

## 2. Información permitida

La decisión de la hora h+1 usa solo cierres medidos hasta la hora h.

- **Permitido:** potencia de CPU y de la bomba secundaria; temperaturas de zona, suministro, entrada a los equipos y condensador; humedad y rocío en la entrada; bulbo seco y húmedo exteriores; estado del supervisor y consignas propias.
- **Prohibido:** la carga Earth y todo lo que derive de ella, la humedad exterior, la fecha y la hora, el nombre del clima o del episodio, los pronósticos y cualquier dato futuro.

La lista está en [variables.md](../src/contrato/variables.md). Las pruebas exigen que cambiar una señal prohibida o futura no cambie la decisión.

## 3. RBC

El RBC mira los dos últimos cierres y propone, como mucho, un cambio por canal.

```mermaid
flowchart TB
    I["Dos últimos cierres"] --> S{"¿Seguridad?<br/>zona ≥ 28,5 °C, entrada ≥ 26,5 °C<br/>o zona + subida ≥ 29 °C"}
    S -->|sí| SA["Aire +100 kg/s<br/>suministro −0,5 °C · agua −0,5 °C<br/>la condensación no baja"]
    S -->|no| N["Cada canal, por separado"]
    N --> F["Aire<br/>zona > 27 °C: +100<br/>dos horas < 24 °C: −50"]
    N --> A["Suministro<br/>humedad ≥ 49 % y margen: +0,25<br/>dos horas con zona < 27 y entrada < 25,5: +0,25"]
    N --> W["Agua<br/>suministro > 0,3 °C sobre su consigna: −0,5<br/>dos horas cerca, bomba < 60 % y sin humedad alta: +0,25"]
    N --> C["Condensación<br/>según la variante"]
    SA --> L["Supervisor: rampa y envolvente"]
    F --> L
    A --> L
    W --> L
    C --> L
```

| Variante | Condensación | Relajación de suministro y agua |
|---|---|---|
| R1 | Mantener un salto de 8 ± 0,5 °C, en pasos de 50 kg/s | +0,25 °C por hora |
| R2 | Salto de 10 ± 0,5 °C, en pasos de 50 kg/s | +0,25 °C por hora |
| R3 | Avanzar hacia 300 kg/s; con seguridad se mantiene | +0,25 °C por hora |
| R4, R5, R6 | Como R1, R2 y R3 | +0,5 °C por hora |

Los umbrales están en [umbrales.json](../src/g7/umbrales.json) y el código en [rbc.py](../src/g7/rbc.py). El ejemplo [01](../examples/01_decision_rbc.py) muestra cada regla.

**Calibración (pendiente).** Se elegirá una sola variante para los dos climas, con cuatro ventanas de entrenamiento por clima. Primero cuentan los incumplimientos térmicos, después la energía y, entre las que queden a menos de 0,1 % del mínimo, los cambios de consigna.

## 4. Controlador híbrido

**Estado: diseñado. Sin programar, sin entrenar y sin evaluar.** No existe ningún modelo ni métrica.

```mermaid
flowchart LR
    H["24 cierres hasta h<br/>señales permitidas"] -.-> P["Predictor<br/>Transformer–GRU"]
    K["Candidatas<br/>5×5×5×5 + RBC + mantener<br/>ya limitadas"] -.-> P
    P -.-> Q["Energía y condiciones<br/>térmicas previstas en h+1"]
    Q -.-> E{"¿Soporte y límites<br/>térmicos?"}
    E -.->|sí| M["La de menor<br/>energía prevista"]
    E -.->|"ninguna, no finita<br/>o más de 1000 ms"| R["Decide el RBC<br/>calibrado"]
    M -.-> S["Supervisor común"]
    R -.-> S
```

| Aspecto | Lo que fija el protocolo |
|---|---|
| Entrada | Hasta 24 cierres horarios con las señales permitidas, con máscara en las horas intervenidas, y la consigna candidata para h+1 ya limitada |
| Salida | Respuesta de los cuatro pasos de h+1: energía de los seis componentes, entrada a los equipos, humedad, rocío, suministro y máximo de zona |
| Horizonte | Una hora |
| Modelos | Uno solo para los dos climas, sin decirle cuál es |
| Objetivo | Predecir en operación normal. Las horas intervenidas o fuera de dominio no ajustan el modelo |
| Candidatas | Cambios de {−100, −50, 0, 50, 100} kg/s y {−0,5, −0,25, 0, 0,25, 0,5} °C, más la propuesta del RBC y mantener. Se limitan y se quitan repetidas |
| Elegibles | Con soporte en los datos y previsión dentro de los límites térmicos y con exceso de suministro ≤ 0,3 °C |
| Elección | Menor energía prevista; en empate, el menor cambio |
| Respaldo | El RBC calibrado, con la causa registrada |
| Evaluación | MAE y RMSE para el predictor. Para el controlador, la energía y la exposición térmica en lazo cerrado |

**Todavía no está fijado:** número de capas y cabezas, tamaño oculto, función de pérdida, optimizador y semillas. El protocolo obliga a congelarlo antes de consultar la validación, y aquí no se inventa.

El Transformer aporta atención sobre todo el historial y la GRU un resumen secuencial ligero. Que esa combinación sea mejor que una alternativa más simple **no está demostrado en este estudio**.

## 5. Datos y partición

```mermaid
flowchart TB
    T["Traza Earth: 8.760 h<br/>4.495 horas de origen distintas"] --> B["Bloques de 4 días.<br/>Las copias siguen a su bloque"]
    B --> TR["Entrenamiento: 4.920 h"]
    B --> VA["Validación: 1.920 h, 10 bloques"]
    B --> TE["Prueba: 1.920 h, 10 bloques.<br/>Cerrada hasta el sellado"]
    TR -.-> DS["Dataset, normalización<br/>y calibración del RBC"]
    VA -.-> EL["Elegir el híbrido"]
    TE -.-> CF["Comparación final"]
```

- 25 ventanas por clima, 50 episodios: 4.608 h por clima, de las que 4.008 dan respuesta.
- Ninguna hora de origen aparece en dos particiones. El detalle y el porqué están en [datos](DATOS.md#evitar-fugas).

## 6. Episodio y análisis

- Cada episodio de comparación dura 72 h. Las 24 primeras son un prefijo idéntico para las dos ramas. El resultado usa las horas 25–72.
- Energía: suma de los seis componentes. Se excluye el humidificador.
- `d = 100 · (E_RBC − E_híbrido) / E_RBC`. Se promedian las dos ventanas de cada bloque: n = 10 por clima. Los climas no se juntan.
- Intervalos t de Student con 9 grados de libertad:

| Conclusión | Condición |
|---|---|
| Superioridad | IC del 95 % completo más allá de ±1 % |
| Equivalencia | IC del 90 % completo dentro de ±1 % |
| Inconcluso | Todo lo demás |

- Condiciones térmicas: entrada entre 18 y 27 °C, humedad de hasta 50 %, rocío de −9 a 15 °C y zona por debajo de 29 °C. No se afirma superioridad conjunta si empeora la exposición térmica.
- **Torre.** La operación queda fuera del dominio de su correlación. El análisis se repite sin la electricidad de ese ventilador. Si la conclusión cambia, se declara «dependiente de la torre».

## 7. Validez de un episodio

El evaluador revisa la cadena de archivos, la carga aplicada, las consignas, la causalidad, los tamaños de la planta, el dominio de las curvas, los avisos y la convergencia.

| Lectura | Cuándo |
|---|---|
| `VALIDO` | Todos los controles pasan |
| `NO_VALIDO` | Se comprobó una infracción del contrato técnico |
| `SIN_RESOLVER` | Falta evidencia, aparece un aviso desconocido o más del 5 % de las horas están afectadas por falta de convergencia |

Una infracción térmica se etiqueta, pero no invalida el episodio: es un resultado.

## 8. Expectativa previa

Una estimación con un modelo rápido, hecha antes de entrenar, sugiere que el margen disponible frente al RBC es menor de 1 %. **No es un resultado.** Avisa de que un desenlace inconcluso o de equivalencia es posible. Las cifras están en el [protocolo](PROTOCOLO.md#10-expectativa-previa).
