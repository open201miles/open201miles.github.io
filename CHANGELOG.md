# Changelog

All notable changes to `ellmos-ai.github.io` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Names of published skills in skill texts - 2026-12-28
- The check of skill texts no longer warns about a name that is itself the name of a published skill. The fixed blocklist and all other parts of the pages stay strict.

### Leak gate reads encoded names - 2026-12-28
- The name search also looks at the decoded page (HTML entities, URL encoding, escapes in embedded data, comment markers) and treats space, underscore and hyphen as the same separator.
- A list entry must point to one of our own organizations and be public there. The fixed blocklist of the generator applies here too; if it cannot be read, the run stops.

### Leak gate follows GitHub visibility - 2026-12-28
- A module name that is a public repository on GitHub is no longer reported as a leak, even if the module catalog still calls it private. A permanently private module that is publicly visible, or an unavailable repository list, aborts the run.

### Demo of the mile201 interface - 2026-12-24
- New folder `demo/`: ten pages of the real interface with made-up data of a garden club. It has no host and saves nothing. The files are generated; do not edit them here. Source and build: `demo/build.mjs` in `open201miles/201miles-universal-gui` at `32fe96f`. The start page links to it.

### Security contact fallback - 2026-12-14
- `SECURITY.md`, `CONTRIBUTING.md`, `THIRD_PARTY_LICENSES.txt` and the support section of `plugins.html` no longer name `security@ellmos.ai`, `lukas@open-bricks.org` and `support@lukasgeiger.com`, which do not accept mail. Reports go through the GitHub advisory form; if private reporting is not enabled, through a detail-free "Security contact request" issue. There is no monitored mailbox. The 48-hour / 5-business-day times are best-effort targets, not a contractual guarantee. `test_security_policy_contract` and the CONTRIBUTING contract test check the links and the absence of the dead addresses (no new test function). Text only; no page was rebuilt.

### Added
- **Bilingual Contributing Guidelines** (`CONTRIBUTING.md`): Added comprehensive English and German developer guidelines specifying all 10 invariants (`INV-STATIC-01` to `INV-SLA-10`), `RunAsInvoker` user mode, Plan D canonical workflow (`C:\_Local_DEV\repos\ellmos-ai.github.io`), version freeze discipline, quality gates, and § 521 BGB statutory liability disclaimer.
- **Level 1 SBOM Plain-Text Companion File** (`THIRD_PARTY_LICENSES.txt`): Created canonical plain-text Level 1 SBOM documenting zero external runtime dependencies, permissive licenses (MIT, PSFL, Apache-2.0), 10 invariants verification, unprivileged user mode, § 521 BGB disclaimer, and 48h Security SLA.
- **GitHub Actions Auto-Assign & Label Synchronization Workflows** (`.github/workflows/auto-assign.yml`, `.github/workflows/label-sync.yml`, `.github/labels.yml`): Provisioned automated PR assignment and label synchronization with 11 standard governance labels (GOVERNANCE.md §4.2) with 5m timeouts and least-privilege permissions.
- **GitHub Actions First Interaction & Welcome Automation** (`.github/workflows/welcome.yml`): Integrated `actions/first-interaction@v3` with `timeout-minutes: 5`, least-privilege permissions (`issues: write`, `pull-requests: write`), and concurrency protection (`cancel-in-progress: true`) for automated welcoming of new open-source contributors.
- **Canonical Open-Source NOTICE Attribution File** (`NOTICE`): Added formal attribution notice acknowledging Lukas Geiger, ellmos-ai, and the open-bricks ecosystem under MIT License terms.
- **Contract Test Suite Expansion** (`tests/test_metadata.py`): Added contract assertions for `CONTRIBUTING.md` bilingual parity and 10 invariants, `THIRD_PARTY_LICENSES.txt` companion file, `auto-assign.yml`, `label-sync.yml`, `.github/labels.yml`, PEP 621 extended URLs, and version freeze discipline.

