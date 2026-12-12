---
title: Integrating AI Assistants with Electronic Lab Notebooks using the LabArchives Model Context Protocol Server
author:
  - name: Samuel N. Brudner
    orcid: 0000-0002-6043-9328
    affiliation: Molecular, Cellular, and Developmental Biology, Yale University, USA
abstract-title: Abstract
abstract: >-
  AI-assisted workflows hold promise for accelerating scientific work, but assistants can only answer from their model weights and material supplied in the prompt unless they are given authenticated access to the records that specify ongoing experiments, reasoning, protocols, observations, and provenance. In laboratory settings that context typically resides in Electronic Lab Notebooks (ELNs) such as LabArchives, behind platform-specific APIs. lab_archives_mcp is a Python package that exposes LabArchives notebooks, pages, entries, semantic search, project state, and optional write and upload operations as typed Model Context Protocol (MCP) tools. MCP is an open protocol for connecting AI clients to external tools and data sources through structured calls. Example invocation: {"tool":"write_notebook_entry","arguments":{"notebook_id":"NBID-demo","page_title":"QC note","content":"# QC note\n\nCaptured from local revision test.","content_format":"markdown"}}. Abbreviated response: {"page_tree_id":"page-42","entry_id":"entry-7","part_type":"text entry"}. The package keeps authoritative records in LabArchives while adding explicit tool boundaries, local project-state storage, vector-search indexing, and provenance metadata for computational outputs.
bibliography: paper.bib
header-includes:
  - '`#show text.where(weight: "bold"): set text(hyphenate: false)`{=typst}'
---

**Keywords:** electronic lab notebook, model context protocol, AI assistants, research data management, semantic search, LabArchives, vector database, Python

# 1. Overview

## 1.1 Motivation and objectives

Electronic Lab Notebooks (ELNs) such as LabArchives are the system of record for protocols, observations, analysis notes, intermediate results, and the relationships between them in many research institutions [@kwok2018eln]. This material is the most current and detailed account of what researchers are doing day to day, and it is precisely the context an AI assistant would need to reason about that work — to retrieve protocols by intent, summarize recent results, propose next steps, or check a claim against the underlying entries. General-purpose AI clients, however, ship without provider-specific connectors, so by default they have no structured way to read, search, or write to a researcher's ELN content. The practical problem this package addresses is that gap: without a typed, authenticated interface, AI assistants must either answer from their model weights alone (often hallucinating about ongoing experiments) or rely on researchers pasting notebook material into prompts by hand.

`lab_archives_mcp` addresses this gap by providing a Model Context Protocol (MCP) server [@anthropic2024mcp] that connects AI assistants to LabArchives, a commercial ELN [@labarchives]. The server exposes notebooks, pages, and entries as typed tools, provides a modular vector backend for semantic search, and maintains persistent project contexts with graph-based provenance tracking. LabArchives was selected as the integration target because it has a documented API and a hierarchy of notebooks, pages, entries, and folders that maps directly to MCP navigation tools. The package lets AI assistants navigate notebooks, run concept-level search, maintain multi-session project contexts, and archive computational outputs with provenance metadata while leaving authoritative ELN records in LabArchives.

The intended users are wet-lab researchers, research data management teams, and institutional platform engineers who want to make ELN content available to AI assistants. The package was developed against three objectives: (O1) expose LabArchives notebooks, pages, entries, and write operations to MCP-compatible AI clients without weakening the platform's existing access controls; (O2) provide concept-level semantic search over notebook content using a configuration-driven vector backend that institutions can run with their own embedding and index providers; and (O3) maintain persistent, graph-structured project state so that multi-session research work has explicit provenance for both human and machine readers. The corresponding contributions are (i) an MCP-based connector for LabArchives that can serve as a template for other ELNs and Laboratory Information Management Systems (LIMS), (ii) a reusable vector search backend that can be adopted independently of LabArchives for institutional retrieval-augmented generation (RAG) workflows [@lewis2020rag], and (iii) a graph-based state management layer that models research context as a persistent network of pages and findings.

## 1.2 Related work

