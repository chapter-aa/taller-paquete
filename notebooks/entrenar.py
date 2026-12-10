# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # Entrenar el modelo y dejar un run que se explique solo
# MAGIC
# MAGIC El run tiene que responder, sin preguntarle a nadie:
# MAGIC
# MAGIC 1. **¿Con qué código?** El commit de la carpeta Git.
# MAGIC 2. **¿Con qué configuración?** Los hiperparámetros de `project_config.yml`.
# MAGIC 3. **¿Con qué datos?** La tabla, su versión y el mes de corte.
# MAGIC
# MAGIC Cada sección de este notebook prepara una respuesta; la sección 4 las guarda en MLflow.
# MAGIC
# MAGIC Antes de correrlo, el job `preprocesamiento` debe haber escrito la tabla `reservas` al menos una vez.
# MAGIC Conéctalo a *Serverless* y pulsa *Run all*.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. ¿Con qué código?
# MAGIC
# MAGIC El código de entrenamiento está en el paquete `hotel_booking`, en Git. Primero se instala: `-e ..` instala el
# MAGIC paquete de este repositorio (la carpeta de arriba) con las versiones fijadas en `pyproject.toml`, las mismas
# MAGIC que usa el job. Después hay que reiniciar Python para que las use.

# COMMAND ----------

# MAGIC %pip install -e ..

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

# MAGIC %md
# MAGIC `etiquetas_git`, del paquete, le pregunta a Git en qué commit y en qué rama está esta carpeta, y si hay
# MAGIC cambios sin commit (los archivos nuevos también cuentan).

# COMMAND ----------

from pathlib import Path

from hotel_booking.trazabilidad import etiquetas_git

# La raíz del repositorio: este notebook está en notebooks/
CARPETA_GIT = Path.cwd().parent

etiquetas = etiquetas_git(CARPETA_GIT)
etiquetas

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. ¿Con qué configuración?
# MAGIC
# MAGIC Los hiperparámetros no se escriben en el notebook: se leen de `project_config.yml` con `ProjectConfig`, la
# MAGIC clase del paquete que hicimos en T03. `model_dump()` los convierte en un diccionario común de Python.

# COMMAND ----------

from hotel_booking.config import ProjectConfig

config = ProjectConfig.from_yaml(str(CARPETA_GIT / "project_config.yml"), env="dev")

parametros = config.parameters.model_dump()
parametros

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. ¿Con qué datos?
# MAGIC
# MAGIC **La tabla y su versión.** El job `preprocesamiento` deja los datos en la tabla `reservas`, y cada vez que
# MAGIC escribe, Delta guarda una versión nueva. Primero se lee el número de la versión actual y después se lee
# MAGIC **esa** versión: si el job escribe mientras entrenamos, seguimos usando la que anotamos.

# COMMAND ----------

tabla = f"{config.catalog}.{config.schema_name}.reservas"

version_datos = spark.sql(f"DESCRIBE HISTORY {tabla} LIMIT 1").collect()[0]["version"]
df = spark.read.option("versionAsOf", version_datos).table(tabla).toPandas()

print(f"{tabla}, versión {version_datos}: {len(df):,} reservas")

# COMMAND ----------

# MAGIC %md
# MAGIC **Qué filas entrenan y cuáles miden.** `dividir_por_fecha`, del paquete, entrena con los 12 meses hasta el
# MAGIC mes de corte y mide con el mes siguiente. Los datos llegan hasta diciembre de 2018: se entrena hasta
# MAGIC noviembre y se mide con diciembre.

# COMMAND ----------

from hotel_booking.modelo import dividir_por_fecha

MES_CORTE = "2018-11"

entrenamiento, prueba = dividir_por_fecha(df, MES_CORTE)

print(f"Entrenamiento: {len(entrenamiento):,} filas · prueba: {len(prueba):,} filas")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. El run: entrenar y guardar las tres respuestas
# MAGIC
# MAGIC - **Dónde:** el experimento del proyecto para entrenar, con un nombre fijo y la etiqueta del repositorio.
# MAGIC - **Cómo se llama:** un nombre que se entienda, con la fecha.
# MAGIC - **Qué guarda:** las etiquetas de Git (código), los hiperparámetros (configuración), la tabla, su versión y
# MAGIC   el mes de corte (datos), y las métricas.
# MAGIC
# MAGIC `entrenar_y_medir`, del paquete, entrena LightGBM con `entrenamiento` y devuelve el modelo y sus métricas,
# MAGIC medidas con `prueba`. El modelo no lo guardamos todavía (`_`): eso es T06.

# COMMAND ----------

from datetime import datetime

import mlflow

from hotel_booking.modelo import entrenar_y_medir

mlflow.set_experiment("/Shared/hotel-booking-entrenamiento")
mlflow.set_experiment_tags({"repository_name": "chapter-aa/taller-paquete"})

with mlflow.start_run(
    run_name=f"lightgbm-entrenamiento-{datetime.now():%Y-%m-%d}",
    description="LightGBM con los hiperparámetros de project_config.yml",
    tags=etiquetas,
):
    _, metricas = entrenar_y_medir(config, parametros, entrenamiento, prueba)
    mlflow.log_params(parametros)
    mlflow.log_params({"tabla": tabla, "version_datos": version_datos, "mes_corte": MES_CORTE})
    mlflow.log_metrics(metricas)

print({nombre: round(valor, 2) for nombre, valor in metricas.items()})

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. Los runs de este experimento
# MAGIC
# MAGIC Del más reciente al más antiguo: con qué código, con qué datos y con qué configuración se entrenó cada uno.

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