# Datos y muestras

Qué datos hay, de dónde salen y cómo se convertirán en muestras de entrenamiento. **El dataset todavía no existe: hay 0 de 50 episodios.** El plan, el evaluador y el constructor de muestras están programados y probados con datos sintéticos.

## Flujo completo

```mermaid
flowchart LR
    A["<b>Adquirir</b><br/>descargar y<br/>comprobar huellas"] --> B["<b>Preparar</b><br/>planta y carpeta<br/>de entradas"]
    B -.-> C["<b>Simular</b><br/>un arranque<br/>por episodio"]
    C -.-> D["<b>Medir</b><br/>conciliar, leer<br/>y etiquetar horas"]
    D -.-> E["<b>Muestras</b><br/>ventanas, descartes<br/>y cobertura"]
    E -.-> F["<b>Entrenar</b><br/>normalizar<br/>y ajustar"]
```

| Etapa | Código | Estado |
|---|---|---|
| Adquirir | `scripts/verificar_fuentes.py` | Verificado con los originales |
| Preparar | `scripts/derivar_planta.py`, `scripts/preparar_episodio.py` | Verificado: idéntico al laboratorio |
| Simular | `src/g7/control_c.py` | Solo en el laboratorio. Seis pilotos hechos, dataset pendiente |
| Medir | `src/g7/evaluar_c.py`, `evaluar_d.py` | Verificado con los seis pilotos y con datos sintéticos |
| Construir muestras | `src/g7/muestras.py` | Probado con datos sintéticos |
| Normalizar y entrenar | — | Sin programar |

## Los originales