Open-source ELNs such as eLabFTW provide self-hosted notebook management with a HTTP API and an active user base, but they do not ship an AI tool layer and do not target commercial ELN deployments [@carpi2017elabftw]; the broader ELN landscape is surveyed in @kwok2018eln. Retrieval-augmented generation (RAG) provides the methodological background for the vector-search component: Lewis et al.\ established that combining a parametric language model with a non-parametric document index improves factuality on knowledge-intensive tasks, and motivates exposing notebook content through a retrieval boundary rather than only through model fine-tuning [@lewis2020rag]. The closest systems on the LLM-tool-use side are domain-specific scientific agents. ChemCrow augments an LLM with 18 expert-designed chemistry tools and shows that tool-augmented LLMs outperform plain models on chemistry tasks [@bran2024chemcrow]. Coscientist couples an LLM with internet search, documentation retrieval, code execution, and instrument control to plan and run chemistry experiments end-to-end [@boiko2023coscientist]. Both systems package their tool layers as in-process Python harnesses tied to a specific LLM. `lab_archives_mcp` differs in two ways: it targets the general-purpose, vendor-neutral MCP boundary so that the same tools can be used from any MCP-compatible client [@anthropic2024mcp], and its tool surface is built around an existing institutional ELN deployment rather than a bespoke automation stack, with provenance tracking aligned to the FAIR principles [@wilkinson2016fair].

# 2. Implementation and Architecture

`lab_archives_mcp` is organized into six primary components that separate authentication, API access, MCP integration, semantic search, persistent state management, and upload/provenance tracking. These boundaries match the modules in the source tree.

![Component and data-flow architecture of the MCP integration. An MCP client calls the FastMCP server tools, which mediate LabArchives API access, local project-state updates, embedding requests, vector-index writes, and ranked search-result retrieval.](../docs/figures/architecture.png)

1. **Authentication layer (`auth.py`)**
   - Implements HMAC-SHA512 request signing for the LabArchives REST API [@labarchives].
   - Manages secure credential loading from configuration files or environment variables.
   - Provides user ID (UID) resolution flows based on temporary password tokens or browser-based login.

2. **API client (`eln_client.py`)**
   - Wraps the LabArchives API using an async HTTP client.
   - Provides methods for listing notebooks, traversing page hierarchies, and reading entries.
   - Translates XML responses into validated JSON using Pydantic models, ensuring consistent schemas for notebooks, pages, and entries [@pydantic].

3. **MCP server (`mcp_server.py`)**
   - Exposes notebook operations as MCP tools using the FastMCP framework [@fastmcp].
   - Publishes tool schemas for MCP clients.
   - The FastMCP bootstrap registers 17 user-facing MCP tools plus the `get_onboard_payload` support tool through `tools/registry.py`, 18 total. The user-facing tool surface has five categories: discovery (`list_labarchives_notebooks`, `list_notebook_pages`), reading (`read_notebook_page`), search and indexing (`search_labarchives`, `sync_vector_index`), project state and graph navigation (`create_project`, `list_projects`, `switch_project`, `delete_project`, `log_finding`, `get_current_context`, `get_related_pages`, `trace_provenance`, `suggest_next_steps`, `export_provenance_jsonld`), and write & provenance (`write_notebook_entry`, `upload_to_labarchives`). `write_notebook_entry` writes a rich text entry directly to a LabArchives page, appending to an existing page or creating a page when `page_id` is omitted. `upload_to_labarchives` uploads a file to LabArchives with code provenance metadata, creating a page and storing the file as page text or an attachment. The `get_onboard_payload` support tool returns usage guidance for MCP clients. Setting `LABARCHIVES_ENABLE_UPLOAD=false` disables the two write & provenance tools, leaving 15 user-facing read/search/state tools plus the support tool, 16 total.

