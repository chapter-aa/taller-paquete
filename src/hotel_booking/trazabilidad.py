"""Qué código produjo cada run: las etiquetas de Git que se guardan en MLflow."""

import subprocess
from pathlib import Path


def _git(carpeta: Path, *argumentos: str) -> str:
    """Corre un comando de Git en la carpeta y devuelve su salida."""
    resultado = subprocess.run(
        ["git", "-C", str(carpeta), *argumentos],
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        raise RuntimeError(
            f"No se pudo leer Git en {carpeta}: {resultado.stderr.strip()}. "
            "¿El código está en una carpeta Git?"
        )
    return resultado.stdout.strip()


def etiquetas_git(carpeta: str | Path) -> dict[str, str]:
    """Devuelve el commit, la rama y si hay cambios sin commit en la carpeta Git.

    Se usa así: mlflow.set_tags(etiquetas_git(carpeta)). Los archivos nuevos que
    Git todavía no sigue también cuentan como cambios sin commit.
    """
    carpeta = Path(carpeta)
    return {
        "git_sha": _git(carpeta, "rev-parse", "HEAD"),
        "git_branch": _git(carpeta, "branch", "--show-current"),
        "git_sin_commit": "true" if _git(carpeta, "status", "--porcelain") else "false",
    }