| Dato | Contenido | Tratamiento |
|---|---|---|
| Traza Earth | 8.760 valores horarios de utilización, entre 0,0210 y 0,7670 | Se usa sin normalizar de nuevo ni quitar repeticiones |
| Clima | EPW de Singapur–Changi y Guayaquil–Olmedo, TMYx 2009–2023 | Sin transformar |
| Planta | Modelo epJSON de Xiao–You | Diez cambios declarados, en [infra](../infra/README.md#cómo-se-deriva-la-planta) |

Origen, huellas y condiciones: [data/README.md](../data/README.md).

## Generar el dataset

```mermaid
flowchart LR
    P["Plan congelado<br/>semilla 72026"] --> D["167 días útiles<br/>por clima"]
    D --> A4["60 días<br/>6 objetivos de 4 h"]
    D --> A24["59 días<br/>1 objetivo de 24 h"]
    D --> R["48 días de RBC<br/>8 por variante"]
    A4 --> E["25 ventanas × 2 climas<br/>= 50 episodios"]
    A24 --> E
    R --> E
    E -.-> T1["Tanda 1: 4 episodios"]
    T1 -.->|"auditoría"| T2["Tanda 2: 46 episodios"]
```

Los objetivos aleatorios están equilibrados en tres bandas por canal, para que el modelo vea combinaciones que el RBC no usaría. Siempre se aplican con las mismas rampas y límites. El plan se comprueba y se regenera así:

```bash
python src/g7/plan_acciones.py --generar ../plan_nuevo.json
```

## De un episodio a una muestra

Una muestra une lo conocido al cierre de la hora *h* con lo que ocurrió en *h+1*:

| Parte | Contenido |
|---|---|
| Entrada | Los 24 cierres horarios hasta *h* y la consigna limitada que regirá en *h+1* |
| Respuesta | Los cuatro pasos de *h+1*: energía, entrada a los equipos, humedad, rocío, suministro, máximo de zona y estado |

La primera decisión útil es la de la hora 24. Un episodio de 72 h da 48 decisiones. Cada una acaba en uno de tres destinos:

| Destino | Cuándo |
|---|---|
| `muestra` | La respuesta es normal y el historial también |
| `respuesta_excluida` | En *h+1* hubo protección, recuperación, intervención, una curva fuera de dominio o falta de convergencia |
| `ventana_perdida` | El historial contiene una exclusión que solo se conoce al revisar después. Usarla sería dar al modelo un dato que en operación no tendría |

Una hora intervenida se conoce al momento, así que se conserva en el historial con una máscara. El ejemplo [05](../examples/05_muestras.py) recorre los tres casos.

## Control de calidad

| Control | Regla |
|---|---|
| Conciliación | API, SQL, ESO y MTR deben coincidir |
| Tamaños | Los 54 registros de ComponentSizes, dentro de 10⁻⁶ relativo frente a la referencia de su clima |
| Consignas | Dentro de 10⁻⁴ kg/s y 10⁻⁷ °C de lo ordenado |
| Causalidad | Al repetir las decisiones solo con los cierres permitidos deben salir las mismas |
| Convergencia | Si más del 5 % de las horas están afectadas, `SIN_RESOLVER` |
| Dominio | Agua de 5 a 10 °C, condensador de 17,78 a 46,11 °C y carga parcial de 0,1 a 1, con tolerancia de 10⁻⁶ |
| Cobertura | Por clima, canal, banda y nivel de carga: 24 h de 3 días, 12 subidas, 12 bajadas y 12 h a 300 kg/s |

Si falta cobertura no se añaden episodios. Se declara, y el selector no usa esas zonas.

## Evitar fugas

La traza Earth **se repite**: de sus 8.760 horas, solo 4.495 son distintas. Las horas 4.265 a 6.336 copian las horas 0 a 2.071, y las horas 6.567 a 8.759 copian las horas 2.072 a 4.264 (contando desde 0). Un reparto al azar pondría copias de la misma carga en entrenamiento y en prueba.

Por eso:

1. La unidad de reparto es un bloque de 4 días y las copias siguen a su bloque.
2. Cada hora lleva su hora de origen en [mapa_particion.csv](../src/mapa_particion.csv). Ningún origen aparece en dos particiones y las pruebas lo comprueban.
3. Cada muestra se forma dentro de un solo episodio y una sola partición.
4. Normalización, cobertura y soporte se ajustan solo con entrenamiento.
5. Las ventanas de prueba **no se han analizado y no se deben analizar** hasta sellar código, pesos y estadística. El mapa publica sus índices de hora, no sus valores.

Se declara un límite: un análisis descriptivo anterior usó la traza completa, con sus medias y extremos.

## Diccionario de datos

### Tablas publicadas

| Archivo | Columnas |
|---|---|
| `results/2026-11-29/Earth_bloques_120h.csv` | `bloque` (1–73); `minimo`, `media`, `maximo` de utilización, sin unidad |
| `results/2026-11-29/EPW_resumen_mensual.csv` | `estacion`; `mes`; `horas`; `temperatura_media_C` (°C); `humedad_relativa_media_pct` (%) |
| `results/2026-12-29/pilotos.csv` | `piloto`; energía de cada componente en GJ, horas 25–72; mínimos y máximos de entrada a equipos (°C), humedad (%), zona (°C), condensador (°C), carga parcial y condensación (kg/s) |
| `results/2026-12-29/transferencia.csv` | `clima`; `piloto`; `caudal_kg_s`; `intervalos` de 15 min; `seis_GJ`; `ventilador_torre_GJ` |
| `results/2026-12-29/resolucion.csv` | `ensayo`; `trayectoria` (A o B); `pasos_por_hora`; `intervalos`; energía por componente en GJ, 24 h |
| `results/2026-12-29/dimensionamiento.csv` | `magnitud`; `unidad`; `antes`; `despues`; `razon` |
| `results/2026-12-29/autoridad.csv` | `canal`; cambio pedido y respuesta medida en la hora 12; ventanas confirmadas y evaluadas |
| `src/mapa_particion.csv` | `hora` (0–8759); `dia` (1–365); `hora_de_origen`; `particion` |
| `src/plan/plan_acciones.json` | Días con su tipo de acción y objetivos, episodios con su orden, y versión del generador |

### Variables del controlador

[src/contrato/variables.md](../src/contrato/variables.md) define cada una: uso, unidad, instante, disponibilidad y agregación. Resumen de las entradas:

| Variable | Unidad | Tipo | Significado |
|---|---|---|---|
| `zone`, `supply`, `inlet` | °C | real | Temperatura de zona, de suministro y de entrada a los equipos |
| `cond_in`, `cond_out` | °C | real | Entrada y salida del condensador |
| `rh_inlet`, `dew` | %, °C | real | Humedad y rocío en la entrada a los equipos |
| `outdoor`, `wetbulb` | °C | real | Bulbo seco y húmedo exteriores |
| `cpu_W`, `secondary_W` | W | real | Potencia media de CPU y de la bomba secundaria |
| `set_air` | °C | real | Consigna de suministro aplicada |
| `desfase_it` | °C | real o ausente | Entrada a los equipos menos suministro del paso anterior |
| `sup` | — | cuatro textos | Estado del supervisor en cada paso |
| `intervenidos` | — | lista de 0 a 3 | Canales en manos del supervisor |
| `propuesta`, `limitada`, `aplicada` | kg/s, kg/s, °C, °C | cuatro reales | Consigna pedida, limitada y aplicada |