4. **Vector backend (`vector_backend/`)**
   - Implements a configuration-driven pipeline for semantic search.
   - Uses OpenAI embeddings [@openai2022embeddings], Pinecone indexing [@pinecone], and local Parquet persistence in the implemented path.
   - Keeps Qdrant [@qdrant] and local embeddings as extension points; the current `QdrantIndex` and `LocalEmbedding` classes raise `NotImplementedError`.
   - Uses Hydra-based configuration so that chunking parameters, model choices, and storage backends are declared in YAML rather than hard-coded [@hydra].
   - The `sync_vector_index` tool uses a persisted build record to decide between skipping, incrementally updating, or fully rebuilding an index when embedding configurations or model versions change.

5. **State management layer (`state/`)**
   - Maintains persistent project contexts that scope multi-session research work.
   - Models project state as a NetworkX graph, tracking relationships between pages, findings, and projects, persisted by default to `~/.labarchives_state/session_state.json`.
   - Publishes MCP tools for project lifecycle (`create_project`, `list_projects`, `switch_project`, `delete_project`), evidence capture (`log_finding`, `get_current_context`), and graph navigation (`get_related_pages`, `trace_provenance`).
   - The subpackage exposes a `StateManager` facade over focused services: `ProjectService` (`project.py`) for project lifecycle, `KnowledgeGraph` (`knowledge_graph.py`) for visit and finding nodes, `ProvenanceService` (`provenance.py`) for upload provenance entries, `GraphValidationService` (`validation.py`) for graph health checks, and `StateRepository` (`repository.py`) for on-disk persistence.

6. **Upload and provenance layer (`models/upload.py`, `upload_to_labarchives`)**
   - Provides a write and upload API for appending rich text entries (`write_notebook_entry`) and archiving computational artefacts (e.g. Jupyter notebooks, figures, scripts) directly into LabArchives pages (`upload_to_labarchives`).
   - Captures provenance metadata via Pydantic models, including Git commit SHA and branch, repository URL, execution timestamp, Python version, dependency versions, operating system, and optional host information.
   - Stores this metadata alongside the uploaded file in LabArchives, recording links between notebook entries and the code and environment that produced them.

The vector backend and state management layer are separate Python modules. Institutions that do not use LabArchives can adapt those modules for RAG pipelines and project-state tracking over other content sources.

## 2.1 Agent State Management and Project Contexts

`lab_archives_mcp` implements a persistent **state management layer** (`state/` subpackage, facade in `state/manager.py`) for long-running research contexts.

- **Project contexts**: Researchers can create named projects (via `create_project`) that scope subsequent interactions. Each project tracks visited pages, logged findings, and linked notebook IDs.
- **Persistence**: State is persisted to `~/.labarchives_state` as JSON. Findings and navigation history survive server restarts and can be read from different working directories.
- **Scoped memory**: When an active project exists, page visits (via `read_notebook_page`) and user-annotated findings (via `log_finding`) are logged to it, creating an audit trail and enabling reflection on what has been explored. Without an active project, visits are silently ignored and findings will error.

## 2.2 Graph-Based Knowledge Navigation

To support semantic exploration of notebook content, `lab_archives_mcp` integrates **NetworkX** to model project contexts as directed graphs. Pages, findings, and projects are represented as nodes, with edges capturing relationships such as "visited during project" and "finding discovered on page."

- **Graph construction**: As the assistant reads pages and logs findings, the graph is incrementally updated and persisted alongside the project state.
- **Relational queries**: The `get_related_pages` tool uses graph traversal to identify "sibling" pages (those sharing a common project node) and parses HTML content for explicit LabArchives links, surfacing connections that are not obvious from hierarchical navigation alone.
- **Provenance tracing**: The `trace_provenance` tool implements heuristics to identify the origin of specific entries, searching for "Derived From" patterns in content and inspecting metadata entries created by the `upload_to_labarchives` tool.

## 2.3 Onboarding and Agent Instruction

The MCP server includes an **onboarding payload system** (`onboard.py`) that generates structured instructions for AI assistants upon initialization. This payload describes:

- **When to use the server**: Scenarios such as "user mentions experiments, protocols, results" or "user wants to start a long-running research task."
- **Primary tools**: A curated list of tools (`create_project`, `search_labarchives`, `log_finding`) with usage guidance, prioritizing semantic search as the default entry point.
- **Workflow hints**: Recommendations such as "Use semantic search as your primary entry point."

