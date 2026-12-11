"""Build and install a review candidate in an isolated virtual environment."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from venv import EnvBuilder


def run_checked(command: list[str], *, cwd: Path, timeout: int = 90) -> str:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_PLUGINS", None)
    result = subprocess.run(
        command, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
    )
    assert (
        result.returncode == 0
    ), f"{' '.join(command)} exited with {result.returncode}\n{result.stdout}{result.stderr}"
    return result.stdout


def venv_python(work_dir: Path) -> Path:
    environment = work_dir / "venv"
    EnvBuilder(with_pip=True, symlinks=os.name != "nt").create(environment)
    return environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run_pip(python: Path, *args: str, cwd: Path) -> None:
    run_checked(
        [
            str(python),
            "-I",
            "-m",
            "pip",
            "--disable-pip-version-check",
            "--timeout=15",
            "--retries=1",
            *args,
        ],
        cwd=cwd,
        timeout=300,
    )


def copy_checkout(checkout: Path, destination: Path) -> Path:
    names = run_checked(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=checkout
    )
    for name in names.rstrip("\0").split("\0"):
        source = checkout / name
        if source.is_file() or source.is_symlink():
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target, follow_symlinks=False)
    return destination


def build_and_install(candidate: Path, work_dir: Path) -> Path:
    """Build a wheel from a checkout or source archive, then install the wheel."""
    python = venv_python(work_dir)
    if candidate.is_dir():
        candidate = copy_checkout(candidate, work_dir / "source")
    wheel_dir = work_dir / "wheels"
    run_pip(
        python, "wheel", "--no-deps", "--wheel-dir", str(wheel_dir), str(candidate), cwd=work_dir
    )
    wheels = list(wheel_dir.glob("*.whl"))
    assert len(wheels) == 1, f"Expected one wheel for {candidate}, found {wheels}"
    run_pip(python, "install", str(wheels[0]), cwd=work_dir)
    return python


def probe_mcp(python: Path, version: str, *, cwd: Path) -> None:
    probe = Path(__file__).with_name("probe_installed_mcp.py").resolve()
    run_checked([str(python), "-I", str(probe), version], cwd=cwd)
