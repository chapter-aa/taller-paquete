# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # Entrenar y registrar el run
# MAGIC
# MAGIC Entrena el modelo con los hiperparámetros de `project_config.yml` y deja un run en MLflow que responde
# MAGIC **con qué código** (etiquetas de Git) y **con qué datos** (tabla, versión y mes de corte) se entrenó.
# MAGIC
# MAGIC Antes de correrlo, el job `preprocesamiento` debe haber escrito la tabla `reservas` al menos una vez.
# MAGIC Conéctalo a *Serverless* y pulsa *Run all*.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Instalar el paquete
# MAGIC
# MAGIC `-e ..` instala el paquete de este repositorio (la carpeta de arriba) con sus dependencias fijadas en
# MAGIC `pyproject.toml`. Después hay que reiniciar Python para que las use.

# COMMAND ----------

# MAGIC %pip install -e ..

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

from datetime import datetime
from pathlib import Path

import mlflow

from hotel_booking.config import ProjectConfig
from hotel_booking.modelo import dividir_por_fecha, entrenar_y_medir
from hotel_booking.trazabilidad import etiquetas_git

# La raíz del repositorio: el notebook corre dentro de notebooks/
CARPETA_GIT = Path.cwd().parent
config = ProjectConfig.from_yaml(str(CARPETA_GIT / "project_config.yml"), env="dev")

# El último mes con el que se entrena. Los datos llegan hasta diciembre de 2018:
# se entrena hasta noviembre y se mide con diciembre.
MES_CORTE = "2018-11"

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Leer los datos: primero la versión, luego esa versión
# MAGIC
# MAGIC Si el job escribe la tabla mientras entrenamos, seguimos leyendo la versión que anotamos.

# COMMAND ----------

tabla = f"{config.catalog}.{config.schema_name}.reservas"
version_datos = spark.sql(f"DESCRIBE HISTORY {tabla} LIMIT 1").collect()[0]["version"]
df = spark.read.option("versionAsOf", version_datos).table(tabla).toPandas()

entrenamiento, prueba = dividir_por_fecha(df, MES_CORTE)
print(f"{tabla}, versión {version_datos}")
print(f"Entrenamiento: {len(entrenamiento):,} filas · prueba: {len(prueba):,} filas")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. El run
# MAGIC
# MAGIC - **Etiquetas:** el commit, la rama y si había cambios sin commit (`etiquetas_git`).
# MAGIC - **Parámetros:** los hiperparámetros y los datos: `tabla`, `version_datos`, `mes_corte`.
# MAGIC - **Métricas:** MAE, RMSE (la principal) y R², medidas en el mes de prueba.

# COMMAND ----------

mlflow.set_experiment("/Shared/hotel-booking-entrenamiento")
mlflow.set_experiment_tags({"repository_name": "chapter-aa/taller-paquete"})

parametros = config.parameters.model_dump()

with mlflow.start_run(
    run_name=f"lightgbm-entrenamiento-{datetime.now():%Y-%m-%d}",
    description="LightGBM con los hiperparámetros de project_config.yml",
    tags=etiquetas_git(CARPETA_GIT),
):
    _, metricas = entrenar_y_medir(config, parametros, entrenamiento, prueba)
    mlflow.log_params(parametros)
    mlflow.log_params({"tabla": tabla, "version_datos": version_datos, "mes_corte": MES_CORTE})
    mlflow.log_metrics(metricas)

print({nombre: round(valor, 2) for nombre, valor in metricas.items()})

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Los runs de este experimento
# MAGIC
# MAGIC Del más reciente al más antiguo: con qué código y con qué datos se entrenó cada uno.

# COMMAND ----------

runs = mlflow.search_runs(
    experiment_names=["/Shared/hotel-booking-entrenamiento"],
    order_by=["attributes.start_time DESC"],
)
columnas = [
    "start_time",
    "tags.git_sha",
    "tags.git_branch",
    "tags.git_sin_commit",
    "params.version_datos",
    "params.learning_rate",
    "metrics.rmse",
]
display(runs[columnas])