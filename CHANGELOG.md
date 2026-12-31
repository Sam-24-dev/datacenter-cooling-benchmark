# Cambios

Los cortes de resultados conservan su fecha y no se reescriben. Los cambios de esta lista son del repositorio.

## Sin publicar · 31/12/2026

### Añadido

- Código científico: RBC con seis variantes, supervisor, adaptador de EnergyPlus, evaluador, plan del dataset, partición y constructor de muestras.
- Programas para descargar y comprobar los originales, derivar la planta exacta de los pilotos, preparar las entradas de un episodio y diagnosticar el entorno.
- Ocho ejemplos con su salida esperada.
- Verificación con un solo comando y pruebas con datos sintéticos.
- Resultados agregados de los pilotos (corte del 29/12/2026).
- Edición pública del protocolo, documentación de datos, limitaciones, reproducción del artículo y glosario.
- README en inglés, guías para contribuir, revisar y trabajar con asistentes de IA, y aviso de terceros.
- Flujo de GitHub Actions que solo se lanza a mano, una vez esté en `main`. No se ha ejecutado.

### Corregido

- El estado del proyecto decía que EnergyPlus no se había ejecutado. Era cierto el 29/11/2026 y se conserva como histórico.
- El evaluador reconoce los avisos del motor en sus formas reales: temperaturas de dos cifras y negativas, recurrencias en °C y detalles de convergencia.
- La evidencia privada de los pilotos se puede verificar desde otra ruta y otro equipo, también en Windows. Antes hacían falta las rutas absolutas del laboratorio.
- La comprobación de originales mira dentro de los ZIP climáticos, no conserva descargas sin verificar y distingue informar de exigir que esté todo. Rechaza un EPW repetido dentro de un ZIP y no da por buena una carpeta con otra copia incorrecta del mismo ZIP o de la traza.
- La carga de diseño se explica con sus cuatro valores. Se atribuía a 0,45 un dimensionamiento que se hizo con 0,3577.
- Instrucciones separadas para revisar una propuesta, reproducir `main` y reproducir un commit citado.
- La caracterización completa desde la traza Earth original, que estaba pendiente, ya está comprobada.

### Conocido

- 18 formatos de detalle de convergencia no se reconocen y dejarían un episodio sin resolver. Véase [limitaciones](docs/LIMITACIONES.md#avisos-del-motor).

## 29/11/2026

- Primera publicación: metodología, caracterización de la carga y los climas, figuras y receta preliminar del contenedor.