### Changed
- **CI Workflow Hardening** (`.github/workflows/ci.yml`): Strengthened workflow security with explicit least-privilege `permissions: contents: read`.
- **Multi-Host Cloud-Sync & Lock Defense** (`.gitignore`): Extended ignore patterns with IDEAPAD host tokens (`*-IDEAPAD*`, `*-IDEAPAD-GEI*`), task plan files (`TASKPLAN_*.md`, `*-TASKPLAN*`), desktop icons (`Desktop.ini`, `ehthumbs.db`), specific lock files (`LOCK.antigravity.*`, `LOCK.bugsearch.*`, `LOCK.dev.*`), pytest temporary directories (`.pytest_temp/`, `.pytest_tmp*/`), and patch rejection artifacts (`*.rej`).
- **PEP 621 Alignment & Pytest Optimization** (`pyproject.toml`): Registered `Contributing`, `Level 1 SBOM`, `Level 1 SBOM (Text)`, `Plain-Text License`, and `Third-Party Licenses (Text)` in `[project.urls]`, saturated keywords to 20 sorted unique entries, included `THIRD_PARTY_LICENSES.txt` in `license-files`, and optimized pytest configuration (`addopts = "-ra -v --basetemp=.pytest_temp"`, expanded `norecursedirs`) while maintaining frozen version `0.1.3` per T-20260920-167562623.
- **Third-Party License & Invariants Audit** (`THIRD_PARTY_LICENSES.md`): Re-audited Stand 2026-10-02 for Level 1 SBOM, cross-referencing `THIRD_PARTY_LICENSES.txt` and `CONTRIBUTING.md`.
- **Documentation & LLM Context Synchronization**: Updated `README.md`, `README_de.md`, `llms.txt`, and `MARKETING-LOG.txt` to reflect test suite verification, audit date (2026-10-02), and contributing guidelines.


## [0.1.3] - 2026-09-18

### Added
- **Bilingual 18-Point Quick Navigation & Reciprocal Anchors** (`README.md`, `README_de.md`): Symmetrical 18-point quick navigation with dual reciprocal HTML anchors (`<a id="..."></a>`) for all sections, guaranteeing permanent deep-linking and backward compatibility.
- **Target Personas & High-Intent SEO Queries** (`README.md`, `README_de.md`): Structured definition of 4 target personas (`[PERSONA-01]` Autonomous Agent Architects, `[PERSONA-02]` Modular System Engineers, `[PERSONA-03]` Prompt Engineers, `[PERSONA-04]` Security & Compliance Officers) with pain points, solutions, typical workflows, and high-intent search phrases.
- **10-Dimension Comparative Matrix vs. Alternatives** (`README.md`, `README_de.md`): In-depth comparison against Cloud API Hubs, Static Doc Generators, Heavy Dynamic SPAs, and Unstructured GitHub READMEs mapped across invariants `INV-STATIC-01` through `INV-SLA-10`.
- **German Statutory Notice (§ 521 BGB)** (`README_de.md`): Formal gratuitous service liability disclosure (§ 521 BGB Gefälligkeitsrecht) integrated into the governance section.
- **Contract Test Suite Expansion** (`tests/test_metadata.py`): Added contract assertions for 18-point navigation, target personas, comparative matrix, reciprocal anchors, statutory notice, and PEP 621 extended project URLs.

### Changed
- **Packaging & Tooling Standardization** (`pyproject.toml`): Bumped version to `0.1.3`, included `THIRD_PARTY_LICENSES.md` in `license-files`, registered `LLM Ready` project URL, and added search keywords (`mcp`, `mcp-servers`, `ai-agents`, `agentic-workflows`, `open-bricks`, `zero-egress`).
- **Live GitHub Remote Discoverability**: Restored public homepage URL (`https://ellmos-ai.github.io`) and aligned repository topics via GitHub CLI.
- **SBOM & Governance Audit** (`THIRD_PARTY_LICENSES.md`): Re-audited Stand 2026-09-18 for version 0.1.3 with full 10-invariant compliance mapping, unprivileged `RunAsInvoker` mode, and zero-copyleft guarantee.
- **Discoverability & LLM Context Synchronization**: Updated `MARKETING-LOG.txt` (Section 8 Pfad B Audit Stand 2026-09-18) and `llms.txt` (version 0.1.3, last-checked 2026-09-18).

## [0.1.2] - 2026-09-14

