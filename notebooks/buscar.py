# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # Buscar hiperparámetros
# MAGIC
# MAGIC Prueba 30 combinaciones de hiperparámetros con Optuna. Cada intento es un run **hijo** dentro de un run
# MAGIC **padre**, que lleva las etiquetas de Git y los datos usados. La búsqueda es experimentación: si encuentra
# MAGIC algo mejor, los valores van a `project_config.yml` en una rama, con un pull request que enlaza al run padre.
# MAGIC
# MAGIC Conéctalo a *Serverless* y pulsa *Run all*. Tarda alrededor de un minuto.

# COMMAND ----------

# MAGIC %pip install -e ..

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

from datetime import datetime
from pathlib import Path

import mlflow
import optuna

from hotel_booking.config import ProjectConfig
from hotel_booking.modelo import dividir_por_fecha, entrenar_y_medir
from hotel_booking.trazabilidad import etiquetas_git

CARPETA_GIT = Path.cwd().parent
config = ProjectConfig.from_yaml(str(CARPETA_GIT / "project_config.yml"), env="dev")

# Se elige con octubre como último mes y noviembre como validación. Diciembre queda
# fuera: es el mes con el que el notebook entrenar mide el modelo elegido.
MES_CORTE = "2018-10"

tabla = f"{config.catalog}.{config.schema_name}.reservas"
version_datos = spark.sql(f"DESCRIBE HISTORY {tabla} LIMIT 1").collect()[0]["version"]
df = spark.read.option("versionAsOf", version_datos).table(tabla).toPandas()
entrenamiento, validacion = dividir_por_fecha(df, MES_CORTE)

# COMMAND ----------

# MAGIC %md
# MAGIC ## La búsqueda: un padre, 30 hijos
# MAGIC
# MAGIC Los rangos de búsqueda viven aquí, en el código de la búsqueda. `project_config.yml` guarda solo el
# MAGIC valor elegido de cada hiperparámetro.

# COMMAND ----------

mlflow.set_experiment("/Shared/hotel-booking-busqueda")
mlflow.set_experiment_tags({"repository_name": "chapter-aa/taller-paquete"})
optuna.logging.set_verbosity(optuna.logging.WARNING)


def objetivo(trial: optuna.Trial) -> float:
    parametros = {
        "n_estimators": trial.suggest_int("n_estimators", 50, 700, step=50),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "max_depth": trial.suggest_categorical("max_depth", [3, 5, 10, 15]),
    }
    with mlflow.start_run(run_name=f"intento-{trial.number}", nested=True):
        _, metricas = entrenar_y_medir(config, parametros, entrenamiento, validacion)
        mlflow.log_params(parametros)
        mlflow.log_metrics(metricas)
    return metricas["rmse"]


with mlflow.start_run(
    run_name=f"optuna-busqueda-{datetime.now():%Y-%m-%d}",
    description="Búsqueda de hiperparámetros de LightGBM: 30 intentos, semilla 42",
    tags=etiquetas_git(CARPETA_GIT),
) as padre:
    mlflow.log_params({"tabla": tabla, "version_datos": version_datos, "mes_corte": MES_CORTE})
    estudio = optuna.create_study(
        direction="minimize", sampler=optuna.samplers.TPESampler(seed=42)
    )
    estudio.optimize(objetivo, n_trials=30)
    mlflow.log_params({f"mejor_{nombre}": valor for nombre, valor in estudio.best_params.items()})
    mlflow.log_metric("mejor_rmse", estudio.best_value)

print(f"Run padre: {padre.info.run_id}")
print(f"Mejor: {estudio.best_params} · RMSE {estudio.best_value:.2f}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Encontrar los mejores intentos con `search_runs`
# MAGIC
# MAGIC Los hijos de un padre se encuentran por la etiqueta `mlflow.parentRunId`.

# COMMAND ----------

hijos = mlflow.search_runs(
    experiment_names=["/Shared/hotel-booking-busqueda"],
    filter_string=f"tags.mlflow.parentRunId = '{padre.info.run_id}'",
    order_by=["metrics.rmse ASC"],
)
columnas = [
    "tags.mlflow.runName",
    "metrics.rmse",
    "params.n_estimators",
    "params.learning_rate",
    "params.max_depth",
]
print(f"Hijos encontrados: {len(hijos)}")
display(hijos[columnas].head(5))