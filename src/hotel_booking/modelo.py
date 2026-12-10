"""Dividir los datos, entrenar el modelo y medirlo. Sin MLflow: eso va en el notebook."""

import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from hotel_booking.config import ProjectConfig


def dividir_por_fecha(
    df: pd.DataFrame,
    mes_corte: str,
    meses_entrenamiento: int = 12,
    meses_prueba: int = 1,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Divide las reservas por mes de llegada, en meses completos.

    Entrenamiento: los meses_entrenamiento meses que terminan en mes_corte (incluido).
    Prueba: los meses_prueba meses que siguen. Ejemplo: mes_corte="2018-11" entrena
    con diciembre de 2017 a noviembre de 2018 y prueba con diciembre de 2018.
    """
    corte = pd.Period(mes_corte, freq="M")
    mes = df["arrival_date"].dt.to_period("M")
    entrenamiento = df[(mes > corte - meses_entrenamiento) & (mes <= corte)]
    prueba = df[(mes > corte) & (mes <= corte + meses_prueba)]
    return entrenamiento, prueba


def _columnas_del_modelo(df: pd.DataFrame, config: ProjectConfig) -> pd.DataFrame:
    """Las columnas que usa el modelo; las categóricas, con el tipo category de pandas."""
    columnas = config.num_features + config.cat_features
    return df[columnas].astype(dict.fromkeys(config.cat_features, "category"))


def entrenar_y_medir(
    config: ProjectConfig,
    parametros: dict,
    entrenamiento: pd.DataFrame,
    prueba: pd.DataFrame,
) -> tuple[LGBMRegressor, dict[str, float]]:
    """Entrena LightGBM con los parámetros dados y lo mide en los datos de prueba.

    Devuelve el modelo y sus métricas: MAE, RMSE (la principal) y R².
    """
    modelo = LGBMRegressor(**parametros, verbose=-1)
    modelo.fit(_columnas_del_modelo(entrenamiento, config), entrenamiento[config.target])

    real = prueba[config.target]
    predicho = modelo.predict(_columnas_del_modelo(prueba, config))
    metricas = {
        "mae": float(mean_absolute_error(real, predicho)),
        "rmse": float(root_mean_squared_error(real, predicho)),
        "r2": float(r2_score(real, predicho)),
    }
    return modelo, metricas