### Added
- **GitHub Actions Stale Issues & PRs Automation** (`.github/workflows/stale.yml`): Configured `actions/stale@v9` with `timeout-minutes: 10`, `concurrency: cancel-in-progress: true`, daily cron schedule (`30 1 * * *`), and automated stale labeling after 30 days and closure after 7 days for unattended issues and pull requests.
- **Automated Contract Suite Expansion** (`tests/test_metadata.py`): Added contract assertions for CI timeout guardrails (`timeout-minutes: 15`), Stale workflow configuration, multi-host cloud-sync and lock defense patterns, PEP 621 extended URLs (`Bug Tracker`, `LLM Context`), and changelog recency.

### Changed
- **CI Workflow Hardening** (`.github/workflows/ci.yml`): Added job-level timeout guardrail (`timeout-minutes: 15`) and standardized runner invocation flags (`python -m pytest -ra -v`).
- **Multi-Host Cloud-Sync & Lock Defense** (`.gitignore`): Hardened ignore patterns against cloud sync conflicts (`* (kopie)*`, `* (copy)*`, `* (Kopie)*`, `* (Copy)*`, `*conflicted copy*`, `*-WORKSTATION*`, `*-WORKSTATION-LG*`, `*-ASUS-GEI*`, `*-LAPTOP*`, `*-Mac Studio*`), lock contention (`LOCK`, `LOCK.*`, `LOCK*.txt`, `LOCK.permissions.json`, `uv.lock`, `!package-lock.json`), and test caches (`.coverage.*`, `.tox/`, `.turbo/`, `.nyc_output/`, `.hypothesis/`).
- **PEP 621 & Ruff Tooling Standard** (`pyproject.toml`): Bumped version to `0.1.2`, registered `Bug Tracker` and `LLM Context` project URLs, and expanded Ruff lint ruleset to `["E", "F", "W", "I", "B", "SIM", "C4"]`.
- **Maintainer Idiom Optimization** (`_tools/pages_maintainer.py`): Modernized lock cleanup using `contextlib.suppress(FileNotFoundError)`.
- **Documentation & Badges Synchronization**: Synchronized test passing counts and verification timestamps (2026-09-14) across `README.md`, `README_de.md`, `llms.txt`, and `MARKETING-LOG.txt`.

## [0.1.1] - 2026-09-10

### Added
- **Dual Mermaid Architectural Visualizations**: Integrated system architecture flowchart (`flowchart TB`) covering 5 operational layers (Client, Public Web Apps, Maintainer Layer, Security/Leak-Gate Isolation, Canonical Upstream Sources) and end-to-end maintenance/publishing sequence (`sequenceDiagram`) across both `README.md` and `README_de.md`.
- **10 Governance & Runtime Invariants**: Formalized and documented `INV-STATIC-01` through `INV-SLA-10` in `SECURITY.md`, `README.md`, `README_de.md`, and `llms.txt` covering 100% Static Zero-Egress, Fail-Closed Leak-Gates, Canonical Catalog Parity, Non-Elevation User Mode, Deterministic 7-Day Window Cadence, Atomic Content Commits, Fail-Closed Lock Discipline, Multi-OS Smoke Integrity, Pure Client-Side Execution, and 48h Response / 5-Day Triage SLA.
- **16-Repository Sibling Ecosystem Matrix**: Added structured cross-linking table connecting `ellmos-ai`, `dev-bricks`, `file-bricks`, `doc-bricks`, and `open-bricks` tools.
- **Third-Party License Inventory** (`THIRD_PARTY_LICENSES.md`): Full permissive open-source license accounting for 0 runtime frontend dependencies, Python standard library, pytest, and ruff.
- **Discoverability & Marketing Log** (`MARKETING-LOG.txt`): Repository-level discoverability, keyword inventory, audience personas, and metadata reference.
- **14-Point Quick Navigation**: Standardized 14-target quick navigation with 100% anchor parity between English and German documentation.
- **Contract Test Suite Expansion** (`tests/test_metadata.py`): Added contract tests asserting version 0.1.1, PEP 621 URLs, navigation anchors, dual Mermaid diagrams, 10 invariants table, ecosystem matrix, license accounting, and marketing log.

