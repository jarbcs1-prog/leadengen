# CONVENTIONS.md — Naming, Formatting, Error Handling, Imports

**Project:** Daily UK Lead Pipeline for Raw Ideas.
**Generated:** Phase 3 of acquire-codebase-knowledge workflow. All claims traceable to source files, config, or terminal output. Unknowns marked `[TODO]`.

---

## 1. Naming conventions

| Element | Convention | Evidence |
|---------|-----------|----------|
| Modules / files | `snake_case.py` | `scout.py`, `address_resolver.py`, `competitor_analysis.py`, `business_intelligence.py` |
| Classes | `PascalCase` | `Scout`, `Researcher`, `Profiler`, `Coordinator`, `SearchManager`, `BraveSearch`, `AddressResolver`, `CompanyResolution`, `TPSCTPSService`, `ExclusionList`, `SEOAuditor`, `EmailAutomation`, `EmailRecord`, `MetricsDashboard`, `DailyMetrics` |
| Functions / methods | `snake_case` | `run()`, `enrich_lead()`, `deduplicate_leads()`, `rank_leads()`, `validate_lead()`, `find_contact_info()`, `generate_index_key()`, `get_model_name()` |
| Variables / attributes | `snake_case` | `self.config`, `self.model`, `self.output_dir`, `public_phone`, `company_number` |
| Constants / config keys | `UPPER_CASE` in `.env`; `snake_case` in `config.yaml` | `.env.template`: `FIRECRAWL_API_KEY`, `BRAVE_SEARCH_API_KEY`; `config.yaml`: `pipeline:`, `ollama:`, `scout:` |
| Enums | `PascalCase` class, `UPPER_CASE` members | `EmailStatus.PENDING`, `SequenceStep.INITIAL_AUDIT`, `ObjectionType.PRICE`, `FollowUpStatus.COMPLETED` |
| Index keys (lead IDs) | `UK-{CITY_CODE}-{VERTICAL_CODE}-{SEQ}` (e.g. `UK-MAN-DEN-001`) | `profiler.py` `generate_index_key()` (lines 88–98); `schemas/profiler_schema.json` example |
| Priority tiers | `A_HOT_FAST_CLOSE`, `B_WARM_NURTURE`, `C_LOW_FIT_SKIP` | `config.yaml` `profiler.priority_tiers`; `profiler.py` `assign_labels_locally()`; `coordinator.py` `rank_leads()` |
| Lead IDs | `L{number}` (e.g. `L001`) | `researcher.py` line 727 `"lead_id": f"L{signal_id[1:]}..."`; `schemas/researcher_schema.json` |

---

## 2. Formatting & style

- No formatter (black/ruff) or linter declared in `requirements.txt`. `[ASK USER]` whether the team enforces one locally.
- Double-quoted strings used consistently in source (e.g., `config = config.get('scout', {})`).
- 4-space indentation (standard Python), observed across all stage and script files.
- Module docstring at the top of every module (e.g., `"""STAGE 1: SCOUT — Complaint & Friction Signal Hunter..."""` in `scout.py`).
- Docstrings on public classes and methods (e.g., `def run(self) -> Dict[str, Any]: """Run the Scout stage."""`).
- Type hints on function signatures (`def __init__(self, config: Dict[str, Any]):`, `-> Dict[str, Any]`), using `typing.List`, `Dict`, `Any`, `Optional`.
- Dataclasses with `field(default_factory=...)` for mutable defaults (e.g., `CompanyResolution`, `EmailRecord`, `ExperimentVariant`).
- f-strings used for logging/print output throughout (e.g., `print(f"  [OK] Extracted {len(output['signals'])} signals")`).

No `.editorconfig`, no `pyproject.toml`, no `setup.cfg`, no `tox.ini` found in root. `[TODO]` confirm no hidden formatter config.

---

## 3. Error handling conventions

| Pattern | Description | Evidence |
|---------|-------------|----------|
| `_log_failure(service, url, error)` | Helper that logs via `logger.warning(f"{service} API failure: {url} — {error}")` | `scout.py` line 53; `researcher.py` line 180; `search.py` line 52; `address_resolver.py` line 39; `seo_audit.py` line 39 |
| `try/except httpx.TimeoutException` / `httpx.HTTPStatusError` / `Exception` | Granular HTTP error handling around every external API call; returns `{}` or `[]` on failure (fail-soft) | `scout.py` `scrape_firecrawl()` (lines 70–87); `researcher.py` `scrape_website()` (lines 199–216); `search.py` `BraveSearch.search()` (lines 169–217) |
| Fail-open on missing API keys | If an API key is a placeholder (e.g. `your_brave_key_here`) or missing, returns empty results rather than crashing | `search.py` line 142 `if not self.api_key or ... == 'your_brave_key_here': return []`; `tps_ctps.py` line 116 `skip_on failure` fail-open |
| `resp.raise_for_status()` | Raising on non-2xx HTTP status, caught by the except blocks above | `scout.py` line 74; `researcher.py` line 79 |
| Print statements for user-facing status | `[OK]`, `[!]`, `[X]`, `[*]`, `[ADDR]` prefixed print statements alongside logging | observed across all stages |
| `force=True` in `logging.basicConfig` | Overrides any existing logging configuration | `config_loader.py` line 66 |

