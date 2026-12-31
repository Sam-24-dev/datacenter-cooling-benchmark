# Limitaciones

Hasta dónde valen los resultados y qué no se puede concluir de ellos.

## Qué no dice este trabajo todavía

- No hay comparación entre controladores, ni ahorro, ni superioridad del híbrido. El dataset tiene 0 de 50 episodios.
- El contraste de 400 a 300 kg/s mide una consigna fija en 48 h de cuatro pilotos. No contrasta controladores.
- No hay validación frente a un centro de datos real. Todo ocurre dentro del modelo de EnergyPlus.

## La planta

| Límite | Consecuencia |
|---|---|
| **Torre fuera de dominio.** YorkCalc admite una relación de caudal de 0,75 a 1,25. A 300 y 400 kg/s se opera con una celda a 0,19 y 0,25 | Los 288 pasos de los seis pilotos quedan fuera. EnergyPlus recorta la entrada y sigue sin avisar. La energía se informa siempre con y sin el ventilador de torre. Restarlo no elimina el efecto indirecto sobre la enfriadora |
| **Enfriadora sobredimensionada.** La de referencia es de 50 MW térmicos | Trabajó todos los intervalos en su descarga mínima (carga parcial 0,25). Lo medido no se extiende a otros regímenes |
| **Dimensionamiento.** Se usa la carga publicada y los días de diseño de Singapur en los dos climas | La planta de Guayaquil no está dimensionada para Guayaquil. Es deliberado: así solo cambia el clima |
| **300 kg/s** | Es una acción del simulador, no una recomendación para una instalación |
| **Temperatura de suministro** | Tiene autoridad incompleta: en el ensayo de autoridad se movió 0,727 °C de los 1,497 °C pedidos |

## La numérica

- La fiabilidad numérica para comparar estrategias está declarada como `NUMERICALLY_INCONCLUSIVE`.
- Entre 4 y 12 pasos por hora, el contraste entre dos trayectorias difiere 0,302 GJ, dentro del límite de 0,429 GJ. Son dos trayectorias de un día. **No demuestran convergencia.**
- En ese contraste, pasar de 4 a 12 pasos cambió el resultado unos 0,15 puntos porcentuales (de −2,122 % a −2,273 %). El umbral del estudio es de 1 punto, pero el margen que se espera frente al RBC es de 0,2 a 0,5. El resultado final deberá interpretarse con esa incertidumbre.
- La repetición de un piloto fue idéntica en sus 288 pasos. Demuestra que el cálculo es determinista en ese equipo, no que sea exacto.
- Los decimales de las tablas sirven para reproducir el cálculo. No indican precisión física.

## El clima y la carga

- Un año típico por ciudad. No hay variabilidad entre años ni eventos extremos.
- Una sola traza de carga, que además se repite: 4.495 horas distintas de 8.760. Los diez bloques de prueba no son una muestra de cargas independientes.
- Los pilotos de transferencia cubren los mismos tres días en los dos climas.

## Avisos del motor

El evaluador reconoce los avisos de EnergyPlus por su texto completo. Un aviso que no conoce deja el episodio en `SIN_RESOLVER` y detiene la campaña.

**Hay un caso conocido sin cubrir.** Para la falta de convergencia (`SimHVAC`) se identificaron 45 formatos de línea de detalle en la biblioteca de EnergyPlus 23.1.0. El evaluador reconoce 27. Los otros 18 empiezan por «Node named» y no los reconoce.

| Pregunta | Respuesta |
|---|---|
| ¿Cuándo pasaría? | Si un subpaso supera 20 iteraciones y el motor escribe el detalle de los nodos |
| ¿Qué ocurriría? | Un falso rechazo: el episodio queda `SIN_RESOLVER`. Nunca se acepta algo indebido |
| ¿Ha pasado? | No en los seis pilotos: 3 iteraciones en los 2.073 subpasos y ningún aviso. El dataset recorrerá condiciones más variadas |
| ¿Se pierde el episodio? | La evidencia se conserva. La adenda propuesta prevé corregir el evaluador y releerla sin repetir la simulación |

No se incluye ningún parche experimental para esos 18 formatos.

## El diseño

- El modelo de predicción aún no tiene fijadas sus capas, su pérdida ni sus semillas.
- No se incluye una alternativa predictiva más simple. El estudio no podrá decir si hacía falta un Transformer–GRU, solo cómo se comporta frente al RBC.
- Una estimación previa sugiere un margen disponible menor de 1 %. Un resultado inconcluso es posible y se publicaría igual.
- Un análisis descriptivo anterior usó la traza completa. No se miraron los resultados de las ventanas de prueba.

## La reproducción

- Los pilotos se ejecutaron en un solo equipo. Nadie los ha repetido fuera.
- El código publicado es posterior al que ejecutó los pilotos: se amplió para el dataset. Al releerlos, da las mismas mediciones, pero no se ha vuelto a ejecutar con el motor.
- El adaptador ampliado no ha corrido nunca con EnergyPlus real. Solo con el motor simulado de las pruebas.
