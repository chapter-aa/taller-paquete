from pathlib import Path

import pandas as pd

from hotel_booking.config import ProjectConfig
from hotel_booking.modelo import dividir_por_fecha, entrenar_y_medir

CONFIG_PATH = Path(__file__).parent.parent / "project_config.yml"


def test_dividir_por_fecha() -> None:
    fechas = [
        "2017-11-30",  # fuera: antes de los 12 meses
        "2017-12-01",
        "2018-11-30",
        "2018-12-01",
        "2018-12-31",
        "2019-01-01",  # fuera: después del mes de prueba
    ]
    df = pd.DataFrame({"arrival_date": pd.to_datetime(fechas)})

    entrenamiento, prueba = dividir_por_fecha(df, "2018-11")

    assert list(entrenamiento["arrival_date"].astype(str)) == ["2017-12-01", "2018-11-30"]
    assert list(prueba["arrival_date"].astype(str)) == ["2018-12-01", "2018-12-31"]


def test_entrenar_y_medir() -> None:
    config = ProjectConfig.from_yaml(str(CONFIG_PATH))
    filas = 40
    df = pd.DataFrame(
        {
            **{columna: [i % 3 for i in range(filas)] for columna in config.num_features},
            **{columna: ["a", "b"] * (filas // 2) for columna in config.cat_features},
            config.target: [100.0 + i for i in range(filas)],
        }
    )
    parametros = {"learning_rate": 0.1, "n_estimators": 5, "max_depth": 3}

    _, metricas = entrenar_y_medir(config, parametros, df, df)

    assert set(metricas) == {"mae", "rmse", "r2"}
    assert all(isinstance(valor, float) for valor in metricas.values())
