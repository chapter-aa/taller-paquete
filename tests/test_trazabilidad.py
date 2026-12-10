import subprocess
from pathlib import Path

import pytest

from hotel_booking.trazabilidad import etiquetas_git


def _git(carpeta: Path, *argumentos: str) -> None:
    autor = ["-c", "user.name=prueba", "-c", "user.email=prueba@ejemplo.com"]
    subprocess.run(
        ["git", "-C", str(carpeta), *autor, *argumentos], check=True, capture_output=True
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Un repositorio Git de prueba, en la rama main, con un commit."""
    _git(tmp_path, "init", "-b", "main")
    (tmp_path / "a.txt").write_text("hola")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "commit", "-m", "primero")
    return tmp_path


def test_repo_limpio(repo: Path) -> None:
    etiquetas = etiquetas_git(repo)

    assert len(etiquetas["git_sha"]) == 40
    assert etiquetas["git_branch"] == "main"
    assert etiquetas["git_sin_commit"] == "false"


def test_cambio_sin_commit(repo: Path) -> None:
    (repo / "a.txt").write_text("cambiado")

    assert etiquetas_git(repo)["git_sin_commit"] == "true"


def test_archivo_nuevo_cuenta_como_cambio(repo: Path) -> None:
    (repo / "nuevo.txt").write_text("nuevo")

    assert etiquetas_git(repo)["git_sin_commit"] == "true"


def test_fuera_de_git_falla(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="carpeta Git"):
        etiquetas_git(tmp_path)
