"""Acceptance checks for the software improvements requested in JORS round two."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

import pytest
from package_install import build_and_install, probe_mcp, run_checked, run_pip, venv_python
from packaging.requirements import Requirement

pytestmark = pytest.mark.optional


@pytest.fixture(scope="module")
def project_metadata(repo_root: Path) -> dict[str, Any]:
    return tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))["project"]


@pytest.fixture(scope="module")
def installed_wheel(repo_root: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_and_install(repo_root, tmp_path_factory.mktemp("installed-wheel"))


def test_wheel_starts_with_real_fastmcp(
    installed_wheel: Path, project_metadata: dict[str, Any], tmp_path: Path
) -> None:
    probe_mcp(installed_wheel, project_metadata["version"], cwd=tmp_path)


def test_installed_cli_reports_version(
    installed_wheel: Path, project_metadata: dict[str, Any], tmp_path: Path
) -> None:
    cli = installed_wheel.with_name("labarchives-mcp.exe" if os.name == "nt" else "labarchives-mcp")
    assert run_checked([str(cli), "--version"], cwd=tmp_path).strip() == project_metadata["version"]


def test_cli_lives_under_labarchives_package(installed_wheel: Path, tmp_path: Path) -> None:
    inspection = """
from importlib.metadata import distribution

package = distribution('labarchives-mcp-pol')
entry = next(
    entry for entry in package.entry_points.select(group='console_scripts', name='labarchives-mcp')
)
assert entry.module.split('.', 1)[0] == 'labarchives_mcp', entry.value
assert not any(path.parts[0] in ('cli', 'cli.py') for path in package.files), package.files
"""
    run_checked([str(installed_wheel), "-I", "-c", inspection], cwd=tmp_path)


def test_pytest_asyncio_starts_in_fresh_environment(
    repo_root: Path, project_metadata: dict[str, Any], tmp_path: Path
) -> None:
    packages = {"pytest", "pytest-asyncio", "pytest-cov"}
    pytest_requirements = [
        dependency
        for dependency in project_metadata["optional-dependencies"]["dev"]
        if Requirement(dependency).name in packages
    ]
    python = venv_python(tmp_path)
    run_pip(python, "install", *pytest_requirements, cwd=tmp_path)
    test_path = tmp_path / "test_async_fixture.py"
    test_path.write_text(
        "import pytest\n"
        "import pytest_asyncio\n\n"
        "@pytest_asyncio.fixture\n"
        "async def fixture_value():\n"
        "    return 'configured'\n\n"
        "@pytest.mark.asyncio\n"
        "async def test_fixture_is_awaited(fixture_value):\n"
        "    assert fixture_value == 'configured'\n",
        encoding="utf-8",
    )
    run_checked(
        [
            str(python),
            "-I",
            # The plugin emits this warning before pytest applies filterwarnings.
            "-W",
            'error:The configuration option "asyncio_default_fixture_loop_scope" is unset.:'
            "DeprecationWarning",
            "-m",
            "pytest",
            "-c",
            str(repo_root / "pyproject.toml"),
            "--no-cov",
            "-p",
            "no:cacheprovider",
            str(test_path),
        ],
        cwd=tmp_path,
    )