### Changed
- **Metadata & Tooling Updates** (`pyproject.toml`): Bumped version to `0.1.1`, configured pytest `addopts = "-ra -v"`, and added project URLs for Third-Party Licenses and Marketing Log.
- **.gitignore Hardening**: Hardened ignore rules against multi-host conflict files (`*-conflict-*`, `*.sync-conflict-*`, `*.sync-temp-*`, `*-ASUS-GEI.*`), lock variations (`LOCK`, `LOCK.*`, `*.lock`, `LOCK*.txt`, `LOCK.permissions.json`), and packaging scratch.
- **LLM Context Reference** (`llms.txt`): Updated to version 0.1.1, last-checked 2026-09-10, with explicit references to the 10 invariants and ecosystem matrix.

## [0.1.0] - 2026-09-08

### Added
- **GitHub Actions Multi-OS CI Workflow** (`.github/workflows/ci.yml`): Multi-OS Matrix (`ubuntu-latest`, `windows-latest`, `macos-latest`) across Python 3.10, 3.11, 3.12, and 3.13, using `actions/checkout@v4`, `actions/setup-python@v5` with pip caching (`cache: 'pip'`), automated concurrency cancellation (`cancel-in-progress: true`), Ruff linter, compileall bytecode verification, and Pytest test suite execution.
- **PEP 621 Standard Metadata** (`pyproject.toml`): Standardized ecosystem metadata, classifiers, and project URLs (Homepage, Documentation, Repository, Issues, Changelog, Security, Parent Organization, Umbrella Ecosystem) alongside Pytest and Ruff tool configurations.
- **Bilingual Security Policy** (`SECURITY.md`): Dual-language (English / Deutsch) security policy defining 5 core architectural security invariants (100% Static & Zero-Egress, Fail-Closed Leak-Gates, Deterministic & Idempotent Maintenance, Local-First & Non-Elevation, Fail-Closed Lock Discipline), supported versions matrix (`0.1.x`), 48h response SLA, and direct security contacts (`security@ellmos.ai`, `support@lukasgeiger.com`, `lukas@open-bricks.org`).
- **Automated Metadata & Hygiene Contract Suite** (`tests/test_metadata.py`): 9 contract tests verifying CI workflow integrity, PEP 621 metadata, security policy commitments, site artifact presence, leak-gate invariants, bilingual README parity, `llms.txt` correctness, changelog integrity, and `.gitignore` hygiene.
- **German README Parity** (`README_de.md`): Comprehensive German documentation matching `README.md` with Shields.io badges, architecture overview, maintenance documentation, and quick navigation.
- **Machine-Readable LLM Context** (`llms.txt`): Standardized documentation file for AI agents and LLMs detailing project scope, site artifacts, verification procedures, and maintainer workflows.

### Changed
- **.gitignore Hardening**: Added patterns for `.pytest_cache/`, `.ruff_cache/`, sync conflict artifacts (`*.sync-conflict-*`, `*.conflict`, `*-CONFLIT-*`), locks, and temporary files.
- **README.md Synchronization**: Added Shields.io status badges (CI, tests passed, Python 3.10-3.13, platforms, zero-egress privacy, local-first security, MIT license, ecosystem) and structured quick navigation.

## [0.0.1] - 2026-08-30

### Added
- **Interactive Ecosystem Maps**:
  - `index.html`: Module Circuit Map for functional ecosystem exploration (DE/EN, dark/light themes).
  - `bundles.html`: Bundle Recipes showing composition recipes, requirements, and module dependencies.
  - `skills.html`: Self-contained Skill Library with inline viewer and copy-to-clipboard functionality.
  - `stack-composer.html`: Interactive Stack Composer with composition rule enforcement and `stack.v2.json` export.
- **Pages Maintainer & Automation** (`_tools/pages_maintainer.py`, `_tools/FALLBACK-AUTOMATION.md`): 7-day windowed maintenance runner with fail-closed leak gates, catalog verification, and idempotent site content commits.
- **Initial Verification Suite** (`tests/test_pages_maintainer.py`): 5 unit tests for maintainer windows, change detection, and generator input validation.
