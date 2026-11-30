# Datos de entrada y adquisición

Los datos brutos permanecen fuera del repositorio. Crear `data/raw/` localmente y guardar las fuentes con sus nombres originales. Consultar condiciones de uso y permisos de descarga y redistribución de cada proveedor.

| Fuente | Identificador | Formato |
|---|---|---|
| Earth | `Data/AI Trace Data/Earth_hourly.csv`, commit `9ae176ba43835fe033defd7a43fe79c3aa79c9f2` | CSV de 8.760 valores horarios normalizados |
| Singapur | Changi 486980, TMYx 2009–2023 | ZIP con un EPW |
| Guayaquil | Olmedo 842030, TMYx 2009–2023 | ZIP con un EPW |

- Earth: [archivo original fijado al commit](https://github.com/PEESEgroup/AI-Data-Center-Analysis/blob/9ae176ba43835fe033defd7a43fe79c3aa79c9f2/Data/AI%20Trace%20Data/Earth_hourly.csv). Descargar el archivo original sin transformar ni guardar una página HTML.
- EPW: descargar del proveedor [Singapur–Changi](https://climate.onebuilding.org/WMO_Region_5_Southwest_Pacific/SGP_Singapore/SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023.zip) y [Guayaquil–Olmedo](https://climate.onebuilding.org/WMO_Region_3_South_America/ECU_Ecuador/GY_Guayas/ECU_GY_Guayaquil-Olmedo.Intl.AP.842030_TMYx.2009-2023.zip). Usar las estaciones y la edición 2009–2023, sin sustituirlas por otro periodo. Atribución: Lawrie, Linda K. y Drury B. Crawley (2026), [*Development of Global Typical Meteorological Years (TMYx)*](https://climate.onebuilding.org/).
- Código y planta: obtener, por separado y para uso autorizado, [la revisión fijada de Xiao–You](https://github.com/PEESEgroup/AI-Data-Center-Analysis/tree/9ae176ba43835fe033defd7a43fe79c3aa79c9f2). Para identificar el archivo de planta base y el código de referencia, consultar los blobs Git de abajo. No ejecutar esos controladores de aprendizaje por refuerzo en este benchmark.
- Los hashes de los archivos originales se conservan en `sources.json`. Los hashes EPW corresponden al miembro `.epw` dentro de cada ZIP, no al ZIP completo. La edición descargada de Singapur difiere en bytes de la versión del repositorio; la auditoría previa documentó una diferencia de cabecera sin diferencias meteorológicas. La equivalencia de los datos no debe asumirse para otras versiones.

## Identidad de la planta y del código de referencia

Guarde estos originales fuera del árbol versionado, por ejemplo en un checkout separado. Si utiliza Git para adquirirlos, verifique que el checkout esté en `9ae176ba43835fe033defd7a43fe79c3aa79c9f2` y compare cada identificador con `git rev-parse "HEAD:<ruta>"` en ese checkout. Los identificadores son SHA-1 de objetos Git de tipo blob, no SHA-256 de los archivos.

| Ruta original | Blob Git |
| --- | --- |
| `Data/buildings/Baseline_DC.epJSON` | `058aa4b28ae4af54162e04eaa1f2166df8930f5d` |
| `Code/DRL_evaluate.py` | `861779e63009d0b718d491128f3fa6600ff612f0` |
| `Code/DRL_training.py` | `aa86a857ef945761b560aaabfc4fc3c6d411fd08` |

No se verificó autorización de redistribución de los originales. El modelo de referencia no es una implementación de los controladores del Grupo 7. Véase [revisión de derechos](../docs/PUBLICACION.md).

## Recalcular desde los archivos originales

Una vez disponibles los archivos, desde la raíz y con el entorno Python activado:

```bash
python scripts/generar_figuras.py --earth data/raw/Earth_hourly.csv --singapur data/raw/SGP_SG_Singapore-Changi.Intl.AP.486980_TMYx.2009-2023.zip --guayaquil data/raw/ECU_GY_Guayaquil-Olmedo.Intl.AP.842030_TMYx.2009-2023.zip --out resultados_desde_fuentes
```

No ejecutar Python con `-O`: el script histórico utiliza `assert` para sus comprobaciones. El script detiene el procesamiento si las fuentes no coinciden con las huellas auditadas. Se ha verificado el procesamiento EPW y la generación desde tablas agregadas; la regeneración completa desde el archivo Earth original aún debe verificarse en la máquina del equipo. No se debe afirmar que esta ruta está validada de extremo a extremo hasta hacerlo.

No se vuelven a normalizar los valores Earth ni se eliminan bloques repetidos de la traza. El promedio de 120 horas y los promedios mensuales son exclusivamente descriptivos. Las simulaciones futuras usarán los registros horarios.
