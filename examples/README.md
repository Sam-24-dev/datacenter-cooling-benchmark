# Ejemplos ejecutables

Muestran cómo se comporta el código sin instalar EnergyPlus. Solo necesitan Python 3.11 o posterior, sin paquetes adicionales. Se lanzan desde la raíz:

```bash
python examples/07_lazo_completo.py
```

> **Datos.** Los ejemplos 01 a 07 usan valores inventados, y cada salida lo dice en su primera línea. No describen la planta del estudio ni permiten hablar de energía. El 08 usa agregados reales de los pilotos.

| Ejemplo | Entrada | Código que ejercita | Qué se ve |
|---|---|---|---|
| [01_decision_rbc.py](01_decision_rbc.py) | Siete pares de cierres horarios inventados | `rbc.RBC` | Qué regla actúa y cuánto cambia cada consigna |
| [02_rampa_comun.py](02_rampa_comun.py) | Una petición excesiva y la variante R3 | `estados.limitar`, `rbc.RBC` | La rampa y la envolvente mandan sobre la propuesta |
| [03_supervisor.py](03_supervisor.py) | Un paso con la zona a 30,5 °C | `estados.Contrato` | Protección, recuperación gradual y devolución de cada canal |
| [04_comprobacion_termica.py](04_comprobacion_termica.py) | Siete horas en el límite de cada condición | `evaluar_d.termicas` | Qué se etiqueta y qué no |
| [05_muestras.py](05_muestras.py) | Un episodio de 72 h con dos incidencias | `muestras.construir`, `entrada_de` | Qué horas dan muestra y que la entrada nunca ve el futuro |
| [06_validar_observaciones.py](06_validar_observaciones.py) | Observaciones con señales prohibidas y valores fuera de dominio | `estados.vista`, `dominio.causas` | Qué se retira y qué se rechaza |
| [07_lazo_completo.py](07_lazo_completo.py) | 16 h de una planta de juguete con dos horas de calor excesivo | `rbc`, `estados`, `trayectoria` | Observación, decisión, supervisor y acción en un mismo recorrido |
| [08_energia_pilotos.py](08_energia_pilotos.py) | `results/2026-12-29/pilotos.csv` (datos reales) | Cálculo independiente de `scripts/transferencia.py` | El contraste de 400 a 300 kg/s, componente a componente |

La salida esperada de cada uno está en [esperado](esperado). `tests/test_ejemplos.py` la compara en cada verificación.

## Cómo leer el ejemplo 07

1. A la hora 5 entra más calor del que la planta de juguete retira y la zona pasa de 30 °C.
2. La planta aplica su propia protección (2000 kg/s, 5000 kg/s, 10 °C y 5,6 °C). El supervisor lo reconoce: `PROTECCION`.
3. El RBC sigue proponiendo, pero sus consignas quedan retenidas en los canales que tiene el supervisor.
4. El aire y las temperaturas vuelven pronto al RBC. La condensación tarda más: baja 100 kg/s en cada paso de 15 min, desde 5000 kg/s.

En la columna `aplicada` se ve la media de la hora. Por eso la hora 5 no llega a 2000 kg/s.

## Limitaciones

- La planta de juguete es un balance de una sola temperatura con constantes elegidas para que se vea el control. No está calibrada.
- Que un ejemplo funcione demuestra la lógica del código, no el comportamiento de EnergyPlus.
- El ejemplo 08 comprueba la aritmética desde agregados. El origen de esos agregados está en las salidas SQL, que no se distribuyen.
