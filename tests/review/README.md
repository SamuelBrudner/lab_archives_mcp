# JORS revision acceptance tests

These checks cover the editor’s December 1, 2026 decision. Page 1 gives the
current decision and pages 7–10 detail Reviewer 3’s findings.

Run from the repository root in a Python 3.11+ development environment.

```sh
python -m pytest -c tests/review/pytest.ini --confcutdir=tests/review tests/review
```

Use `-m required` for the compulsory revisions and requested metadata updates,
or `-m optional` for the reviewer’s suggestions. Run only
`tests/review/test_manuscript.py` to check the paper and package keywords. The
PDF tests use Pandoc, Typst, and Poppler’s `pdftotext` on a fresh render in a
temporary directory. The wheel and archive checks build and install into
temporary virtual environments. They need access to a Python package index
or a local wheelhouse configured for pip.

| Decision item | Passing evidence |
| --- | --- |
| Restore the PDF front matter (pp. 1, 7–8) | The fresh PDF has the title, author names, affiliations, and complete abstract on page 1. |
| Remove the duplicate Figure 1 caption (pp. 1, 9) | The fresh PDF has exactly one Figure 1 caption. |
| Tag and archive the startup fix (pp. 1, 9–10) | A tag newer than `v0.5.1` yields the package version in its own source tree. The public tag points at that commit. The new version DOI in the manuscript and preferred citation matches the saved Zenodo record. Its downloadable archive matches the tag, installs, and completes MCP initialization and tool listing. |
| Update the portal abstract (pp. 1, 8) | Text copied from the saved portal entry matches the current manuscript abstract, allowing for line wrapping and inline code formatting. |
| Add keywords (pp. 1, 8) | A Keywords line appears in the manuscript and on the first PDF page. `[project].keywords` in `pyproject.toml` is nonempty. |
| Ship the CLI and isolate its namespace (p. 10, optional) | `labarchives-mcp --version` runs from a normally installed wheel. Its console entry point lives under `labarchives_mcp`. |
| Fix pytest-asyncio startup (p. 10, optional) | A fresh pip environment runs pytest with the repository configuration. The check treats the reported event-loop-scope deprecation as an error during startup. |
| Exercise installed FastMCP registration in CI (p. 10, optional) | The wheel smoke test completes real MCP initialization and tool listing. Review the CI job for the revision and confirm it runs the named smoke test below or an equivalent required check against a noneditable wheel. |
| Relocate paper sources (p. 10, optional) | `jors_*.md` and `paper.bib` are in `paper/`. |
| Explain the changes in a response letter (pp. 1–2) | Review the current response letter against the rows above. It should identify the change and its location or evidence for each required item, and explain any deferred suggestion. |

The CI run and the response letter need human review. The installed-wheel
smoke test can run by itself in the CI job.

```sh
python -m pytest -c tests/review/pytest.ini --confcutdir=tests/review \
  tests/review/test_software.py::test_wheel_starts_with_real_fastmcp
```

## External evidence

Use a directory outside the repository and pass it with
`--review-evidence /path/to/evidence`. Unavailable evidence leaves its check
open as a test failure or setup error. Capture fresh evidence for the revision
being submitted.

| File | How to capture it |
| --- | --- |
| `portal-abstract.txt` | Copy the abstract text from the saved JORS submission metadata. Save it as UTF-8 plain text. |
| `git-tag.txt` | Save the output of `git ls-remote --tags origin "refs/tags/$tag" "refs/tags/$tag^{}"`, where `tag` is the new tag with its `v` prefix and `origin` is the public repository. The second ref resolves annotated tags. |
| `zenodo-record.json` | Save the public record JSON from `https://zenodo.org/api/records/<record-id>` for the cited version DOI. |
| Zenodo source archive | Download the ZIP or compressed tar archive from that record using its original filename. If the record key includes a prefix such as `SamuelBrudner/`, save the file by its basename directly in the evidence directory. The test compares the record checksum and the source files against the Git tag before the startup check installs the archive. |

The checks use the saved evidence for portal and publication state.
[Zenodo REST API documentation](https://developers.zenodo.org/).
