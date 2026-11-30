# Diseño metodológico

El artículo compara dos estrategias: RBC con realimentación y un único controlador predictivo Transformer–GRU. Se utilizará una planta de referencia común y dos escenarios climáticos. No se presupone un resultado favorable a ninguna estrategia.

![Diagrama de fases de la metodología](figures/metodologia.png)

## A. Preparación del entorno de simulación

1. Adquirir y verificar las fuentes; registrar versiones y huellas.
2. Caracterizar Earth y los EPW; verificar rangos, valores ausentes y unicidad temporal de los registros climáticos. Mantener los datos horarios y documentar las repeticiones de Earth.
3. Preparar EnergyPlus/Sinergym y ejecutar una prueba preliminar de 24 h en Singapur. Comprobar actuadores, consignas aplicables, puntos térmicos y medidores de refrigeración.
4. Fijar los límites y las condiciones experimentales cuando se disponga de evidencia de la planta.

## B. Desarrollo de los controladores

RBC: definir reglas; implementar la decisión por mediciones; aplicar consignas; actualizar el estado por realimentación; comprobar las protecciones.

Transformer–GRU: generar datos simulados variando consignas, preparar las series y separar cronológicamente entrenamiento, validación y prueba sin fugas. Ajustar el preprocesamiento únicamente con entrenamiento. Entrenar y seleccionar la configuración mediante validación; congelarla y calcular MAE/RMSE en prueba. Integrar el predictor en una política que evalúe consignas y seleccione la de menor energía prevista entre las que satisfagan los límites térmicos estimados. Si no hay una acción válida, utilizar RBC como respaldo. Verificar la realimentación.

El tamaño de ventana, arquitectura concreta, horizonte, variables, umbrales y frecuencia todavía no están fijados: se concretarán tras validar la planta.

## C. Evaluación experimental

Ejecutar por separado las cuatro combinaciones de estrategia y clima con condiciones equivalentes dentro del mismo clima. Registrar estado, acciones, temperaturas, electricidad de refrigeración, tiempo de decisión y activaciones del respaldo; conservar configuración y semillas si corresponde. Los periodos de evaluación final no se utilizarán para ajustar el modelo ni las reglas.

## D. Análisis de datos y resultados

Calcular energía de refrigeración acumulada en kWh sin duplicar medidores; duración y magnitud de incumplimientos térmicos; tiempos de decisión en milisegundos. Mantener unidades y punto de medición. Diferenciar temperatura de zona de temperatura de entrada a servidores. Reportar las mediciones por estrategia y clima; reservar interpretación y contraste para la discusión.

Estado: las caracterizaciones de A están disponibles; la verificación de la planta y las fases B–D experimentales siguen pendientes.