No `try/except` around the orchestration itself beyond per-stage `try` in `pipeline.py` cache cleanup (lines 30–37). No custom exception hierarchy. `[TODO]` confirm whether unhandled stage exceptions should abort the whole pipeline (currently `run_pipeline` does not wrap stage calls in try/except).

---

## 4. Import conventions

| Convention | Description | Evidence |
|------------|-------------|----------|
| `sys.path.insert(0, ...)` for sibling packages | `pipeline.py` inserts `stages/` so `from stages.scout import Scout` works | `pipeline.py` line 13 |
| Tests / scripts insert repo root on `sys.path` | `sys.path.insert(0, str(Path(__file__).parent.parent))` | `tests/test_week2.py` line 11; `scripts/record_metrics.py` line 9 |
| Relative-style imports avoided | All imports are absolute (`from stages.search import ...`, `from config_loader import ...`) | across stage modules |
| Standard-library imports first, then third-party, then local | Observed import ordering in most modules (e.g., `scout.py`: json/asyncio/httpx/re/logging..., then `from config_loader import ...`, `from stages.search import ...`) | `scout.py` lines 5–16 |
| No `import *` | Not observed anywhere | — |
| No type-alias modules | No `types.py` found | `[TODO]` confirm none exists |

Path aliases (e.g., `@/foo`): none — this is not a TypeScript project; `tsconfig.json` does not exist. `[TODO]` confirm no Python path-config mechanism (e.g., `PYTHONPATH`, `.pth` files) is relied upon.

---

## 5. Configuration conventions

- Single YAML config: `config.yaml`, loaded by `config_loader.load_config()`.
- `.env` provides secrets; `.env.template` is the checked-in placeholder template.
- All secrets use `${ENV_VAR}` substitution in `config.yaml` (e.g., `api_key: "${FIRECRAWL_API_KEY}"`).
- Missing env vars fall back to keeping the placeholder and printing a warning (`config_loader.py` lines 45–48).
- Each stage reads only its own config section (`config.get('scout', {})`, `config.get('researcher', {})`, etc.) plus shared sections (`ollama`, `firecrawl`).
- `get_model_name(config, stage)` and `get_ollama_config(config)` helper functions centralize model selection.

Source: `config_loader.py`, `config.yaml`, `.env.template`.

---

## 6. Persistence conventions

- Stage outputs written as JSON with `json.dump(output, f, indent=2)` to `outputs/<date>_<stage>.json` (scout/researcher/profiler) and `outputs/<date>_brief.md` + `outputs/<date>_archive.json` (coordinator).
- Date-stamped directories under `outputs/` and `leads/` (e.g., `outputs/2026-12-09/`).
- Disk caches: `search_cache.json` (search), `address_resolver_cache.json` (address), `tps_ctps_cache.json` (TPS/CTPS) — referenced in code; `search_cache.json` present on disk, others not observed.
- Processed-leads registry: `leads/processed_leads.json` (referenced in `researcher.py` and `coordinator.py`; not observed on disk).

---

## Evidence

- `F:\LeadEnGen\pipeline.py` (imports, sys.path, print prefixes)
- `F:\LeadEnGen\stages/scout.py`, `researcher.py`, `profiler.py`, `coordinator.py`, `search.py`, `address_resolver.py`, `tps_ctps.py`
- `F:\LeadEnGen\config_loader.py` (logging force=True, env var warning)
- `F:\LeadEnGen\config.yaml` (tier names, model names, ${ENV} substitution)
- `F:\LeadEnGen\.env.template` (UPPER_CASE secrets)
- `F:\LeadEnGen\schemas/profiler_schema.json` (index key example)
- `F:\LeadEnGen\requirements.txt` (no formatter/linter declared)

---

[ASK USER] 1: Does the team enforce a formatter/linter (black, ruff, flake8, mypy) locally despite none being declared in requirements.txt?
[ASK USER] 2: Should an unhandled exception in one pipeline stage abort the entire run, or should stages be more fault-tolerant?
[TODO] Confirm no `.editorconfig`, `pyproject.toml`, `setup.cfg`, or `.pth`/PYTHONPATH path configuration exists (none found in root listing).