Researchers can inspect the onboarding payload via `labarchives-mcp --print-onboard markdown`.

## 2.4 Security and Governance Controls

To support deployment in institutional environments with strict data governance requirements, the server implements several layers of security control beyond basic authentication:

- **Namespace Isolation**: When using Pinecone, the server supports namespace isolation. Embeddings can be scoped to specific tenants or notebooks, preventing cross-user data leakage when the deployment uses separate namespaces.
- **Write Control**: The upload functionality can be globally disabled via the `LABARCHIVES_ENABLE_UPLOAD=false` environment variable, allowing administrators to deploy read-only instances for safety.
- **Data Sovereignty**: The vector backend writes local Parquet files for chunk text, vectors, and metadata. A fully local embedding path would require implementing `LocalEmbedding`; the current class raises `NotImplementedError`.
- **Credential Scoping**: Access to the LabArchives API is scoped via standard API keys and user IDs, ensuring that the MCP server operates with the exact permissions of the authenticated user.

The current implemented semantic-search path sends chunk text and query text to the configured OpenAI embedding endpoint [@openai2022embeddings]. Pinecone receives embedding vectors plus chunk text and the following metadata fields: `notebook_id`, `notebook_name`, `page_id`, `page_title`, `entry_id`, `entry_type`, `author`, `date`, `labarchives_url`, and `embedding_version`; search queries send the query vector to Pinecone and request metadata without returning stored vectors [@pinecone]. `QdrantIndex` and `LocalEmbedding` raise `NotImplementedError` in the current code, so no data is sent to Qdrant by this release [@qdrant]. Local Parquet persistence stores chunk text, vectors, and metadata on disk, while credentials and project graph state remain local in configuration files and `~/.labarchives_state` unless an operator copies them elsewhere.

# 3. Quality Control

The automated test suite covers authentication, notebook navigation, upload validation, state persistence, graph traversal, pagination, linked-data export, CLI behavior, and vector-backend components, including Hypothesis-based property checks for chunking behavior [@hypothesis]. The local revision run with Python 3.11, `python -m pytest -q -m "not integration" --cov-report=term`, completed with 263 passing tests, one skipped test (the `rdflib`-gated linked-data round-trip case), six deselected integration tests, and 81% total line coverage. The repository uses `pytest-cov` in local and CI runs and exposes main-branch coverage through the Codecov badge in the README. A separate CI job installs the built wheel in a clean environment and checks the CLI, MCP initialization and tool schemas, and pytest-asyncio startup.

The integration suite is credential-gated rather than fixture-recorded. The six tests in `tests/integration/vector_backend/test_pinecone_smoke.py` exercise live Pinecone health checks, statistics retrieval, single-chunk upsert, empty-upsert failure, vector search, and deletion against the configured `labarchives-semantic-search` index when `PINECONE_API_KEY` is set. In this revision environment, the integration marker was skipped because `PINECONE_API_KEY` was not configured. LabArchives API behavior is covered by unit and specification tests with local XML payloads and test doubles; live LabArchives checks require local credentials and are not run by default in CI.

The error-handling strategy is fail-loud at the tool boundary. Pydantic models validate credentials, notebook records, upload metadata, chunk metadata, search requests, and search results. The write path raises `FileNotFoundError` for missing upload files and `ValueError` for empty write content, missing `page_title` on new-page writes, invalid `content_format`, dirty Git uploads without override, and missing provenance metadata for code, notebooks, or generated figures. LabArchives XML faults are translated into structured MCP-facing errors, and vector search performs a Pinecone health check before embedding the query.

Search-result validation happens in three steps: `SearchRequest` bounds the query and result limit, `PineconeIndex.search` reconstructs each match as `ChunkMetadata`, `EmbeddedChunk`, and `SearchResult`, and the MCP tool deduplicates matches by `(notebook_id, page_id)` before fetching full page text from LabArchives. `tests/contract/test_search_page_limit.py` verifies page-level deduplication with duplicate chunk hits.

