# Primeros pasos

## En cinco minutos

1. Instala con los comandos del [README](../README.md#instalación-rápida).
2. Mira qué se puede hacer en tu equipo:

   ```bash
   python scripts/diagnostico.py
   ```

3. Ejecuta un ejemplo y léelo junto a su explicación:

   ```bash
   python examples/07_lazo_completo.py
   ```

4. Lanza la verificación completa cuando tengas unos minutos:

   ```bash
   python scripts/verificar.py
   ```

En esta documentación, `python` es el del entorno virtual: `.venv/bin/python` en Linux y `.\.venv\Scripts\python.exe` en Windows. Todos los comandos se lanzan desde la raíz, salvo que se diga otra cosa.

## Qué leer según lo que busques

| Quiero… | Leer |
|---|---|
| Entender el problema y el diseño | [Metodología](METODOLOGIA.md) y, para el detalle normativo, [protocolo](PROTOCOLO.md) |
| Saber qué está hecho y qué falta | [Estado](CHECKPOINT.md) |
| Entender el RBC | [Metodología, apartado 3](METODOLOGIA.md#3-rbc) y [`src/g7/rbc.py`](../src/g7/rbc.py) |
| Saber cómo se construye el dataset | [Datos y muestras](DATOS.md) |
| Rehacer una figura o una tabla | [Reproducir el artículo](REPRODUCIR_ARTICULO.md) |
| Rehacer la planta | [Reproducción, nivel 2](REPRODUCIBILIDAD.md#nivel-2-con-los-originales-externos) |
| Saber hasta dónde valen los resultados | [Limitaciones](LIMITACIONES.md) |
| Cambiar algo | [Contribuir](../CONTRIBUTING.md) |
| No perderme con los términos | [Glosario](GLOSARIO.md) |

## Tres reglas que evitan confusiones

- **Sintético no es físico.** Las pruebas y los ejemplos usan datos inventados para comprobar el código. Las tablas de `results/` proceden de simulaciones de EnergyPlus.
- **Piloto no es comparación.** Los seis pilotos comprueban la planta y el control. No dicen qué controlador es mejor.
- **Poder no es estar autorizado.** Aunque prepares todo el entorno, cada campaña de simulación del grupo necesita su propia autorización escrita.
