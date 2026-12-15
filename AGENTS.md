# AGENTS.md — Agent Guidelines & Project Standards

This file defines project-specific development standards for **broodminder-data**.
It follows the [AGENTS.md convention](https://agents.md/) and extends the organization-wide engineering standards.

> **Organization standards:** This repository inherits shared development and security standards from
> [`combsmith/.github/AGENTS.md`](https://github.com/combsmith/.github/blob/main/AGENTS.md).
> Read that file before making changes that touch CI, agent configuration, repo settings, or labels.

---

## 1. Project Overview & Architecture

`broodminder-data` makes BroodMinder beehive sensor telemetry easily accessible across diverse consumption use cases:
1. **Bulk Historical Export:** Resumable, rate-limit-aware extraction into compressed JSON, NDJSON, and CSV.
2. **Periodic Delta Sync:** Incremental catch-up sync for downstream time-series databases, home automation, and cron jobs.
3. **OpenAPI 3.1 Specification:** Published, validated OpenAPI 3.1 specification for the External User API with Redocly interactive docs.
4. **AI Agents via Model Context Protocol (MCP):** Native MCP server (`broodminder-mcp`) enabling LLM agents to query hive health, temperature trends, scale weights, and inspection notes.
5. **Python CLI & Client SDK:** Reusable, typed Python library and standalone `broodminder` CLI.

### Architectural Layout

```
broodminder-data/
├── bm/
│   ├── __init__.py           # Public exports
│   ├── battery.py            # Battery health & offline sensor evaluation engine
│   ├── client.py             # Reusable BroodMinderClient (auth, retry, windowing)
│   ├── analytics.py          # Pure latest-status & telemetry trend aggregation
│   ├── store.py              # Offline-first local store with live tail-sync
│   ├── sandbox.py            # Deterministic synthetic dataset for MCP demos/tests
│   └── mcp_server.py         # FastMCP server (broodminder-mcp entry point)
├── scripts/
│   ├── battery_health.py     # Battery health & offline sensor inspection CLI
│   ├── discover.py           # Account topology and schema inspection
│   ├── extract_all.py        # Resumable, budget-aware bulk extraction
│   ├── flatten.py            # Raw windows -> NDJSON/CSV/coverage transformation
│   ├── pypi_onboard.py       # PyPI availability probe, build, and verification
│   ├── cron_sync.sh          # Periodic forward catch-up sync
│   └── cron_backfill.sh      # Unattended multi-day historical backfill
├── tests/
│   ├── conftest.py           # Shared fixtures & skip markers
│   ├── test_battery.py       # Fast, deterministic battery health unit tests
│   ├── test_offline.py       # Fast, deterministic unit tests
│   ├── test_packaging.py     # Package metadata, PyPI probe, and publish CI tests
│   ├── test_scripts_refactor.py # Script logic and data formatting tests
│   └── test_contract.py      # Live contract tests against BroodMinder API
├── openapi/
│   └── broodminder-openapi.yaml # Authoritative OpenAPI 3.1 specification
├── openapi.yaml              # Root symlink to openapi/broodminder-openapi.yaml
├── redocly.yaml              # Redocly linting and documentation preview rules
├── pyproject.toml            # PEP 621 build configuration with optional extras
├── requirements.txt          # Runtime dependencies
└── CHANGELOG.md              # Keep a Changelog release history
```

If you add a rule to `docs/`, also add a "read X before Y" pointer to it in this file, so agents
that only import `AGENTS.md` (`CLAUDE.md`, `GEMINI.md`) can find it.

Conventions: keep `bm/client.py` transport-clean and dependency-light so it stays
easy to reuse. Scripts are entry points, not importable packages. Extracted data
lives under git-ignored `data/` and must never be committed.

### Tech Stack

- **Runtime:** Python 3.10+ (CI runs 3.12)
- **Framework:** none — plain CLI scripts plus a reusable HTTP client
- **Testing:** pytest (live contract tests that auto-skip without an API key)
- **Linting:** `python -m compileall` in CI; SonarCloud for quality gate
- **Key libraries:** `httpx` (HTTP transport), `python-dotenv` (`.env` loading)

---

## 2. Local Development Commands

- Install: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
- Install with MCP: `.venv/bin/pip install -e ".[mcp]"`
- Dev run (Discover): `.venv/bin/python scripts/discover.py`
- Dev run (Extract): `.venv/bin/python scripts/extract_all.py --start 2025-01-01`
- Dev run (Flatten): `.venv/bin/python scripts/flatten.py --merge`
- Dev run (Battery): `.venv/bin/python scripts/battery_health.py`
- Test: `.venv/bin/python -m pytest`
- Lint: `.venv/bin/python -m compileall bm scripts tests`
- Build Package: `.venv/bin/python -m build && .venv/bin/twine check dist/*`
- PyPI Onboard / Probe: `.venv/bin/python scripts/pypi_onboard.py`
- OpenAPI Lint: `npx @redocly/cli lint openapi.yaml`
- OpenAPI Preview: `npx @redocly/cli preview-docs openapi.yaml`

---

## 3. Required Environment Variables

Set these in a git-ignored `.env` (loaded automatically via `python-dotenv`):

- `BROODMINDER_API_KEY`: External User API key tied to your account (request from support@broodminder.com). Example: `a1b2c3d4e5f6...`. Live contract tests skip automatically when this is unset.
- `BROODMINDER_BASE_URL`: API base URL. Optional; defaults to `https://external-api.mybroodminder.com`.

---

## 4. Privacy & Zero-Credential Leakage Mandate

- **NEVER commit secrets or live hive data.** `BROODMINDER_API_KEY` lives in `.env` and extracted data lives under `data/` — both are git-ignored.
- **Synthetic Test Data:** Unit tests and offline fixtures must use synthetic or mock payloads. Never commit real API keys or identifiable hive coordinates into test fixtures, issues, or PRs.
- Never paste an API key or raw hive data into an issue, PR, commit, or test fixture.

---

## 5. Test-Driven Development (TDD) & Quality Standards

- **TDD is Mandatory:** Write unit tests before implementing new client features, CLI commands, or MCP tools.
- **Fast & Deterministic Unit Tests:** Offline tests (`test_offline.py`, `test_scripts_refactor.py`) must run without network dependencies and finish in seconds.
- **Live Contract Tests:** `test_contract.py` pins live API contracts and auto-skips when `BROODMINDER_API_KEY` is not present, keeping CI runs green on PRs from contributors.
- Runner: pytest (`testpaths = ["tests"]`, `addopts = "-v -ra"` in `pyproject.toml`)
- No coverage threshold is enforced locally; SonarCloud tracks the quality gate.

---

## 6. PyPI Trusted Publishing & Release Standards

- **Tokenless OIDC Publishing:** Packaging and releases publish via PyPI Trusted Publishing (`id-token: write`). Never store long-lived `PYPI_TOKEN` secrets in repository settings.
- **Pending Publisher Registration:** Before the initial release, a pending publisher must be configured at `https://pypi.org/manage/account/publishing/` for PyPI project `broodminder-data`, owner `combsmith`, repo `broodminder-data`, workflow `publish.yml`, environment `pypi`.
- **Automated On-Merge Release:** When PRs bumping `version` in `pyproject.toml` are merged to `main`, `publish.yml` detects that git tag `v<version>` does not exist, builds and verifies distributions with `twine check --strict`, publishes tokenlessly to PyPI over OIDC, and automatically creates the git tag and GitHub Release with generated notes. Ordinary commits/merges without a version bump gracefully skip publishing.
- **Dry-Run Safety:** Manual release dispatches via `.github/workflows/publish.yml` default to `dry_run: true` so packages can be built, inspected, and validated with `twine check` before releasing.

---

## 7. Repo-Specific Overrides

None. This repo follows the org-level standards; deviations, if any, are recorded
in this file.
