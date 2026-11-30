# Código para la actividad práctica de T04

Copia el código desde aquí, no desde el PDF: al copiar desde un PDF se pierde la sangría, y en Python y en YAML la
sangría importa. Los pasos completos están en la hoja de la actividad práctica.

## Tarea 2a: el precio promedio por mes

Agrega estas dos líneas al final de `scripts/preprocesar.py`:

```python
print("Precio promedio por mes de llegada:")
print(df.groupby("arrival_month")["average_price"].mean().round(2).to_string())
```

## Tarea 2b: el horario del job

En `resources/preprocesamiento.yml`, pega este bloque debajo de la línea `name: hotel-booking-preprocesamiento`,
con la misma sangría que `name:` (seis espacios):

```yaml
      # Todos los días a las 6:00, hora de Ecuador.
      schedule:
        quartz_cron_expression: "0 0 6 * * ?"
        timezone_id: America/Guayaquil
```

## Actividad adicional: una segunda tarea

**El script.** Crea `scripts/revisar_datos.py` con este contenido:

```python
"""Revisa los datos antes de preprocesarlos: cuántas filas y cuántos valores vacíos."""

import argparse

import pandas as pd

from hotel_booking.config import ProjectConfig

parser = argparse.ArgumentParser()
parser.add_argument("--config_path", required=True)
parser.add_argument("--env", default="dev")
args = parser.parse_args()

config = ProjectConfig.from_yaml(args.config_path, env=args.env)
ruta = f"/Volumes/{config.catalog}/{config.schema_name}/datos/booking.csv"

df = pd.read_csv(ruta)
vacios = int(df.isna().sum().sum())
print(f"Revisión: {len(df):,} filas y {vacios} valores vacíos en {ruta}")
```

**La tarea `revisar`.** En `resources/preprocesamiento.yml`, pega esto justo debajo de la línea `tasks:`:

```yaml
        - task_key: revisar
          environment_key: default
          spark_python_task:
            python_file: ../scripts/revisar_datos.py
            parameters:
              - "--config_path"
              - "${workspace.file_path}/project_config.yml"
              - "--env"
              - "${bundle.target}"

```

**La dependencia.** En la tarea `preprocesar`, pega esto justo debajo de la línea `- task_key: preprocesar`:

```yaml
          depends_on:
            - task_key: revisar
```

Así debe quedar el principio de `tasks:`:

```yaml
      tasks:
        - task_key: revisar
          environment_key: default
          spark_python_task:
            python_file: ../scripts/revisar_datos.py
            parameters:
              - "--config_path"
              - "${workspace.file_path}/project_config.yml"
              - "--env"
              - "${bundle.target}"

        - task_key: preprocesar
          depends_on:
            - task_key: revisar
          environment_key: default
          spark_python_task:
            python_file: ../scripts/preprocesar.py
```
