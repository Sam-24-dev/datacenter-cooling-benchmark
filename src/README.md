# Implementación científica futura

No existe todavía una implementación verificada de los controladores propios. Esta carpeta documenta la separación prevista, no contiene modelos ficticios.

- `plant/`: adaptador EnergyPlus/Sinergym e inventario de actuadores y medidores, tras validar la planta.
- `controllers/rbc/`: reglas, realimentación y pruebas.
- `controllers/transformer_gru/`: arquitectura, preparación de datos, entrenamiento, validación, prueba e inferencia.
- `controllers/policy/`: selección de consignas y respaldo.
- `metrics/`: indicadores energéticos, térmicos y tiempo de decisión.

Crear código y tests cuando se disponga de las interfaces reales. Mantener separados los módulos propios y las dependencias de terceros, y documentar sus licencias.
