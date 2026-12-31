# Publicación, derechos y cita

## Situación de la licencia

**Este repositorio no tiene licencia.** Mientras no la tenga, se puede leer y citar, pero no reutilizar ni redistribuir. Elegirla corresponde a quienes tienen la autoría, no a quien mantiene el repositorio.

La autoría de las transformaciones del grupo no implica autoría ni licencia sobre las fuentes originales. Que una fuente sea pública no equivale a permiso para redistribuirla.

## Qué se incluye y qué no

| Material | Decisión | Motivo |
|---|---|---|
| Código propio de controladores, adaptador, evaluador, plan y muestras | Se incluye | Trabajo del grupo. [Procedencia](../src/procedencia.json) archivo por archivo |
| Programa que deriva la planta | Se incluye | Describe cambios y lee el original de cada usuario. No contiene la planta |
| Agregados de pilotos, carga y clima, y figuras | Se incluyen | Transformaciones del grupo, con atribución. No hay registros horarios |
| Mapa de partición y plan | Se incluyen | Índices de hora y consignas propias, sin valores de la carga |
| Coeficientes de YorkCalc y textos de avisos de EnergyPlus | Se incluyen con su licencia | [Aviso de terceros](../THIRD_PARTY_NOTICES.md) |
| Nombres de objetos y señales de la planta | Se incluyen | Identificadores necesarios para leer las salidas |
| Planta de referencia y derivada, y sus curvas | No | De terceros, sin licencia explícita |
| Traza Earth, EPW, STAT y DDY | No | Sin permiso de redistribución verificado |
| SQL, ESO y registros por paso | No | Volumen y contenido de terceros |
| EnergyPlus | No | Se obtiene del proyecto oficial |
| Lanzador, autorizaciones y revisiones | No | Operación interna |

Las condiciones de cada fuente externa están en [data/README.md](../data/README.md#condiciones-de-uso).

## Como citar

Mientras no haya una versión publicada con DOI:

> Grupo 7, ESPOL (2026). *datacenter-cooling-benchmark: control convencional y predictivo para refrigerar un centro de datos simulado* [software]. Commit `<commit completo>`. https://github.com/Sam-24-dev/datacenter-cooling-benchmark

El commit se obtiene con `git rev-parse HEAD`. La lista de autores, sus identificadores y el DOI se añadirán en un `CITATION.cff` cuando el equipo los confirme. Aquí no se inventan.

Si usas la planta o la carga, cita también a Xiao y You; si usas el clima, a Lawrie y Crawley. Las referencias están en el [README](../README.md#referencias).

## Versiones

| Momento | Etiqueta prevista | Para qué |
|---|---|---|
| Corte publicado y revisado por el equipo | `v0.2.0` | Referencia del avance |
| Dataset cerrado | `v0.3.0` | Fijar datos y código de calibración |
| Todo sellado, antes de abrir la prueba | `v0.4.0` | Demostrar que nada cambió después |
| Envío del artículo | `v1.0.0` | La versión que cita el artículo |

- El artículo citará la etiqueta **y** el commit completo. Las etiquetas pueden moverse; un commit no.
- Cada etiqueta exige `python scripts/verificar.py` sin fallos y una entrada en [CHANGELOG](../CHANGELOG.md).
- Con licencia y autoría confirmadas, una versión puede archivarse en Zenodo para obtener un DOI. Hoy no se ha creado nada allí.

Las etiquetas son una propuesta: todavía no existe ninguna.

## Antes de añadir material

1. Confirmar los derechos del archivo concreto y conservar sus avisos.
2. No publicar datos personales, claves, rutas de equipos, capturas ni registros internos.
3. No publicar análisis de las ventanas reservadas para prueba.
4. Revisar también el historial de Git, no solo el árbol final.
