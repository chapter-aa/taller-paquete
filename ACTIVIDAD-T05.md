# Código para la actividad práctica de T05

Copia el código desde aquí, no desde el PDF: al copiar desde un PDF se pierde la sangría, y en Python la sangría
importa. Los pasos completos están en la hoja de la actividad práctica.

## Tarea 4: un cambio sin commit

En `project_config.yml`, cambia el `learning_rate` y guarda el archivo. **No hagas commit.**

```yaml
  learning_rate: 0.1
```

## Tarea 5: el candidato a champion

Crea un notebook **fuera** de la carpeta `taller-paquete` (por ejemplo, en tu carpeta de usuario), conéctalo a
*Serverless* y pega esto en una celda. Si lo pegas dentro de la carpeta Git, ensucias el repositorio.

```python
import mlflow

candidatos = mlflow.search_runs(
    experiment_names=["/Shared/hotel-booking-entrenamiento"],
    filter_string="tags.git_branch = 'main' AND tags.git_sin_commit = 'false'",
    order_by=["metrics.rmse ASC"],
)
columnas = ["run_id", "tags.git_sha", "params.version_datos", "metrics.rmse"]
display(candidatos[columnas])
```

Solo aparecen los runs entrenados desde `main` sin cambios sin commit: el run de la tarea 4 queda fuera.
