# Cómo contribuir

Gracias por ayudar. Este proyecto es un trabajo académico en curso: lo más útil es revisar, reproducir y señalar errores.

> El repositorio aún no tiene licencia. Antes de enviar una contribución externa grande, abre un issue para acordar las condiciones.

## Preparar

```bash
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git
cd datacenter-cooling-benchmark
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt      # Windows: .\.venv\Scripts\python.exe
.venv/bin/python scripts/verificar.py
```

## Proponer un cambio

1. Crea una rama desde `main` con un nombre claro, como `fix/limite-rampa`.
2. Haz un cambio con un solo propósito.
3. Si tocas lógica, escribe antes una prueba que falle y después el cambio.
4. Regenera el manifiesto cuando añadas, borres o modifiques archivos:

   ```bash
   python scripts/verify_snapshot.py --actualizar
   ```

5. Ejecuta `python scripts/verificar.py` y pega la línea `TOTAL` en el pull request.
6. Explica qué cambia, por qué y cómo lo comprobaste.

Actualizar el manifiesto registra tus cambios: revisa con `git diff` que solo estén los que querías.

## Qué necesita acuerdo previo

Abre un issue antes de tocar algo de esto, porque cambia la ciencia o la evidencia:

| Material | Motivo |
|---|---|
| `src/g7/umbrales.json`, `tolerancias.json`, `src/plan/`, `src/mapa_particion.*` | Están congelados por el protocolo |
| `docs/PROTOCOLO.md` | Edición de un documento con huella |
| `results/` | Los cortes publicados no se reescriben. Una corrección va en un corte nuevo |
| Módulos con clase `identico` en `src/procedencia.json` | Dejarían de ser iguales al laboratorio. Hay que actualizar su clase y su huella |

## Reglas

- **No cambies lo que exige una prueba para que pase.** Si crees que está mal, explícalo.
- **Una prueba omitida no es una prueba superada.**
- **No analices las ventanas de prueba** (días en el [protocolo](docs/PROTOCOLO.md#5-partición)). Verlas invalidaría la comparación.
- **No subas** la planta, la traza, archivos climáticos, salidas de EnergyPlus, claves ni rutas personales.
- **No presentes** un piloto o un ejemplo sintético como comparación entre controladores.
- Un pull request aceptado no autoriza ninguna simulación.

## Estilo

- Código, comentarios y documentos en español, con nombres del dominio.
- Funciones cortas, unidades en el nombre o el comentario, y solo la biblioteca estándar en `src/g7`.
- Sin dependencias nuevas si bastan unas líneas.
- Documentos claros: una idea por frase, enlaces relativos y comandos probados.

## Informar de un error

Incluye el commit (`git rev-parse HEAD`), el sistema operativo, la versión de Python, el comando exacto y lo que salió. La [plantilla](docs/GUIA_REVISION.md#plantilla-de-comentario) lo tiene todo.
