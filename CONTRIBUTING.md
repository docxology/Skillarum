# Contributing to Skillarum

Thank you for helping improve Skillarum. This repository keeps acquisition,
preparation, generation, rendering, and scholarly publication as separate
trust boundaries; changes should preserve those boundaries.

## Development setup

Run from the repository root. Python 3.11 or newer and
[`uv`](https://docs.astral.sh/uv/) are required.

```bash
uv sync --locked --extra dev --extra research
```

This creates a local `.venv` and installs the runtime, test, lint, and
research dependencies without changing `uv.lock`. If you intentionally change
dependencies, update `pyproject.toml` and `uv.lock` in the same pull request.

## Running tests and checks

The default verification sequence:

```bash
uv run --extra dev --extra research pytest tests/ --cov=src --cov-fail-under=90
uv run --extra dev ruff check src tests
uv run --extra dev ruff format --check src tests
uv run python -m compileall -q src tests scripts
```

A focused test run is fine while iterating:

```bash
uv run --extra dev --extra research pytest tests/test_refresh_diff.py -v
```

Before a release or a broad change, also run the research, figure, ledger, and
manuscript validators in
[`docs/release-checklist.md`](docs/release-checklist.md). Those checks require
retained run observations; on a clean checkout follow
[`docs/rendering.md`](docs/rendering.md) first.

Live provider tests are opt-in and must not be enabled by default:

```bash
SKILLARUM_RUN_OLLAMA=1 uv run --extra dev --extra research pytest tests/test_ollama_integration.py -v
SKILLARUM_RUN_OPENAI=1 uv run --extra dev --extra llm pytest tests/test_openai_integration.py -v
```

## Test expectations

- Use real local HTTP servers and real subprocesses. Do not add mock-based
  behavior tests; see [`tests/AGENTS.md`](tests/AGENTS.md).
- Create every test artifact under `tmp_path`. Tests must pass from a clean
  checkout and must not read the generated `output/` directory.
- Keep fixture, live, and unknown evidence origins distinct. Never relabel a
  fixture observation as live-site evidence.
- Add a focused regression test when fixing a defect or a security boundary.

## Making changes

- Read [`AGENTS.md`](AGENTS.md) and the guide next to the code you are changing
  before you edit.
- Keep `crawler.py` as the only module that fetches pages over HTTP and keep
  `scripts/` as thin wrappers around the package CLI.
- Preserve the stable stage contract and existing behavior outside the change.
- Do not commit credentials, cached crawl state, run logs, generated provider
  responses, or temporary files. Only deterministic skills and the discovery
  index under `output/skills/` are tracked.
- Update documentation or ledger entries when behavior, provenance, or
  quantitative claims change.

## Pull requests

- Keep each pull request focused on one problem and link the issue it
  addresses.
- Describe what changed, how it was validated (commands and results), and any
  residual risk.
- Wait for available checks to pass before merging. Fix failures on the branch
  rather than bypassing protections.

## Reporting bugs and security issues

Use the issue templates for bugs and feature requests. Report suspected
vulnerabilities privately through
[`SECURITY.md`](SECURITY.md), not the public issue tracker.
