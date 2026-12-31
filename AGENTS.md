# Guía para asistentes de IA

Reglas y mapa para cualquier asistente que trabaje en este repositorio. También sirve a una persona que llega nueva.

## Límites

1. **No arranques EnergyPlus ni crees contenedores.** Clonar el repositorio, abrirlo o hacer una pregunta no autoriza a simular. Cada campaña necesita una orden escrita del responsable que la nombre.
2. **No analices las ventanas de prueba.** Sus días están en `docs/PROTOCOLO.md`, apartado 5. Tampoco con un modelo rápido, ni para «echar un vistazo».
3. **No cambies la ciencia para que algo pase.** Umbrales, tolerancias, plan, partición y lo que exige una prueba no se tocan sin acuerdo previo.
4. **No reescribas la evidencia.** `results/` y las huellas de `src/procedencia.json` describen hechos.
5. **No inventes.** Si falta un dato, un autor, un DOI o una licencia, dilo.
6. **No subas** datos de terceros, salidas del motor, claves ni rutas personales. No publiques, etiquetes ni fusiones sin permiso.

## Leer primero

| Orden | Archivo | Para qué |
|---|---|---|
| 1 | `README.md` | Qué es y en qué estado está |
| 2 | `docs/CHECKPOINT.md` | Qué falta y qué se puede hacer hoy |
| 3 | `docs/METODOLOGIA.md` | Diseño del estudio |
| 4 | `docs/LIMITACIONES.md` | Qué no se puede afirmar |
| 5 | `docs/ARQUITECTURA.md` | Módulos y recorrido de los datos |

`docs/PROTOCOLO.md` manda sobre los demás en cuestiones científicas. `docs/GLOSARIO.md` aclara términos.

## Dónde está cada cosa

| Tema | Lugar |
|---|---|
| Reglas del RBC | `src/g7/rbc.py`, umbrales en `src/g7/umbrales.json` |
| Rampas, envolvente, protección y lista de señales | `src/g7/estados.py` |
| Validez de un episodio | `src/g7/evaluar_d.py`, `evaluar_c.py`, `transferencia.py` |
| Muestras de entrenamiento | `src/g7/muestras.py`, explicación en `docs/DATOS.md` |
| Plan del dataset y partición | `src/plan/`, `src/mapa_particion.csv` |
| Resultados | `results/README.md` |
| Datos externos | `data/README.md` |
| Entorno de simulación | `infra/README.md` |
| El híbrido | Solo su diseño, en `docs/METODOLOGIA.md`. **No hay código ni modelo** |

## Comandos seguros

```bash
python -m pip install -r requirements.txt     # en un entorno virtual
python scripts/verificar.py                   # todo; de 4 a 8 minutos
python scripts/diagnostico.py                 # qué permite este equipo
python examples/07_lazo_completo.py           # el control, con datos inventados
cd tests && python -B -m unittest -v test_rbc # una sola prueba
```

`scripts/verificar_fuentes.py --descargar` usa la red: pide permiso antes.

## Cómo informar

- Separa `PASS`, `FAIL`, `ERROR` y `NOT_RUN`. Lo no ejecutado no está superado.
- Di qué ejecutaste, qué leíste y qué deduces.
- **Sintético:** `tests/` y `examples/`. **Medido en EnergyPlus:** `results/2026-12-29/`. No los mezcles.
- El cambio de 400 a 300 kg/s (−0,962 % y −0,949 %) es el efecto de una consigna fija. No es ahorro del RBC ni del híbrido.

## Al cambiar código

1. Prueba que falle, cambio mínimo y prueba que pase.
2. Biblioteca estándar en `src/g7`. Sin dependencias nuevas sin acuerdo.
3. Si tocas un módulo de `src/procedencia.json`, actualiza su clase, su huella y sus adaptaciones, y explica por qué.
4. `python scripts/verify_snapshot.py --actualizar` y después `python scripts/verificar.py`.

Más en `CONTRIBUTING.md`.

## Peticiones de ejemplo

- «Explícame qué hace el RBC cuando la zona está a 28,6 °C y señala la línea.»
- «Ejecuta la verificación y resume qué no se ejecutó y por qué.»
- «Comprueba con `pilotos.csv` el porcentaje de Guayaquil sin usar `transferencia.py`.»
- «Busca en la documentación alguna afirmación más fuerte que su evidencia.»
- «Propón una prueba que detecte un dato futuro en la entrada del controlador.»
- «Escribe la interfaz del predictor y pruébala con muestras sintéticas, sin entrenar.»
