# TESTING.md — Test Frameworks, Organization & Mocking Strategy

**Project:** Daily UK Lead Pipeline for Raw Ideas.
**Generated:** Phase 3 of acquire-codebase-knowledge workflow. All claims traceable to source files, config, or terminal output. Unknowns marked `[TODO]`; team-intent gaps marked `[ASK USER]`.

---

## 1. Test framework

| Item | Value | Evidence |
|------|-------|----------|
| Test framework | `pytest` | `requirements.txt` line 12 (`pytest>=8.0.0`) |
| Async test support | `pytest-asyncio` | `requirements.txt` line 13 (`pytest-asyncio>=0.23.0`) |
| Test runner | `pytest` (CLI); tests are `async def` run via `asyncio.run(main())` | test files define `async def main()` and `if __name__ == "__main__": asyncio.run(main())` |
| Assertion style | Plain Python `assert`/print-based reporting (not pytest assertions observed) | `tests/` files use `print(...)` and `[OK] ... passed!` messages rather than `assert` |
| Coverage tooling | None declared | `requirements.txt` has no coverage/pytest-cov |

No `pytest.ini`, `pyproject.toml`, `setup.cfg`, `conftest.py`, or `tox.ini` found in root. `[TODO]` confirm no hidden pytest config.

---

## 2. Test file organization

| Test file | Location | What it tests | Evidence |
|-----------|----------|---------------|----------|
| `test_week2.py` | `tests/test_week2.py` | Call script engine, video audit generator, follow-up workflow, metrics dashboard | `tests/test_week2.py` docstring + four `test_*` async functions |
| `test_week2_from_scripts.py` | `tests/test_week2_from_scripts.py` | Same four areas, importing call_script/video_audit from `stages/` instead of `scripts/` | `tests/test_week2_from_scripts.py` imports `from stages.call_script import ...`, `from stages.video_audit import ...` |

Note: `tests/test_week2_from_scripts.py` imports `from stages.call_script import get_script_engine` and `from stages.video_audit import ...`, but `stages/call_script.py` and `stages/video_audit.py` do **not** exist — those files live in `scripts/`. The test therefore appears to reference non-existent module paths (a potential copy/paste bug). The working version is `tests/test_week2.py` which imports from `scripts/`.

Both test files insert the repo root onto `sys.path` (`sys.path.insert(0, str(Path(__file__).parent.parent))`) to import from `scripts.*`.

---

## 3. Areas covered by tests

| Area | Covered? | Evidence |
|------|----------|----------|
| Call script / objection handling | Yes | `test_call_script()` in `test_week2.py` |
| Video audit generator | Yes | `test_video_audit()` |
| Follow-up workflow | Yes | `test_followup_workflow()` |
| Metrics dashboard | Yes | `test_metrics_dashboard()` |
| Scout stage | No | No dedicated test file |
| Researcher stage | No | No test file exercises `stages/researcher.py` directly |
| Profiler stage | No | No test file exercises `stages/profiler.py` |
| Coordinator stage | No | No test file exercises `stages/coordinator.py` |
| `pipeline.py` orchestrator | No | No test file exercises `pipeline.py` |
| `config_loader.py` | Yes | `tests/test_config_loader.py` — config loading, env substitution |
| `export_leads.py` | No | No test file exercises `export_leads.py` |
| `Deduplicator` (deep module) | Yes | `tests/test_deduplicator.py` — all dedup match paths |
| `ContactExtractor` (deep module) | Yes | `tests/test_contact_extractor.py` — email/phone extraction |
| `CompanyHouseClient` (deep module) | Yes | `tests/test_company_house.py` — CH API calls, auth header |
| `HttpClient` (deep module) | Yes | `tests/test_http_client.py` — retry/backoff, 429 handling |
| `SEOAuditor` (deep module) | Yes | `tests/test_seo_audit.py` — all 10 SEO checks, Firecrawl 429 fallback |

The four pipeline stages (the core of the project) have **no test coverage**. Tests only cover Week 2 helper/sales tooling (call scripts, video audits, follow-up workflow, metrics dashboard).

---

## 4. Mocking strategy

| Aspect | Approach | Evidence |
|--------|----------|----------|
| External API mocking | None — tests use real class constructors with hardcoded test data, not mocked HTTP | `test_video_audit()` constructs `BusinessAuditData`/`CompetitorData` directly; `test_metrics_dashboard()` calls `dashboard.record_call()` directly |
| Network calls | No `responses`/`respx`/`httpx-mock` library declared | `requirements.txt` has no HTTP-mock package |
| Ollama / Firecrawl / search APIs | Not mocked; tests avoid calling them entirely | test data is in-memory dataclasses |
| Test doubles / fakes | Hand-rolled dataclass fixtures (`BusinessAuditData`, `CompetitorData`), not mock objects | `test_week2.py` lines 92–178, 135–158 |

There is no `unittest.mock`, `pytest-mock`, or `responses` usage. Tests exercise logic in isolation by passing in-memory data rather than hitting external services.

---

## 5. How tests are run

No test script in `package.json` (not applicable — Python). No `Makefile` or `scripts/test.sh` found. Tests are executed directly:

```
python tests/test_week2.py
python tests/test_week2_from_scripts.py
```

`[ASK USER]` how the team intends to run tests (CI, pre-commit, manually) and whether `pytest` discovery (rather than `asyncio.run(main())`) is desired.

---

## 6. Test data / fixtures

- Tests build in-memory lead/audit dataclasses (e.g., "Smile Dental Clinic", Manchester, dental_practice) rather than loading fixture files.
- No `tests/fixtures/` directory or JSON/CSV fixtures found.
- Metrics dashboard tests write to `test_metrics.json` and export `test_metrics_export.csv` (temporary files created during test runs).

---

## 7. Gaps & concerns (cross-referenced with CONCERNS.md)

- Zero unit/integration tests for the four pipeline stages (scout/researcher/profiler/coordinator) and `pipeline.py` — the core business logic is untested.
- Tests reference non-existent `stages.call_script` / `stages.video_audit` in `test_week2_from_scripts.py` (those files are in `scripts/`).
- No mocking library; external services are avoided rather than mocked, so behavior under API failure/rate-limit is not tested.
- No CI pipeline configured to run tests automatically (no `.github/workflows`, etc.).

---

## Evidence

- `F:\LeadEnGen\requirements.txt` (pytest, pytest-asyncio)
- `F:\LeadEnGen\tests/test_week2.py`
- `F:\LeadEnGen\tests/test_week2_from_scripts.py`
- `F:\LeadEnGen\stages/call_script.py` does NOT exist (call script is in `scripts/call_script.py`) — confirms the import-path anomaly in `test_week2_from_scripts.py`
- `F:\LeadEnGen\scripts/` (call_script.py, video_audit.py, followup_workflow.py, metrics_dashboard.py — the modules actually tested)

---

[ASK USER] 1: Is the absence of tests for the four pipeline stages intentional, or is test coverage for scout/researcher/profiler/coordinator a gap to fill?
[ASK USER] 2: Should `tests/test_week2_from_scripts.py` be fixed to import from `scripts/` (matching `test_week2.py`), or are `stages/call_script.py`/`stages/video_audit.py` planned?
[ASK USER] 3: How are tests executed (manually via `python tests/...`, via `pytest`, or in CI)? Is there a test CI config planned?
[TODO] Confirm no `pytest.ini`/`conftest.py`/coverage config exists (none found in root listing).