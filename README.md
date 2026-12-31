# Control convencional y predictivo para refrigerar un centro de datos simulado

*[English version](README.en.md)*

Banco de pruebas reproducible para comparar dos formas de controlar la refrigeración de un centro de datos sobre la misma planta de EnergyPlus: un controlador por reglas (RBC) con realimentación y un controlador que elige consignas con un predictor Transformer–GRU, en Singapur y Guayaquil.

ESPOL · Metodología de la Investigación en Computación · Grupo 7 · II PAO 2026

> **Estado al 31/12/2026.** La planta se simula, se mide y se controla. El RBC, el supervisor y el evaluador están programados y probados. **El dataset tiene 0 de 50 episodios, el predictor no está entrenado y todavía no hay comparación entre controladores. No se afirma ningún ahorro.**

## La pregunta

¿Cuánto cambia la energía de refrigeración al sustituir un RBC calibrado por un controlador con un único predictor híbrido? Se considera relevante un cambio mayor que ±1 %. También se miden la exposición térmica de los equipos y el tiempo de decisión.

## Cómo funciona

```mermaid
flowchart LR
    E["Carga Earth<br/>y clima"] --> P["Planta<br/>EnergyPlus 23.1"]
    P -->|"cierres horarios medidos"| C{"Controlador"}
    C --- R["RBC<br/>(implementado)"]
    C -.- H["Transformer–GRU<br/>(diseñado, sin entrenar)"]
    C -->|"consigna propuesta"| S["Supervisor común<br/>rampas, límites, protección"]
    S -->|"cada 15 min"| P
    P --> V["Evaluador<br/>energía, térmica, validez"]
```

Los dos controladores ven las mismas señales y pasan por el mismo supervisor. Solo cambia quién decide. Más detalle en la [arquitectura](docs/ARQUITECTURA.md).

## Resultados disponibles

| Resultado | Valor | Qué es |
|---|---|---|
| Bajar la condensación de 400 a 300 kg/s, Singapur | −0,962 % (−0,765 % sin ventilador de torre) | Medido en simulación, 48 h |
| Lo mismo en Guayaquil | −0,949 % (−0,762 %) | Medido en simulación, 48 h |
| Resolución temporal | 4 pasos por hora; con 1 paso el contraste cambia 1,322 GJ y el límite era 0,404 GJ | Medido en simulación |
| Carga Earth | 8.760 h, utilización media 0,4963 | Descriptivo |
| Climas | Singapur 27,95 °C y 81,51 %; Guayaquil 26,01 °C y 74,86 % | Descriptivo |

El primer resultado es el efecto de cambiar **una consigna fija**, con la torre fuera del dominio de su correlación. No es ahorro de un controlador ni superioridad del híbrido. La fiabilidad numérica para comparar estrategias sigue como no concluyente. Todas las tablas están en [results](results/README.md) y todos los límites en [LIMITACIONES](docs/LIMITACIONES.md).

## Instalación rápida

Se necesita Git y Python 3.11 o posterior. No hacen falta Docker, GPU, EnergyPlus ni datos externos.

