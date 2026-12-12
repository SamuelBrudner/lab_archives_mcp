"""Check captured portal metadata and versioned release evidence."""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import tarfile
import tomllib
import zipfile
from pathlib import Path, PurePosixPath

import pytest
import yaml
from package_install import build_and_install, probe_mcp
from packaging.version import Version

pytestmark = pytest.mark.required

PREVIOUS_VERSION = Version("0.5.1")
CONCEPT_DOI = "10.5281/zenodo.17728440"
PREVIOUS_VERSION_DOIS = {
    "10.5281/zenodo.20421457",
    "10.5281/zenodo.20421239",
    "10.5281/zenodo.17772522",
}


@pytest.fixture(scope="session")
def release_version(repo_root: Path) -> str:
    return tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]


@pytest.fixture(scope="session")
def release_doi(repo_root: Path, release_version: str) -> str:
    citation = yaml.safe_load((repo_root / "CITATION.cff").read_text(encoding="utf-8"))
    preferred = citation["preferred-citation"]
    assert preferred["version"] == release_version, "Update the preferred-citation version."
    return preferred["doi"]


def git(repo_root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args], cwd=repo_root, capture_output=True, check=False, timeout=30
    )


@pytest.fixture(scope="session")
def release_commit(repo_root: Path, release_version: str) -> str:
    assert Version(release_version) > PREVIOUS_VERSION, (
        f"Project version is {release_version}. The editor requested a release newer than "
        f"{PREVIOUS_VERSION}."
    )
    tag = f"refs/tags/v{release_version}"
    resolved = git(repo_root, "rev-parse", "--verify", f"{tag}^{{commit}}")
    assert resolved.returncode == 0, f"Release tag v{release_version} is missing locally."
    commit = resolved.stdout.decode().strip()
    tagged_project = git(repo_root, "show", f"{commit}:pyproject.toml")
    assert tagged_project.returncode == 0, "The release tag must contain pyproject.toml."
    assert tomllib.loads(tagged_project.stdout.decode())["project"]["version"] == release_version
    return commit


def evidence_file(evidence_dir: Path, name: str) -> Path:
    path = evidence_dir / name
    assert path.is_file(), f"Missing {name}. See tests/review/README.md."
    return path


def abstract_words(text: str) -> list[str]:
    # The portal may display the manuscript's inline code without Markdown delimiters.
    return re.sub(r"(?<!`)`([^`\n]+)`(?!`)", r"\1", text).split()


def test_portal_uses_current_manuscript_abstract(
    manuscript: tuple[dict, str], evidence_dir: Path
) -> None:
    metadata, _ = manuscript
    abstract = metadata.get("abstract")
    assert isinstance(abstract, str) and abstract.strip(), "The manuscript abstract is empty."
    portal_abstract = evidence_file(evidence_dir, "portal-abstract.txt").read_text(encoding="utf-8")
    assert abstract_words(portal_abstract) == abstract_words(
        abstract
    ), "The saved JORS portal abstract differs from the manuscript abstract."


def test_new_release_is_tagged(release_commit: str) -> None:
    assert release_commit


def test_manuscript_cites_new_version_doi(
    manuscript_source: str, release_version: str, release_doi: str
) -> None:
    assert re.fullmatch(r"10\.5281/zenodo\.\d+", release_doi), "Expected a Zenodo version DOI."
    assert release_doi not in PREVIOUS_VERSION_DOIS | {
        CONCEPT_DOI
    }, "CITATION.cff preferred-citation must point to the new version DOI."
    archive = re.search(
        r"(?im)^- \*\*Archived[^\n]*\*\*[^\S\n]*\n((?:[ \t]+[^\n]*\n)+)",
        manuscript_source,
    )
    assert archive, "The manuscript needs a current archive entry under Availability."
    doi = re.search(r"(?im)^\s*- Zenodo version DOI:\s*<?https://doi.org/([^>\s]+)", archive[1])
    tag = re.search(r"(?im)^\s*- Git tag:\s*`?([\w.+-]+)", archive[1])
    assert doi and doi[1] == release_doi, "Update the manuscript's current archive DOI."
    assert tag and tag[1] == f"v{release_version}", "Update the manuscript's current archive tag."


