# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # Buscar hiperparámetros
# MAGIC
# MAGIC Con el algoritmo y las features fijos, Optuna prueba 30 combinaciones de hiperparámetros. Cada intento es un
# MAGIC run **hijo** dentro de un run **padre**. El padre responde las mismas preguntas que un entrenamiento (con qué
# MAGIC código y con qué datos) y guarda el mejor resultado.
# MAGIC
# MAGIC Buscar es experimentar: si encuentra algo mejor, los valores van a `project_config.yml` en una rama, con un
# MAGIC pull request que enlaza al run padre.
# MAGIC
# MAGIC Conéctalo a *Serverless* y pulsa *Run all*. Tarda alrededor de un minuto.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. ¿Con qué código?
# MAGIC
# MAGIC Igual que en `entrenar`: se instala el paquete y se leen las etiquetas de Git.

# COMMAND ----------

# MAGIC %pip install -e ..

# COMMAND ----------

# MAGIC %restart_python

# COMMAND ----------

from pathlib import Path

from hotel_booking.trazabilidad import etiquetas_git

CARPETA_GIT = Path.cwd().parent

etiquetas = etiquetas_git(CARPETA_GIT)
etiquetas

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. ¿Con qué configuración?
# MAGIC
# MAGIC De `project_config.yml` se usan las features, el objetivo y el catálogo. Los hiperparámetros no: esos son
# MAGIC los que se buscan.

# COMMAND ----------

from hotel_booking.config import ProjectConfig

config = ProjectConfig.from_yaml(str(CARPETA_GIT / "project_config.yml"), env="dev")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. ¿Con qué datos?
# MAGIC
# MAGIC La misma tabla, leyendo primero el número de versión. Se elige con octubre como último mes y noviembre para
# MAGIC comparar los intentos. Diciembre queda fuera: es el mes con el que `entrenar` mide el modelo.

# COMMAND ----------

from hotel_booking.modelo import dividir_por_fecha

tabla = f"{config.catalog}.{config.schema_name}.reservas"
version_datos = spark.sql(f"DESCRIBE HISTORY {tabla} LIMIT 1").collect()[0]["version"]
df = spark.read.option("versionAsOf", version_datos).table(tabla).toPandas()

MES_CORTE = "2018-10"
entrenamiento, validacion = dividir_por_fecha(df, MES_CORTE)

print(f"{tabla}, versión {version_datos}")
print(f"Entrenamiento: {len(entrenamiento):,} filas · validación: {len(validacion):,} filas")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. La búsqueda: un padre, 30 hijos
# MAGIC
# MAGIC - **Dónde:** un experimento aparte, para buscar.
# MAGIC - **El padre** lleva las etiquetas de Git y los datos; al final guarda los mejores valores (`mejor_*`).
# MAGIC - **Cada hijo** guarda los hiperparámetros de su intento y sus métricas.
# MAGIC - **Los rangos** viven aquí, en el código de la búsqueda. `project_config.yml` guarda solo el valor elegido.
# MAGIC - **Con semilla** (`seed=42`): la misma búsqueda da los mismos intentos en cualquier máquina.

# COMMAND ----------

from datetime import datetime

import mlflow
import optuna

from hotel_booking.modelo import entrenar_y_medir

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
    tags=etiquetas,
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
# MAGIC ## 5. Los mejores intentos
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