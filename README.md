# Comparación de control convencional y predictivo para la refrigeración de un centro de datos simulado

ESPOL · Metodología de la Investigación en Computación · Grupo 7 · II PAO 2026

**Estado al 29/11/2026:** avance parcial de resultados. Se caracterizaron las entradas de la simulación; la ejecución de EnergyPlus y la evaluación de los controladores siguen pendientes. Este repositorio conserva el trabajo del Grupo 7 para ese corte. F2B, la primera simulación de 24 h en Singapur, el entrenamiento y la evaluación comparativa siguen pendientes; no se afirma ahorro energético.

## Objetivo
Evaluar un controlador convencional basado en reglas con realimentación (RBC) y un controlador predictivo basado en un único modelo híbrido Transformer–GRU sobre la planta de refrigeración Xiao–You. Se usarán la carga Earth y los escenarios climáticos de Singapur y Guayaquil, con condiciones equivalentes dentro de cada clima. Las variables de respuesta son la energía eléctrica de refrigeración, los incumplimientos térmicos y el tiempo de decisión. El MAE y RMSE evalúan por separado la precisión del predictor.

## Reproducir el avance actual (sin Docker ni GPU)

1. Instalar Python 3.12 o 3.13 (los ejemplos usan 3.12) y abrir una terminal en la raíz del repositorio.
2. Crear un entorno virtual e instalar las dependencias. Ejemplo Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/verify_snapshot.py
.\.venv\Scripts\python.exe scripts/redibujar_figuras.py --out resultados_regenerados
```

En Linux/WSL:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verify_snapshot.py
.venv/bin/python scripts/redibujar_figuras.py --out resultados_regenerados
```

La regeneración rápida usa las tablas agregadas conservadas en `results/2026-11-29/`. No equivale a recalcular desde datos brutos ni a ejecutar una simulación. La comprobación de integridad no demuestra por sí sola exactitud científica. Los resultados originales permanecen intactos.

Para recalcular desde las fuentes originales, seguir [el procedimiento de adquisición](data/README.md). No se incluyen datos brutos ni código de Xiao–You. Tampoco se incluyen los EPW originales. El manifiesto SHA-256 cubre los archivos de este corte, salvo el propio manifiesto.

## Resultados preliminares

| Indicador de entrada | Valor |
|---|---:|
| Registros horarios Earth | 8.760 |
| Utilización normalizada media Earth | 0,4963 |
| Temperatura exterior media Singapur | 27,95 °C |
| Temperatura exterior media Guayaquil | 26,01 °C |
| Humedad relativa media Singapur | 81,51 % |
| Humedad relativa media Guayaquil | 74,86 % |

[Figuras, tablas y resumen de procedencia](results/2026-11-29/README.md). Son resultados de caracterización de entradas, no mediciones de refrigeración.

## Organización

- `docs/`: metodología, diagrama, checkpoint y revisión de publicación.
- `data/`: procedencia e instrucciones; datos brutos solo en una carpeta local excluida por Git.
- `scripts/`: caracterización y reproducción de figuras, validación de integridad.
- `results/`: resultados de cada corte, con procedencia y estado.
- `infra/`: receta preliminar de runtime; construcción pendiente.
- `src/`: plan de implementación de la planta y los controladores.
- `experiments/`: protocolo experimental y matriz de casos.

## Desarrollo posterior

Reanudar desde F2A PASS; no repetir F1A/F1B. Continuar con F2B, primera simulación de 24 h en Singapur, verificación de actuadores/medidores, generación de datos y desarrollo de controladores. Véase [checkpoint](docs/CHECKPOINT.md). No ejecutar un entrenamiento ni construir una imagen al clonar este repositorio.

## Atribución
- **Xiao–You:** procedencia de la planta de referencia y de la traza Earth utilizada. Se citan el artículo, el commit y los archivos de referencia; no se redistribuyen sus originales.
- **Climate.OneBuilding / TMYx:** archivos climáticos de Singapur–Changi y Guayaquil–Olmedo (2009–2023), de Linda K. Lawrie y Drury B. Crawley. Se citan y enlazan; no se incluyen sus archivos originales.
- **Grupo 7 (ESPOL):** metodología y diagrama, protocolo, scripts propios de caracterización y reproducción, agregación de Earth en bloques de 120 h, medias mensuales de los EPW, tablas, figuras, resúmenes y análisis preliminar.

## Referencias y derechos

- T. Xiao y F. You, *Leveraging deep reinforcement learning within optimal renewable energy strategies for sustainable AI data centers*, Environmental Science & Technology, DOI: [10.1021/acs.est.5c09990](https://doi.org/10.1021/acs.est.5c09990). [Repositorio de referencia](https://github.com/PEESEgroup/AI-Data-Center-Analysis), commit `9ae176ba43835fe033defd7a43fe79c3aa79c9f2`.
- L. K. Lawrie y D. B. Crawley, *Development of Global Typical Meteorological Years (TMYx)*, [Climate.OneBuilding.Org](https://climate.onebuilding.org/), archivos 2009–2023.
- A. Campoy-Nieves et al., *Sinergym—A virtual testbed for building energy optimization with reinforcement learning*, DOI: [10.1016/j.enbuild.2024.115075](https://doi.org/10.1016/j.enbuild.2024.115075).

La [revisión de publicación y derechos](docs/PUBLICACION.md) distingue los resultados propios de los archivos originales. No se otorga una licencia general sobre el repositorio ni sobre materiales de terceros.