> Estos comandos bajan `main`. **Si revisas un pull request o buscas la versión que cita un artículo, necesitas otra copia:** los tres casos están en [primeros pasos](docs/EMPEZAR.md#elegir-la-copia-correcta).

Windows PowerShell:

```powershell
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git
cd datacenter-cooling-benchmark
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\verificar.py
```

Linux o WSL (en Ubuntu puede hacer falta `sudo apt install python3-venv`):

```bash
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git
cd datacenter-cooling-benchmark
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verificar.py
```

El último comando tarda entre 4 y 8 minutos y debe acabar con `0 FAIL, 0 ERROR`. Los `NOT_RUN` son comprobaciones que necesitan el laboratorio u otro sistema operativo, y cada uno explica por qué. **Nada arranca una simulación al clonar, instalar o probar.**

Para ver el control en acción sin esperar, con el Python del entorno (`.\.venv\Scripts\python.exe` en Windows):

```bash
.venv/bin/python examples/07_lazo_completo.py
```

## Qué se puede reproducir

| Parte | Estado | Qué hace falta |
|---|---|---|
| Figuras, tabla de energía, plan del dataset y pruebas | Reproducible y verificado | Este repositorio |
| Caracterización completa desde los originales | Reproducible y verificado | Descargar los originales |
| Planta exacta de los pilotos y carpeta de entradas | Reproducible y verificado, byte a byte | Descargar los originales |
| Volver a medir los seis pilotos desde sus salidas | Verificado con una copia trasladada de la evidencia | Evidencia privada del laboratorio, que no se distribuye |
| Repetir una simulación | Documentado, sin verificar fuera del laboratorio | EnergyPlus 23.1.0 en Linux y un contenedor propio |
| Dataset, entrenamiento y comparación | Pendiente | — |

La [guía de reproducción](docs/REPRODUCIBILIDAD.md) da los comandos y la salida esperada.

## Estructura

| Carpeta | Contenido |
|---|---|
| [src](src/README.md) | Código científico: controladores, supervisor, evaluador, plan y muestras |
| [examples](examples/README.md) | Ocho ejemplos cortos con su salida esperada |
| [scripts](scripts/README.md) | Verificar, diagnosticar, conseguir fuentes, derivar la planta y redibujar |
| [tests](tests/README.md) | Pruebas con datos sintéticos y regresión opcional con evidencia privada |
| [results](results/README.md) | Tablas y figuras de cada corte |
| [data](data/README.md) | Origen, huellas y condiciones de los datos externos |
| [infra](infra/README.md) | Entorno de simulación |
| [experiments](experiments/README.md) | Matriz de casos y campañas pendientes |
| [docs](docs) | Documentación |

## Documentación

- **Empezar:** [primeros pasos](docs/EMPEZAR.md) · [glosario](docs/GLOSARIO.md)
- **Ciencia:** [metodología](docs/METODOLOGIA.md) · [protocolo completo](docs/PROTOCOLO.md) · [datos y muestras](docs/DATOS.md) · [limitaciones](docs/LIMITACIONES.md)
- **Reproducir:** [guía](docs/REPRODUCIBILIDAD.md) · [figuras y tablas del artículo](docs/REPRODUCIR_ARTICULO.md) · [validación](docs/VALIDACION.md)
- **Proyecto:** [arquitectura](docs/ARQUITECTURA.md) · [estado](docs/CHECKPOINT.md) · [trazabilidad](docs/TRAZABILIDAD.md) · [cambios](CHANGELOG.md)
- **Colaborar:** [cómo contribuir](CONTRIBUTING.md) · [guía para revisores](docs/GUIA_REVISION.md) · [guía para asistentes de IA](AGENTS.md)

## Referencias

- T. Xiao y F. You, *Leveraging deep reinforcement learning within optimal renewable energy strategies for sustainable AI data centers*, Environmental Science & Technology 60(1), 522–536, DOI: [10.1021/acs.est.5c09990](https://doi.org/10.1021/acs.est.5c09990). Planta y traza Earth: [repositorio](https://github.com/PEESEgroup/AI-Data-Center-Analysis), commit `9ae176ba43835fe033defd7a43fe79c3aa79c9f2`.
- L. K. Lawrie y D. B. Crawley, *Development of Global Typical Meteorological Years (TMYx)*, [Climate.OneBuilding.Org](https://climate.onebuilding.org/), archivos 2009–2023.
- EnergyPlus 23.1.0, [versión oficial](https://github.com/NREL/EnergyPlus/releases/tag/v23.1.0).
- A. Campoy-Nieves et al., *Sinergym—A virtual testbed for building energy optimization with reinforcement learning*, DOI: [10.1016/j.enbuild.2024.115075](https://doi.org/10.1016/j.enbuild.2024.115075).

## Citar y licencia

Para citar este trabajo, indica el nombre del repositorio, «Grupo 7, ESPOL», la fecha y el **commit exacto** que usaste. La forma de citar y de versionar está en [PUBLICACION](docs/PUBLICACION.md#como-citar).

El repositorio **todavía no tiene licencia**: verlo no da permiso para reutilizarlo. Los materiales de terceros no se incluyen y conservan sus condiciones. El único fragmento ajeno, los coeficientes de una correlación de EnergyPlus, lleva su aviso en [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES.md).
