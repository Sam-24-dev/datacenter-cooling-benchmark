# Protocolo científico, edición pública

Especificación completa de la comparación entre el RBC y el controlador híbrido. Es la edición pública y anonimizada del protocolo interno **v3.1**, fechado el 28/12/2026.

| | |
|---|---|
| Documento de origen | Protocolo de comparación v3.1 |
| SHA-256 del origen | `c323dd4024eb2df4b7fce50f5633349528b794f83d48575cd09c85b2f2d91d32` |
| Situación | Adoptado por el responsable del grupo según su declaración. El acta escrita está pendiente |
| Qué se quitó | Nombres de personas y de herramientas de asistencia, historial de versiones, rutas y operación interna del laboratorio |
| Qué no se cambió | Ninguna regla, número, umbral ni condición científica. La [tabla final](#correspondencia-con-el-original) dice dónde está cada sección |

> Adoptar el protocolo no autoriza a simular. Cada campaña necesita su propia autorización escrita.

Orden de los canales en todo el documento: aire (kg/s), condensación (kg/s), suministro (°C), agua (°C).

## 1. Pregunta

En la planta Xiao–You, con la misma información causal y las mismas restricciones, ¿cuánto cambia la energía de refrigeración al sustituir un RBC calibrado por un controlador con un único predictor Transformer–GRU, en Singapur y Guayaquil? ¿El cambio supera el umbral práctico de 1 %, queda dentro de ±1 % o es inconcluso? ¿Qué pasa con la exposición de los equipos (IT), el margen de zona, el seguimiento, los respaldos y el tiempo de decisión?

El ±1 % se fijó antes de entrenar. Las conclusiones valen para el modelo con cuatro pasos por hora y los escenarios evaluados.

## 2. Planta e interfaz

- La planta es la derivada en este repositorio, con cuatro pasos por hora (T = 4). Se dimensiona con `ITE_Set` = 1 y los días de diseño de Singapur en los dos climas. En el calentamiento, la API aplica la primera carga. En Guayaquil cambian solo EPW y STAT.
- Los dos controladores usan la API de Python de EnergyPlus 23.1.0. Solo cambia el módulo que decide.
- **Tamaños.** Cada episodio tendrá los 54 registros de ComponentSizes de su referencia: el piloto C1 para Singapur y T1 para Guayaquil. Se comparan tipo, nombre, descripción, unidad y número de ocurrencia. Para un valor de referencia *r* distinto de cero se exige |x − r| ≤ 10⁻⁶ |r|. Para r = 0 se exige x = 0. Un registro ausente, adicional, no finito o fuera de tolerancia invalida el control.
- **Constante del RBC.** En ambos climas se usa la potencia de diseño de la bomba secundaria de 118972,69276657389 W y la fracción 0,6. La frontera de decisión es 71383,61565994433 W. No sustituye a la referencia física de dimensionamiento.
- **Consignas.** En los pasos y canales sin intervención, la consigna limitada en doble precisión y la aplicada difieren como mucho en 10⁻⁴ kg/s y 10⁻⁷ °C. Los canales intervenidos se verifican contra la acción del supervisor. La acción de 32 bits se reproduce exactamente. Al decidir h+1 solo se conoce la consigna candidata limitada; las aplicadas hasta h son historial.

Límites, rampas y valores iniciales: [metodología](METODOLOGIA.md#1-planta-e-interfaz) y [umbrales.json](../src/g7/umbrales.json).

## 3. Episodio y traspaso

- Los episodios de comparación duran 72 h. En el dataset duran 24·D h, con D días según el apartado 6.1. Las primeras 24 h posteriores al calentamiento son contexto común. Desde el cierre de la hora 24 hasta el de la penúltima hora hay una decisión y una respuesta por hora. El calentamiento no forma parte del historial. No se cruzan límites de episodio ni de partición.
- **Horas 1–24, comunes.** La hora 1 usa 900 / 400 / 11 / 5,6. Cada hora suben suministro y agua 0,5 °C, hasta 15,5 °C (hora 10) y 8 °C (hora 6). Aire y condensación quedan fijos.
- La primera decisión propia se calcula al cierre de la hora 24 y rige desde el primer paso de la 25. Supervisor, historial y recuperaciones pendientes se heredan sin reinicio.
- Se comparan las 96 filas previas de cada rama: índices, estados y acciones iguales, y medidas dentro de tolerancia. Si difieren, el par no vale y la campaña se detiene. Una protección común registrada no excluye el par.
- **Resultado principal:** horas 25–72 (48 decisiones, 192 pasos), con toda la energía de protecciones y respaldos. Diagnósticos fijados antes: 25–32, 33–72 y 1–72.

## 4. Información

- **Permitida para decidir h+1, con cierres hasta h:** potencia media de CPU y de la bomba secundaria; temperaturas de zona, suministro, entrada IT, y entrada y salida del condensador; humedad y rocío de la entrada IT; bulbo seco y húmedo exteriores; estado del supervisor; consignas propias propuestas, limitadas, aplicadas e intervenidas. También el desfase entre la entrada IT de un paso y el suministro del anterior; si falta el dato previo, se marca ausente.
- **Prohibida:** Earth y todo derivado de la utilización, humedad exterior, fecha, hora del día, día de la semana, posición anual, nombre del clima, bloque o episodio, pronósticos y datos futuros.
- Potencia horaria = suma de los cuatro registros en J / 3600 s. Las medias horarias son de los cuatro pasos.
- El RBC usa sus dos últimos cierres y el híbrido hasta 24. El predictor recibe la consigna candidata ya limitada.
- **Pruebas exigidas antes de generar datos:** alterar las señales prohibidas o los registros posteriores al corte no cambia ni la entrada ni la decisión; y al reproducir las lecturas de los seis pilotos, el adaptador toma exactamente las mismas decisiones.

## 5. Partición

- Bloques de 4 días; las copias siguen a su bloque. Primeros días de cada bloque y de su copia:
  - **Prueba:** 5/183, 21/199, 37/215, 53/231, 73/251, 105/293, 109/297, 113/301, 149/337, 173/361.
  - **Validación:** 9/187, 13/191, 25/203, 45/223, 93/281, 117/305, 121/309, 133/321, 141/329, 153/341.
- Un único mapa por hora de origen, común a los dos climas: [mapa_particion.csv](../src/mapa_particion.csv).
- **Entrenamiento:** normalizadores, dataset y calibración del RBC. **Validación:** elegir el híbrido. **Prueba:** cerrada a todo análisis, incluido el modelo rápido, hasta sellar con SHA-256 el mapa, el código, las semillas, el RBC, los pesos, los normalizadores, las candidatas, el respaldo, el evaluador y la estadística, y hasta que el responsable la autorice.
- Antes del primer arranque se verifica que ninguna hora original ni sus copias atraviesan particiones, incluidas las del calentamiento, prefijos, historiales, respuestas y calibración. Se hace por identificadores, sin mirar los valores reservados. Cada muestra se forma dentro de un solo episodio y una sola partición. No se ajustan normalizadores, filtros, soporte ni hiperparámetros con la prueba.
- La memoria se reinicia entre episodios. Se declara que un análisis previo usó toda la traza.

## 6. Dataset

### 6.1 Calendario y acciones

- 25 episodios por clima, en días completos: 4608 h, de las que 4008 dan respuesta. Total: 8016 h con 50 arranques. Pares (día inicial, días):

  ```text
  (1,4)   (17,4)  (29,8)  (41,4)  (49,4)  (57,16) (77,16) (97,8)  (125,8)
  (137,4) (145,4) (157,16) (177,5) (195,3) (207,7) (219,3) (227,3) (235,15)
  (255,12) (267,13) (285,7) (313,7) (325,3) (333,3) (345,15)
  ```

- De los 167 días útiles por clima: 60 con seis objetivos aleatorios de 4 h, 59 con un objetivo aleatorio de 24 h y 48 de RBC, ocho por variante. Plan común a los dos climas, generador PCG64, semilla 72026. Orden del sorteo: permutación de los 167 días; primero RBC, luego los de 4 h y luego los de 24 h.
- Objetivos estratificados y equilibrados en tres bandas por canal: aire 900-1100-1300-1500; condensación 300-500-1200-2400; suministro 11-12,5-14-15,5; agua 5,6-7-8,5-10. En los de 24 h, al menos diez a 300 y diez a 2400 kg/s. Siempre con las rampas vigentes.
- El plan se congela con su huella antes de simular y se comprueba contra las rampas y las cuotas.
- **Orden de ejecución:** (1,4) en Singapur y Guayaquil, (57,16) en ambos, y después los 23 tramos restantes por día inicial creciente, en el mismo orden de climas. Los cuatro primeros pertenecen al conjunto de 50 y siguen las mismas reglas. No se ajustan cuotas ni acciones a la vista de sus resultados.

### 6.2 Lectura de cada episodio

- `VALIDO` exige finalización verificada del motor, el adaptador y el contenedor; integridad de la evidencia; calendario, cobertura de pasos, clima, tamaños, prefijo, causalidad, supervisor, consignas y conciliaciones correctos; y cero errores Severe o Fatal. Una protección, recuperación o infracción térmica medida durante la exploración se conserva y etiqueta: por sí sola no invalida. Una intervención que no reproduce el contrato sí.
- `NO_VALIDO` identifica una infracción comprobada del contrato técnico.
- `SIN_RESOLVER` identifica evidencia insuficiente, una incidencia sin localización inequívoca, un aviso nuevo relevante que no se pueda clasificar con las reglas congeladas o el exceso de exclusiones del apartado 6.3.
- `NO_VALIDO` y `SIN_RESOLVER` detienen la tanda.

### 6.3 Horas utilizables

- Se guardan todas las horas y todas las causas concurrentes. La elegibilidad de la respuesta se determina en h+1 y nunca se comunica al controlador en h.
- Se marca una hora si cualquiera de sus cuatro pasos tiene protección, recuperación, intervención, una curva activa de la enfriadora fuera de dominio o una incidencia de convergencia SimHVAC. Esta última marca también la hora siguiente si pertenece al episodio. Los intervalos son abiertos a la izquierda y cerrados a la derecha. Las repeticiones no duplican horas. Si no se puede localizar una incidencia o conciliar su total, el episodio queda `SIN_RESOLVER`.
- **Dominio de las curvas**, con límites inclusivos: agua de 5 a 10 °C, entrada del condensador de 17,78 a 46,11 °C y carga parcial de 0,1 a 1. Un argumento está fuera cuando supera su límite en más de 10⁻⁶, en su unidad. Se comprueba el valor antes del recorte interno del motor. Un dominio que no pueda verificarse se marca como desconocido y no cuenta como normal. La torre se trata en el apartado 9.
- **Porcentaje de SimHVAC** = 100 × horas únicas marcadas por SimHVAC o por ser la siguiente / (24·D). Incluye el prefijo y excluye el calentamiento. Si supera el 5 % sin redondear, el episodio queda `SIN_RESOLVER`. En 72 h, tres horas dan 4,17 % y cuatro dan 5,56 %. Es un criterio de calidad del dataset, no una prueba de fiabilidad numérica.
- Solo se ajustan predicciones y se cuentan cuotas y soporte con respuestas normales. Una infracción térmica sin otra causa de exclusión se conserva como respuesta adversa.
- Las exclusiones que se conocen al cierre, como las intervenciones, conservan su posición en el historial con una máscara, la misma que en operación. Si una exclusión solo se conoce al revisar después, se descarta la ventana cuyo historial la contiene, sin entregar esa etiqueta al modelo. No se unen horas separadas para simular continuidad. Las horas excluidas no ajustan normalizadores.
- En calibración, validación y prueba se retienen todas las horas y toda su energía.

### 6.4 Cobertura

- **Mínima por clima**, para cada canal, banda y nivel de carga: 24 h normales de al menos 3 días. Además, 12 subidas y 12 bajadas por canal y nivel, y 12 h a 300 kg/s por nivel.
- **Nivel de carga** = potencia media de CPU medida en h / 15000013,354752 W, con cortes en 0,40 y 0,57. Las bandas incluyen su extremo inferior y excluyen el superior, salvo la última. Los días se cuentan por fecha de origen, sin duplicarlos por aparecer en los dos climas. Fecha y clima solo organizan la auditoría.
- **Soporte** de una combinación: las cuatro bandas y el nivel de CPU a la vez, con cinco respuestas normales de dos días de origen distintos, usando el entrenamiento de ambos climas.
- Lo que no alcance su cuota en un clima se excluye de la selección predictiva en los dos. Vale para celdas, para el extremo de 300 kg/s y para el signo de cambio de un canal y nivel. El respaldo del RBC y el supervisor conservan sus reglas.
- No se añaden episodios por falta de cobertura: se declara.

### 6.5 Qué se guarda

Por hora: historia permitida hasta h; consigna propuesta, limitada, aplicada e intervenida; respuesta de h+1 con sus cuatro valores; energía de los seis componentes; relación de caudal de la torre; etiquetas; política que decidió y huella del episodio de origen. La utilización solo va en una tabla de auditoría aparte que el entrenamiento no lee.

## 7. RBC

- R1/R4 con salto de 8 °C, R2/R5 con 10 °C y R3/R6 hacia 300 kg/s. R1–R3 relajan +0,25 °C/h y R4–R6 +0,5 °C/h. Una sola variante para los dos climas.
- **Calibración** en entrenamiento, días iniciales 1, 66, 129 y 157, por clima.
- **Orden lexicográfico**, con sumas en las ocho ventanas y de menor a mayor: horas IT fuera de rango; °C·h de IT; horas con humedad fuera; horas con rocío fuera; pasos con cruce de zona; °C·h de zona; entradas en protección; pasos protegidos; pasos en recuperación; horas de mal seguimiento; °C·h de seguimiento.
- Entre las empatadas, menor energía media, con el mismo peso por ventana y clima. Si varias quedan a menos de 0,1 % de ese mínimo, la de menos cambios de consigna y, al final, el menor índice.

## 8. Controlador híbrido

- Un modelo para los dos climas, horizonte de 1 h. Candidatas: {−100, −50, 0, 50, 100} kg/s por caudal × {−0,5, −0,25, 0, 0,25, 0,5} °C por temperatura, más la propuesta del RBC y mantener. Se limitan y se quitan duplicadas.
- **Elegible** si tiene soporte y cumple lo previsto: IT 18–27 °C, humedad ≤ 50 %, rocío −9 a 15 °C, máximo de zona < 29 °C y exceso de suministro ≤ 0,3 °C.
- Se elige la menor energía prevista; en empate, el menor cambio normalizado y luego el orden de los canales.
- Si no hay elegibles, la predicción no es finita o pasan 1000 ms, decide el RBC calibrado y se registra la causa. El plazo se comprueba antes de validar.
- En cada decisión se guardan candidatas, soporte, predicciones, descartes, elección, propuesta del RBC, respaldo, intervención y tiempos. Se publica en cuántas horas decidió el híbrido y en cuántas su acción fue distinta de la del RBC. Si nunca lo fue: «sin contraste efectivo de acciones».
- Antes de consultar la validación se congelan arquitectura, semillas, normalización, pérdida, método de selección, desempate y política de respaldo.

## 9. Análisis

- d = 100 × (E_RBC − E_híbrido) / E_RBC, con los seis componentes. Media de las dos ventanas de cada bloque; n = 10 por clima. No se juntan climas ni se añaden bloques.
- Student con 9 grados de libertad. **Superioridad del híbrido:** IC95 por encima de +1 %. **Del RBC:** IC95 por debajo de −1 %. **Equivalencia:** IC90 dentro de ±1 %. En otro caso, inconcluso. Con pares incompletos o desviación nula se describe sin clasificar.
- Potencia para una diferencia real de 0,3 puntos: 99 %, 64 % o 24 % si la desviación entre bloques es 0,5, 1,0 o 1,5. Son escenarios teóricos que suponen independencia y normalidad.
- **Torre.** YorkCalc admite de 0,75 a 1,25 del caudal calibrado por celda. El original estimaba relaciones de 0,186 a 300 kg/s, 0,248 a 400 y 0,744 a 2400, por confirmar: toda la envolvente fuera, sin aviso del motor. La adenda propuesta da los valores comprobados.
  - Se clasifica por clima con seis componentes y con cinco, cada uno con su propio denominador. Si las clases difieren, se informa «dependiente de la torre» y no se afirma superioridad ni equivalencia en ese clima. Si coinciden, se informa la clase común dentro del simulador. Restar el ventilador conserva los efectos indirectos de la torre. Que coincidan no demuestra validez física.
  - Se documentan por paso el caudal real, las celdas activas y el caudal calibrado. Los pasos con incumplimiento comprobado se marcan `FUERA_DE_DOMINIO` y los que no se pueden comprobar, `DOMINIO_NO_COMPROBADO`.
- **Condensación.** Todo ahorro se descompone por componente y se indica cuánto viene de la bomba de condensación y de la torre.
- **Condición térmica**, por ventana emparejada y con deterioro admitido **cero**:
  - Exposición IT: horas y °C·h fuera de 18–27 °C; horas con humedad > 50 %; horas con rocío fuera de −9 a 15 °C.
  - Margen de zona: intervalos con máximo ≥ 29 °C; °C·h sobre 29; entradas en protección; pasos protegidos y en recuperación.
  - Seguimiento, aparte: horas con suministro > 0,3 °C sobre la consigna y su suma.
- Si empeora la exposición IT o el margen de zona, no se afirma superioridad conjunta. La equivalencia conjunta exige que no empeoren en ninguna dirección. El seguimiento se informa siempre y no anula el resultado energético.
- En ningún caso se elige una regla usando la prueba. Una incidencia SimHVAC se informa con su par. Un error severo hace `NO_VALIDO` el ensayo.

## 10. Expectativa previa

**Estimación con un modelo rápido, no resultado.** En las 20 ventanas de validación, el menor consumo encontrado ahorra de 0,44 a 0,54 % frente a R3 y de 0,21 a 0,24 % frente a R6. No es una cota demostrada. Se espera un margen estrecho y no se descarta ningún resultado.

## 11. Transferencia entre climas: terminada

Días 66–68, prefijo común. Desde la hora 25: aire 900, suministro 15,5 y agua 8.

| Horas 25–72 | C1 | T2 | T1 | T3 |
|---|---:|---:|---:|---:|
| Clima | Singapur | Singapur | Guayaquil | Guayaquil |
| Condensación (kg/s) | 400 | 300 | 400 | 300 |
| Total con torre (GJ) | 516,545 | 511,574 | 517,450 | 512,539 |
| Total sin torre (GJ) | 513,520 | 509,592 | 514,543 | 510,624 |
| Cambio con / sin torre | | −0,962 / −0,765 % | | −0,949 / −0,762 % |

- Se admite 300 kg/s como mínimo común **del simulador** para continuar el diseño. La evidencia comprende cuatro pilotos de los mismos tres días, con carga alta y agua a 8 °C. No establece la seguridad de una instalación real ni el comportamiento a 10 °C o con otras cargas.
- Los 192 intervalos mantuvieron la carga parcial de la enfriadora en 0,25. La salida máxima del condensador pasó de 39,62 a 43,01 °C. La reducción procede casi por completo de la bomba de condensación y de la torre, que aporta el 20,96 % en Singapur y el 20,21 % en Guayaquil. No contrasta controladores.
- T1 se ejecutó dos veces y fue idéntico en los 288 pasos. Es el dato que respalda comparar ramas ejecutadas por separado.

## 12. Campañas y presupuesto

- Cada campaña necesita una autorización escrita, de un solo uso, que identifica el plan, el orden, el evaluador y el máximo de arranques.
- Toda llamada efectiva al motor consume un arranque, aunque el episodio quede incompleto. Un registro único, solo de adición, anota reserva, inicio, fin y lectura. Si hay un intento incierto, no se lanza nada.
- Cada episodio se valida al terminar, antes de reservar el siguiente. `NO_VALIDO` y `SIN_RESOLVER` suspenden la campaña. No hay reintentos automáticos.
- Se continúa desde el primer episodio pendiente, sin repetir los válidos ni elegir resultados. Máximo de cinco reanudaciones autorizadas por campaña.
- **Reserva técnica:** hasta cinco arranques en total, solo para reemplazar un episodio perdido por un fallo externo probado. Se prohíbe reemplazar por resultado desfavorable, protección, baja cobertura, fallo del controlador o cambio metodológico.

| Etapa | Arranques |
|---|---:|
| Transferencia | 4 (terminada) |
| Dataset | 50 |
| Calibración del RBC | hasta 48 |
| Validación del híbrido | hasta 20 |
| Prueba | 80 |
| Reserva técnica | hasta 5 |
| **Total** | **hasta 207** |

Son techos contables, no autorizaciones. Con los 26 arranques anteriores a la transferencia, el máximo histórico sería 233.

## 13. Orden

Transferencia (terminada) → dataset → calibración → selección en validación → sellado → prueba → artículo. Ningún paso es automático.

## Propuesta pendiente: adenda 1, revisión B

**No está adoptada.** Tiene revisión técnica favorable y espera la decisión escrita del responsable. SHA-256 del documento: `920ff087ec40961cb2e0b10a40c5a09acf1335007d021b6b863ce83c4ac45e61`. Propone:

| Tema | Propuesta |
|---|---|
| R3 y R6 | Proponen 300 kg/s en cada decisión y los limita la rampa común de 100 kg/s por hora |
| R4 a R6 | Los 0,5 °C/h se aplican a las relajaciones de suministro y agua. La subida por humedad sigue en 0,25 °C |
| Lecturas | Lo que se compara y no cuadra es `NO_VALIDO`; lo que falta o no se puede leer, `SIN_RESOLVER`. Si hay de ambas, manda `NO_VALIDO` |
| Avisos | Todo aviso nuevo deja el episodio `SIN_RESOLVER`, salvo los conocidos de bulbo, aproximación y rango de la torre y los de SimHVAC |
| Torre | Una celda hasta unos 538 kg/s. Relaciones de 0,187 a 300 kg/s, 0,249 a 400 y 0,746 a 2400 |
| Tandas | Cuatro episodios, auditoría y nueva autorización para los 46 restantes |
| Defecto del programa propio | Si falla el evaluador, se corrige y se reevalúa sin repetir. Si falla el adaptador, hasta dos repeticiones en la primera tanda |
| Presupuesto | Hasta 209 arranques; máximo histórico, 235 |

El código publicado **ya implementa** las interpretaciones de variantes, lecturas, avisos y torre de esta propuesta. Si no se adoptara, habría que revisarlo antes del dataset.

## Correspondencia con el original

| Sección del original | Aquí | Tratamiento |
|---|---|---|
| Encabezado y 0. Cambios respecto a la versión anterior | Ficha inicial | Resumido: historial interno y nombres |
| 1. Pregunta | 1 | Íntegra en contenido |
| 2. Planta e interfaz | 2 | Íntegra en contenido |
| 3. Episodio y traspaso | 3 | Íntegra en contenido |
| 4. Información | 4 | Íntegra en contenido |
| 5. Partición | 5 | Íntegra en contenido |
| 6.1 a 6.5 Dataset | 6.1 a 6.5 | Íntegras en contenido |
| 7. RBC | 7 | Íntegra en contenido |
| 8. Híbrido | 8 | Íntegra en contenido; incluye la congelación previa que el original repite en 9 |
| 9. Análisis | 9 | Íntegra en contenido |
| 10. Expectativa previa | 10 | Íntegra en contenido |
| 11. Transferencia | 11 | Íntegra en contenido |
| 12. Campañas y presupuesto | 12 | **Resumida:** se omite la operación del contenedor, los recibos y la conciliación |
| 13. Orden | 13 | Íntegra |
| 14. Pendiente en el código | [Estado](CHECKPOINT.md) | Ya implementado; se sustituye por el estado actual. El contrato de variables está en [variables.md](../src/contrato/variables.md) |

Con la huella del origen, quien tenga el documento interno puede comprobar que es el mismo.
