# Arquitectura técnica

En los diagramas, la línea continua es lo implementado y la discontinua lo diseñado y pendiente.

## Visión general

```mermaid
flowchart TB
    subgraph EXT["Externo: no se incluye"]
        F["Originales<br/>planta, traza, clima"]
        M["EnergyPlus 23.1.0"]
    end
    subgraph REPO["Este repositorio"]
        D["scripts/derivar_planta.py<br/>scripts/preparar_episodio.py"]
        A["control_c.py<br/>adaptador"]
        S["estados.py<br/>supervisor"]
        R["rbc.py · politicas.py"]
        EV["evaluar_c.py · evaluar_d.py<br/>evaluador"]
        MU["muestras.py"]
        H["Predictor y selector"]
    end
    F --> D --> A
    A <--> M
    A <--> S <--> R
    M --> EV --> MU
    MU -.-> H
    H -.-> S
```

El motor solo se ejecuta en el laboratorio. En las pruebas lo sustituye `tests/motor.py`, que llama a los mismos puntos del adaptador con una física inventada.

## Recorrido de la información

```mermaid
sequenceDiagram
    participant P as Planta
    participant A as Adaptador
    participant S as Supervisor
    participant C as Controlador
    loop cada paso de 15 min
        P->>A: medidas del paso
        A->>S: consignas aplicadas, estado y medidas
        opt al cerrar la hora
            S->>C: cierres horarios, solo señales permitidas
            C->>S: consigna propuesta para la hora siguiente
            S->>S: rampa, después envolvente
        end
        S->>A: acción entre 0 y 1 para cada canal
        A->>P: escribe las cuatro acciones
    end
```

## Quién manda: planta, observación y control

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> PROTECCION: la zona pasó de 30 °C
    PROTECCION --> RECUPERACION: la planta deja de proteger
    RECUPERACION --> PROTECCION: vuelve a pasar de 30 °C
    RECUPERACION --> NORMAL: cada canal vuelve a la envolvente
```

- En `NORMAL` manda la consigna del controlador, ya limitada.
- En `PROTECCION` la propia planta fija 2000 kg/s de aire, 5000 kg/s de condensación, 10 °C y 5,6 °C.
- En `RECUPERACION` el supervisor lleva cada canal de vuelta. Aire, suministro y agua se devuelven juntos al cerrar una hora. La condensación se devuelve cuando alcanza su último valor normal.

## Módulos de `src/g7`

| Módulo | Responsabilidad |
|---|---|
| `rbc.py` | Reglas del RBC y sus variantes. Función pura de los dos últimos cierres |
| `estados.py` | Lista cerrada de señales, límites, rampas y estados |
| `trayectoria.py` | Convierte consignas en acciones de 32 bits y replica el programa de consignas de la planta |
| `politicas.py` | Prefijo común de 24 h y política de cada día del dataset |
| `control_c.py`, `payload_c.py` | Adaptador de EnergyPlus y entrada del contenedor |
| `evaluar_c.py` | Medición de un ensayo: cadena, carga, consignas, admisibilidad térmica y energía |
| `evaluar_d.py` | Lectura de un episodio del dataset y etiquetas por hora |
| `transferencia.py` | Controles entre climas: tamaños, prefijo, avisos del motor y caudal |
| `dominio.py` | Dominio de las curvas de la enfriadora y de la torre |
| `lector.py`, `contrato_t.py`, `validator.py` | Lectura de ESO y MTR y coherencia con el SQL |
| `plan_acciones.py` | Genera y comprueba el plan del dataset y la partición |
| `muestras.py` | Muestras de entrenamiento, descartes y cobertura |
| `registro.py` | Registro encadenado de arranques. Solo Linux |
| `mixed.py`, `science.py`, `sync_earth.py`, `evaluate_r1.py`, `evaluate_reference.py` | Funciones cortas heredadas de módulos anteriores |
| `rutas.py` | Único lugar con rutas externas. Usa la variable `G7_LAB` |

Configuración: `umbrales.json` (límites, rampas, umbrales y climas), `signals.json` (señales que se piden al motor) y `tolerancias.json`. El plan, el contrato de variables y el mapa de partición están en `src/plan`, `src/contrato` y `src/mapa_particion.*`.

## La acción, paso a paso

El programa de consignas de la planta no recibe un caudal, sino un número *a* entre 0 y 1. Para un canal con valor actual *x*, rampa interna Δ y límites físicos *m* y *M*:

```text
lo = max(x − Δ, m)      hi = min(x + Δ, M)
valor aplicado = (hi − lo) · a + lo
a = (consigna − lo) / (hi − lo), recortada a [0, 1] y redondeada a 32 bits
```

`trayectoria.accion` hace esa conversión y `trayectoria.aplicar` la inversa. Δ vale 100 kg/s o 0,5 °C. Es la rampa de la planta y actúa en cada paso; la rampa del estudio actúa en cada hora y la aplica `estados.limitar`.

## Decisiones que conviene conocer

- **Carpeta plana.** Los módulos se importan por su nombre, como en el laboratorio. Así, 13 de los 22 archivos se publican byte a byte.
- **Nada ocurre al importar.** Ningún módulo lee evidencia, abre procesos ni usa la red. Lo comprueba `tests/test_repositorio.py`.
- **La acción es de 32 bits.** El motor recibe números de 32 bits, así que el código redondea igual antes de comparar.
- **Lo dudoso no se acepta.** Si falta evidencia, la lectura es `SIN_RESOLVER`. Si está y no cuadra, `NO_VALIDO`.
- **La evidencia se puede mover.** Los pilotos guardan rutas del equipo donde se congelaron. `evaluar_c.ubicar` las traduce a su lugar en la copia y la huella decide. Así no hay que tocar la evidencia: véase la [regresión](REPRODUCIBILIDAD.md#regresión-con-los-pilotos).
- **Los avisos se reconocen enteros.** Un aviso del motor solo se exceptúa si todas sus líneas son conocidas. Una línea nueva detiene la lectura: véase [limitaciones](LIMITACIONES.md#avisos-del-motor).
- **Sin dependencias de más.** El código científico usa la biblioteca estándar. NumPy solo genera el plan y Matplotlib solo dibuja.

## Procedencia y adaptaciones

[src/procedencia.json](../src/procedencia.json) guarda, para cada archivo portado, su huella original, la publicada y qué se adaptó:

| Clase | Qué significa |
|---|---|
| `identico` | Mismos bytes que el original |
| `extracto` | Solo las funciones usadas, copiadas de forma literal |
| `adaptado` | Rutas, configuración y puntos de entrada. La lógica científica no cambia |

La equivalencia se comprobó releyendo los seis pilotos reales: véase [validación](VALIDACION.md#equivalencia-con-el-laboratorio).

## Qué no está aquí

El lanzador de contenedores del laboratorio, el supervisor de campañas y las autorizaciones no se publican: son operación interna. La planta derivada y sus curvas tampoco, porque contienen material de terceros; se pueden [reconstruir](REPRODUCIBILIDAD.md#nivel-2-con-los-originales-externos).
