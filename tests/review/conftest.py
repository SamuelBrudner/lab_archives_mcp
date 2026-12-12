"""Configuration and repository inputs for the opt-in JORS acceptance suite."""

import re
from pathlib import Path

import pytest
import yaml


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--review-evidence",
        type=Path,
        help="directory containing captured JORS, Git, and Zenodo evidence",
    )


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def manuscript_source(repo_root: Path) -> str:
    paths = [repo_root / parent / "jors_metapaper.md" for parent in ("paper", ".")]
    present = [path for path in paths if path.is_file()]
    assert len(present) == 1, "Locate exactly one jors_metapaper.md in the root or paper/"
    return present[0].read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def manuscript(manuscript_source: str) -> tuple[dict, str]:
    front_matter = re.match(r"\A---\n(.*?)\n(?:---|\.\.\.)[ \t]*\n", manuscript_source, re.S)
    assert front_matter, "The manuscript needs YAML front matter."
    metadata = yaml.safe_load(front_matter[1])
    assert isinstance(metadata, dict), "Manuscript metadata must contain named fields."
    return metadata, manuscript_source[front_matter.end() :]


@pytest.fixture(scope="session")
def evidence_dir(pytestconfig: pytest.Config) -> Path:
    path = pytestconfig.getoption("--review-evidence")
    if path is None or not path.is_dir():
        pytest.fail(
            "Supply a directory of captured evidence with --review-evidence. "
            "See tests/review/README.md."
        )
    return path.resolve()