Manual testing against real LabArchives notebooks follows a six-check protocol: verify UID resolution, list notebooks, traverse one notebook tree, read one page, run one semantic search against an indexed notebook, and write or upload to a designated test page only when `LABARCHIVES_ENABLE_UPLOAD=true`. Lightweight example assets, including `notebooks/`, `docs/onboard_example.json`, `conf/secrets.example.yml`, and the README schema examples, are included to support smoke testing without exposing private ELN content.

End-to-end tool latency on network-bound calls (notebook listing, page reading, semantic search, write, upload) is dominated by the LabArchives API, the OpenAI embedding endpoint, and the Pinecone index, all of which are external to the package. A reproducible microbenchmark (`scripts/benchmark_internal.py`) measures the in-process operations that the package itself contributes; on an Apple M2 Pro running macOS 26.0.1 and Python 3.11, median (p95) latencies over 200 iterations were 0.28 ms (0.32 ms) for `clean_html` on a representative LabArchives page chunk, 1.4 ms (2.1 ms) for `StateManager.log_visit`, 2.9 ms (3.7 ms) for `StateManager.log_finding` (including persistence to `~/.labarchives_state/session_state.json`), and 4.6 ms (4.9 ms) for `export_project_context` JSON-LD serialization over 40 iterations on a 200-visit project graph. These numbers indicate that the package's own dispatch and state-management overhead is below 5 ms per tool call at this scale, so observed tool latency in production is driven almost entirely by the configured external services rather than by the MCP server itself.

# 4. Availability

- **Operating systems and languages**
  - Implemented in Python (3.11+), with automated testing on Linux and macOS.

- **Source code repository**
  - Public Git repository: https://github.com/SamuelBrudner/lab_archives_mcp
  - Default development branch: `main`
  - Current source-tree version: `0.5.2`

- **Archived JORS resubmission version**
  - Zenodo version DOI: https://doi.org/10.5281/zenodo.20421457
  - Zenodo concept DOI: https://doi.org/10.5281/zenodo.17728440
  - Git tag: `v0.5.1`
  - Archived release date: 2026-05-27

- **Original submission archive (historical traceability)**
  - Zenodo version DOI: https://doi.org/10.5281/zenodo.17772522
  - Git tag: `v0.3.2`
  - Archived release date: 2025-12-01

- **License**
  - Distributed under the MIT License.

- **Support and contributions**
  - Support requests and bug reports should be filed at https://github.com/SamuelBrudner/lab_archives_mcp/issues; the maintainer can be contacted at samuel.brudner@yale.edu for security-sensitive or access-specific questions. The maintainer aims to respond to actionable issues within 14 calendar days. Contribution guidance, including setup, testing, and pull-request expectations, is maintained at https://github.com/SamuelBrudner/lab_archives_mcp/blob/main/CONTRIBUTING.md.

# 5. Sample Data

The repository includes small, non-private assets for smoke testing and configuration review. `notebooks/` contains a sample Jupyter notebook, `docs/onboard_example.json` records the onboarding payload schema used by MCP clients, and `conf/secrets.example.yml` documents the required LabArchives, OpenAI, and Pinecone configuration keys without real credentials. The README "Tool Schemas" section provides schema-shaped examples for notebook listing, page listing, page reading, writing, and upload responses; these examples are for contract inspection, not fixture-recorded LabArchives content.

# 6. Reuse

## 6.1 Other applications

The LabArchives-specific boundary is the API client in `eln_client.py`. A developer targeting another ELN-like store, such as one exposed through eLabJournal's API [@elabjournalapi], would implement equivalent notebook, page, entry, write, and upload calls while keeping the MCP tool shapes, project-state model, and vector indexing pipeline. The write path can also be used by analysis pipelines that need to publish notebooks, figures, or reports back to a governed record with Git and Python provenance metadata.

## 6.2 Extension points

