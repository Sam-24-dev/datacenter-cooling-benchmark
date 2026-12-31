# Glosario

## Planta y refrigeración

| Término | Significado |
|---|---|
| Bulbo húmedo | Temperatura que alcanza el aire al evaporar agua. Limita lo que puede enfriar una torre |
| COP | Calor retirado entre electricidad consumida por la enfriadora |
| CRAH | Unidad que enfría el aire de la sala con agua fría |
| Condensación | Lazo de agua que lleva el calor de la enfriadora a la torre |
| Consigna | Valor que se le pide a un equipo |
| Enfriadora | Máquina que enfría el agua del lazo |
| Envolvente | Rango permitido de cada consigna |
| PLR | Carga parcial de la enfriadora: carga entre capacidad disponible |
| Rampa | Cambio máximo de una consigna en una hora |
| Rango y aproximación | En la torre: lo que se enfría el agua, y lo que le falta para llegar al bulbo húmedo |
| Salto térmico del condensador | Diferencia entre la temperatura de salida y la de entrada |
| Seis componentes | Enfriadora, ventilador CRAH, bombas primaria, secundaria y de condensación, y ventilador de torre |
| YorkCalc | Correlación con la que EnergyPlus calcula la torre |

## Simulación

| Término | Significado |
|---|---|
| ComponentSizes | Tabla de EnergyPlus con el tamaño calculado de cada equipo |
| DDY | Archivo con los días de diseño de un lugar, usados para dimensionar |
| EMS | Lenguaje interno de EnergyPlus. Aquí aplica las consignas y la protección de la planta |
| EPW, STAT | Clima horario de un año típico y sus estadísticas |
| epJSON | Formato JSON de los modelos de EnergyPlus |
| ESO, MTR, SQL, ERR | Salidas del motor: variables, medidores, base de datos y avisos |
| Subpaso | División que hace el motor dentro de un paso de 15 min |
| TMYx | Año meteorológico típico publicado por Climate.OneBuilding |

## Control y aprendizaje

| Término | Significado |
|---|---|
| Causalidad | Decidir solo con lo ya medido, nunca con datos futuros |
| Cierre horario | Resumen de lo medido en una hora completa. Es lo que ve el controlador |
| GRU | Red recurrente que resume una secuencia |
| Híbrido | El controlador que elige consignas con el predictor Transformer–GRU |
| MAE, RMSE | Errores medios de predicción. Evalúan el predictor, no el controlador |
| RBC | Controlador por reglas |
| Respaldo | Cuando el híbrido no puede decidir, decide el RBC |
| Soporte | Que los datos de entrenamiento contengan combinaciones parecidas a la propuesta |
| Supervisor | Módulo común que aplica rampa y envolvente y gestiona la protección |
| Transformer | Red que pondera qué partes del historial importan |

## Diseño del estudio

| Término | Significado |
|---|---|
| Bloque | Cuatro días consecutivos de la traza que siempre van juntos en la misma partición |
| Episodio | Una simulación continua con su prefijo |
| Hora de origen | Hora de la traza de la que procede una hora repetida |
| IC95, IC90 | Intervalos de confianza del 95 % y del 90 % |
| Piloto | Ensayo de puesta en marcha. No forma parte de la comparación |
| Prefijo | Primeras 24 h, iguales para los dos controladores |
| `VALIDO`, `NO_VALIDO`, `SIN_RESOLVER` | Lectura de un episodio: cumple, incumple, o no hay prueba suficiente |
| `NUMERICALLY_INCONCLUSIVE` | No está demostrado que los errores numéricos sean pequeños frente a las diferencias que se quieren medir |

## Identificadores que verás en el código

`C1`–`C3` y `T1`–`T3` son los seis pilotos. `R1`–`R6` son las variantes del RBC. `D001_SGP` es el episodio del dataset que empieza el día 1 en Singapur. Las siglas `F2`–`F9` son fases internas y solo importan para la [trazabilidad](TRAZABILIDAD.md).
