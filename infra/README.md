# Infraestructura de simulación (pendiente de ejecución)

`Dockerfile.runtime` conserva la receta V2 sin modificaciones. `requirements-probe.in` es un inventario preliminar de dependencias, no un lockfile definitivo ni un entorno probado. El runtime no contiene EnergyPlus ni Sinergym. No se ejecuta automáticamente al clonar.

Antes de construir, continuar el checkpoint F2A/F2B con el entorno WSL2 del equipo. Registrar digest de la imagen base, versiones apt y resolución de dependencias. La etiqueta `ubuntu:22.04` y los paquetes apt son variables. Revisar el acceso a fuentes y permisos antes de descargar componentes. No copiar configuraciones de agentes, archivos de credenciales ni rutas del equipo. La receta requiere una validación real y no garantiza reproducibilidad binaria.