New MCP tools can be added at the server tool layer when an institution needs another LabArchives API operation, such as attachment download or filtered page search. The vector backend can be changed by implementing the `VectorIndex` interface used by `PineconeIndex`; the current `QdrantIndex` and `LocalEmbedding` classes are placeholders that raise `NotImplementedError`, so they mark extension points rather than supported runtime paths.

## 6.3 Integration

The server runs over stdio and can be registered with any MCP-compatible client. `docs/agent_configuration.md` gives a Claude Desktop configuration that launches the `labarchives-mcp` command with LabArchives credentials, and the same command can be used from other MCP clients that accept a local stdio server. Project state is stored under `~/.labarchives_state`, so a user can keep the same project context across compatible clients on the same machine.

# 7. Illustrative Example

The following transcript was captured by running the registered `write_notebook_entry` MCP tool in a local smoke harness with LabArchives network calls replaced by test doubles:

```json
{
  "call": {
    "tool": "write_notebook_entry",
    "arguments": {
      "notebook_id": "NBID-demo",
      "page_title": "QC note",
      "content": "# QC note\n\nCaptured from local revision test.",
      "content_format": "markdown"
    }
  },
  "response": {
    "page_tree_id": "page-42",
    "entry_id": "entry-7",
    "page_url": "https://mynotebook.labarchives.com/share/NBID-demo/page-42",
    "created_at": "2026-05-24T21:45:00+00:00",
    "part_type": "text entry"
  }
}
```

The transcript verifies the MCP tool schema, required arguments, page-creation path, LabArchives URL construction, timestamp handling, and returned entry metadata. A live run against LabArchives uses the same tool call but returns platform-generated page and entry identifiers.

# 8. Conclusion

`lab_archives_mcp` demonstrates how an ELN can be exposed to AI assistants through typed MCP tools, semantic retrieval, persistent project state, and provenance-aware write operations. Its main contribution is not a replacement for institutional ELN infrastructure, but a modular bridge that lets assistants operate over existing notebook records while leaving authentication, data custody, and deployment policy under institutional control.

The implications fall into three areas. For research data management, the typed tool boundary makes it possible to extend AI access to notebook records without weakening the existing institutional access model: every call resolves through a single authenticated UID, the upload toggle gives administrators a read-only deployment option, and provenance metadata is attached to every uploaded artefact so that downstream readers can trace a figure or notebook back to a Git commit and Python environment. For methodology, separating the ELN client, vector backend, state layer, and write/provenance layer provides a working template for similar integrations with eLabFTW [@carpi2017elabftw] or other LIMS platforms, and the configuration-driven vector backend can be reused for retrieval-augmented generation workflows over content sources unrelated to LabArchives [@lewis2020rag]. For institutional deployment, the explicit data-residency description in Section 2.4 makes it tractable to map the package onto institutional data-governance policies before adopting any managed embedding or vector service. The microbenchmark in Section 3 supports the claim that the package's own dispatch and state-management overhead is small (sub-5 ms per call); observed tool latency is dominated by the configured external services.

The current implementation has several limitations that frame the next iteration. (L1) The integration is LabArchives-specific at the API client boundary, so adapting to another ELN requires reimplementing `eln_client.py`. (L2) The recommended runtime path depends on managed embedding (OpenAI) and vector (Pinecone) services, raising data-residency questions that institutions must resolve before deployment; the `QdrantIndex` and `LocalEmbedding` classes mark extension points for fully local operation but are not implemented in this release. (L3) The present validation is limited to automated tests, the manual six-check protocol against a live LabArchives notebook, and the in-process latency benchmark; a controlled human-subjects study comparing task completion and error rates with and without the MCP layer is a separate piece of research, requiring its own IRB protocol and recruitment, and is outside the scope of a software metapaper. Despite these limitations, the modular boundary between the ELN client, the vector backend, the state layer, and the write/provenance layer provides a practical template for adapting the same approach to other research data systems.

# 9. Funding and Acknowledgements

This work was performed independently by the author and tested against a LabArchives account at Yale University. The author thanks LabArchives for API documentation and technical support, and the FastMCP and Anthropic teams for the Model Context Protocol specification and reference implementations.

# 10. References