def test_public_tag_matches_local_release(
    release_commit: str, release_version: str, evidence_dir: Path
) -> None:
    tag = f"refs/tags/v{release_version}"
    capture = evidence_file(evidence_dir, "git-tag.txt").read_text(encoding="utf-8")
    pairs = (line.split() for line in capture.splitlines() if line.strip())
    refs = {ref: sha for sha, ref in pairs}
    assert tag in refs, f"The saved remote tag listing has no {tag}."
    assert refs.get(f"{tag}^{{}}", refs[tag]) == release_commit


@pytest.fixture(scope="session")
def zenodo_archive(evidence_dir: Path, release_version: str, release_doi: str) -> Path:
    record_path = evidence_file(evidence_dir, "zenodo-record.json")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert record.get("doi") == release_doi, "Saved Zenodo record differs from the cited DOI."
    assert record.get("conceptdoi") == CONCEPT_DOI, "Zenodo record belongs to another DOI family."
    version = record.get("metadata", {}).get("version", "")
    assert version.removeprefix("v") == release_version, "Zenodo record is for a different version."
    candidates = [
        (evidence_dir / name, entry["checksum"])
        for entry in record.get("files", [])
        if (name := PurePosixPath(entry["key"]).name).endswith((".zip", ".tar.gz", ".tgz"))
        and (evidence_dir / name).is_file()
    ]
    assert len(candidates) == 1, "Save one source archive listed in the Zenodo record as evidence."
    ((path, expected_checksum),) = candidates
    with path.open("rb") as archive:
        checksum = hashlib.file_digest(archive, lambda: hashlib.md5(usedforsecurity=False))
    assert expected_checksum == f"md5:{checksum.hexdigest()}", "Zenodo archive checksum differs."
    return path


def archive_files(archive: Path | io.BytesIO) -> dict[PurePosixPath, bytes]:
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as source:
            entries = [
                (entry.filename, source.read(entry))
                for entry in source.infolist()
                if not entry.is_dir()
            ]
    else:
        with tarfile.open(archive, "r:gz") as source:
            entries = []
            for entry in source:
                if entry.isdir():
                    continue
                assert entry.isfile(), f"Unexpected archive entry type for {entry.name}"
                with source.extractfile(entry) as content:
                    entries.append((entry.name, content.read()))
    files = {PurePosixPath(name): data for name, data in entries}
    assert len(files) == len(entries), "Source archive contains duplicate paths."
    return files


@pytest.fixture(scope="session")
def verified_archive(repo_root: Path, release_commit: str, zenodo_archive: Path) -> Path:
    expected = git(repo_root, "archive", "--format=zip", release_commit)
    assert expected.returncode == 0, expected.stderr.decode()
    tagged = archive_files(io.BytesIO(expected.stdout))
    deposited = archive_files(zenodo_archive)
    # GitHub deposits wrap the source tree in a directory named after the repo and tag or SHA.
    project_files = [path for path in deposited if path.name == "pyproject.toml"]
    assert len(project_files) == 1, "Expected a single pyproject.toml in the deposited source."
    prefix = project_files[0].parent
    assert all(path.is_relative_to(prefix) for path in deposited), "Expected a single source tree."
    deposited = {path.relative_to(prefix): data for path, data in deposited.items()}
    assert deposited.keys() == tagged.keys(), "Deposited and tagged source file lists differ."
    mismatches = [str(path) for path in tagged if tagged[path] != deposited[path]]
    assert not mismatches, f"Deposited files differ from the tag: {', '.join(mismatches)}"
    return zenodo_archive


def test_zenodo_download_matches_tag(verified_archive: Path) -> None:
    assert verified_archive.is_file()


def test_archived_release_starts_with_real_fastmcp(
    verified_archive: Path, release_version: str, tmp_path: Path
) -> None:
    python = build_and_install(verified_archive, tmp_path)
    probe_mcp(python, release_version, cwd=tmp_path)
