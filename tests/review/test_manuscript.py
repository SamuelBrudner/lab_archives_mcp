"""Acceptance checks for the manuscript feedback in the JORS decision."""

import re
import shutil
import subprocess
import tomllib
import unicodedata
from pathlib import Path

import pytest
from package_install import copy_checkout

PAPER_FILES = (
    "jors_metapaper.md",
    "jors_cover_letter.md",
    "jors_response_to_reviewers.md",
    "paper.bib",
)
MANUSCRIPT_PDF = "jors_metapaper.pdf"
KEYWORDS_LINE = re.compile(r"^[ \t]*Keywords[ \t]*:[ \t]*(\S[^\n]*)", re.I | re.M)
FIGURE_ONE_CAPTION = re.compile(r"^[ \t]*(?:Figure|Fig\.)\s+1\s*[:.–—][^\n]*", re.I | re.M)


def searchable(text: str) -> str:
    """Compare PDF text across line wrapping, hyphenation, and smart punctuation."""
    return "".join(
        char for char in unicodedata.normalize("NFKC", text).casefold() if char.isalnum()
    )


def metadata_list(value: object) -> list:
    """Pandoc accepts a single metadata value or a list of values."""
    if isinstance(value, list):
        return value
    return [value] if value else []


@pytest.fixture(scope="module")
def rendered_pages(repo_root: Path, tmp_path_factory: pytest.TempPathFactory) -> list[str]:
    """Render working-tree sources without changing the author's local submission files."""
    missing = [tool for tool in ("pandoc", "typst", "pdftotext") if not shutil.which(tool)]
    if missing:
        pytest.fail(
            f"Manuscript PDF verification needs {', '.join(missing)} on PATH", pytrace=False
        )

    checkout = copy_checkout(repo_root, tmp_path_factory.mktemp("jors-render"))
    for old_pdf in checkout.rglob(MANUSCRIPT_PDF):
        old_pdf.unlink()

    result = subprocess.run(
        ["bash", "scripts/render_jors_pdfs.sh"],
        cwd=checkout,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, f"Manuscript render failed:\n{result.stdout}\n{result.stderr}"
    paths = list(checkout.rglob(MANUSCRIPT_PDF))
    assert len(paths) == 1, f"Expected one freshly rendered manuscript PDF, found {paths}"
    pdf_text = subprocess.check_output(["pdftotext", "-layout", paths[0], "-"], text=True)
    return pdf_text.split("\f")


@pytest.mark.required
def test_title_on_pdf_first_page(manuscript: tuple[dict, str], rendered_pages: list[str]) -> None:
    metadata, _ = manuscript
    title = searchable(metadata.get("title", ""))
    assert title and title in searchable(rendered_pages[0]), "Add the manuscript title to page 1"


@pytest.mark.required
def test_author_and_affiliation_on_pdf_first_page(
    manuscript: tuple[dict, str], rendered_pages: list[str]
) -> None:
    metadata, _ = manuscript
    authors = metadata_list(metadata.get("authors") or metadata.get("author"))
    affiliations = metadata_list(metadata.get("affiliations") or metadata.get("affiliation"))
    if not affiliations:
        affiliations = [author.get("affiliation") for author in authors if isinstance(author, dict)]
    page = searchable(rendered_pages[0])
    for label, entries in (("author", authors), ("affiliation", affiliations)):
        names = [entry.get("name") if isinstance(entry, dict) else entry for entry in entries]
        names = [name for name in names if isinstance(name, str) and name.strip()]
        assert names, f"Add the {label} to the manuscript metadata"
        missing = [name for name in names if searchable(name) not in page]
        assert not missing, f"Missing {label} on page 1: {', '.join(missing)}"


@pytest.mark.required
def test_full_abstract_on_pdf_first_page(
    manuscript: tuple[dict, str], rendered_pages: list[str]
) -> None:
    metadata, _ = manuscript
    abstract = searchable(metadata.get("abstract", ""))
    assert abstract and abstract in searchable(
        rendered_pages[0]
    ), "Render the full manuscript abstract on page 1"


@pytest.mark.required
def test_figure_one_has_one_caption(rendered_pages: list[str]) -> None:
    captions = FIGURE_ONE_CAPTION.findall("\n".join(rendered_pages))
    assert len(captions) == 1, f"Expected one Figure 1 caption, found {len(captions)}: {captions}"


@pytest.mark.required
def test_manuscript_has_keywords_line(
    manuscript: tuple[dict, str], rendered_pages: list[str]
) -> None:
    metadata, markdown = manuscript
    source_line = KEYWORDS_LINE.search(markdown.replace("*", "").replace("_", ""))
    keywords = metadata.get("keywords") or (source_line[1] if source_line else "")
    keywords = metadata_list(keywords)
    expected_keywords = [searchable(keyword) for keyword in keywords]
    assert expected_keywords and all(expected_keywords), "Add manuscript keywords"

    page = rendered_pages[0]
    keyword_line = KEYWORDS_LINE.search(page)
    assert keyword_line, "Render a Keywords line in the front matter on page 1"
    paragraph = re.split(r"\n[ \t]*\n", page[keyword_line.start() :], maxsplit=1)[0]
    keywords_text = searchable(paragraph)
    missing = [
        word
        for word, token in zip(keywords, expected_keywords, strict=True)
        if token not in keywords_text
    ]
    assert not missing, f"Keywords missing from the PDF: {', '.join(missing)}"


@pytest.mark.required
def test_package_metadata_has_keywords(repo_root: Path) -> None:
    with (repo_root / "pyproject.toml").open("rb") as config:
        keywords = tomllib.load(config)["project"].get("keywords")
    assert (
        isinstance(keywords, list)
        and keywords
        and all(isinstance(keyword, str) and keyword.strip() for keyword in keywords)
    ), "Add a non-empty project.keywords array to pyproject.toml"


@pytest.mark.optional
def test_paper_sources_live_in_paper_directory(repo_root: Path) -> None:
    missing = [name for name in PAPER_FILES if not (repo_root / "paper" / name).is_file()]
    root_files = [path.name for path in repo_root.glob("jors_*.md")]
    if (repo_root / "paper.bib").is_file():
        root_files.append("paper.bib")
    assert not (
        missing or root_files
    ), f"Move the paper sources into paper/. Missing there: {missing}; at repo root: {root_files}"
