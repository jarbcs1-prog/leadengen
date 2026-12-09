# CONCERNS.md — Tech Debt, Bugs, Security Risks, Perf Bottlenecks

**Project:** Daily UK Lead Pipeline for Raw Ideas.
**Generated:** Phase 3 of acquire-codebase-knowledge workflow. All claims traceable to source files, config, or terminal output. Unknowns marked `[TODO]`; team-intent gaps marked `[ASK USER]`.

Per the skill's gotcha rule, TODOs found inside `tests/` are treated as coverage gaps (documented in TESTING.md), not production technical debt, and are listed separately below.

---

## 1. Security risks (highest priority)

| # | Concern | Severity | Evidence |
|---|---------|----------|----------|
| S1 | **Real API keys committed to `.env`** — Firecrawl, Companies House, SerpAPI, Brave Search, Google Maps, and TPS keys are present in plaintext in the committed `.env` file. | Critical | `.env` lines 2–31 (non-placeholder values); `.env.template` shows these should be placeholders |
| S2 | SMTP credentials read from `email` config section that does not exist in `config.yaml`; hardcoded default `alex@rawideas.ro` sender | Medium | `email_automation.py` lines 88–93; `config.yaml` has no `email:` section |
| S3 | TPS/CTPS and other API keys use Bearer auth transmitted over HTTPS — acceptable in transit, but key rotation/secret management is not addressed | Medium | `tps_ctps.py` `_check_api()`; no secret-manager integration found |

**Recommendation:** Remove real keys from `.env`, keep only `.env.template` with placeholders, and add `.env` to `.gitignore`. `[ASK USER]` whether the committed `.env` should be purged from git history (repo has zero commits, so history rewriting is trivial at this point).

---

## 2. Reliability / correctness bugs

| # | Concern | Severity | Evidence |
|---|---------|----------|----------|
| B1 | `tps_ctps.py` `filter_leads()` calls `asyncio.run(self.check_bulk(phones))` inside a potentially async context — nested `asyncio.run` raises `RuntimeError` if an event loop is already running. | High | `tps_ctps.py` line 221 |
| B2 | `metrics_dashboard.py` defines `record_call` **twice** (lines 105 and 411); the second definition shadows the first, so the simpler signature (without `contact_person`/`public_email`/...) is unreachable dead code. | Medium | `metrics_dashboard.py` lines 105–123 and 411–451 |
| B3 | `metrics_dashboard.py` line 149: `if niche := vertical:` uses the walrus operator on the parameter `vertical` (walrus on a bare name is valid Python 3.8+, but it's an unusual/redundant pattern); `get_niche_performance` line 251 calls `min(self.daily_metrics.keys())` which will raise `ValueError` if the dict is empty (guarded only by the `if` at line 251, which is correct, but `date.fromisoformat(min(...))` on empty would crash). | Medium | `metrics_dashboard.py` lines 149, 251 |
| B4 | `tests/test_week2_from_scripts.py` imports `from stages.call_script import ...` and `from stages.video_audit import ...`, but those modules live in `scripts/` — this test file is broken/imports non-existent paths. | Medium | `tests/test_week2_from_scripts.py` lines 16–17; `scripts/call_script.py` and `scripts/video_audit.py` exist instead |
| B5 | `pipeline.py` `run_pipeline()` does not wrap stage `run()` calls in `try/except`, so an unhandled exception in one stage aborts the whole pipeline with no partial output saved. | Medium | `pipeline.py` lines 44–73 |
| B6 | `researcher.py` line 808 hardcodes `2026-12-08_scout.json` in its standalone `main()` — not parameterized, so standalone runs are date-fixed. | Low | `researcher.py` line 808 (also `profiler.py` line 435, `coordinator.py` line 356) |
| B7 | `config.yaml` `address_resolver` section duplicates `cache_file` and other keys (lines 73 and 76 both set `cache_file`); `google_maps` duplicates `max_concurrent`/`min_request_interval`/`max_retries` (lines 60–68). Harmless (last wins) but confusing. | Low | `config.yaml` lines 70–76, 60–68 |

---

## 3. Performance bottlenecks

| # | Concern | Severity | Evidence |
|---|---------|----------|----------|
| P1 | **Firecrawl rate limiting (HTTP 429)** observed repeatedly in `pipeline.log` (e.g. lines 20–55, 103–116). Scout and Researcher scrape sequentially with `request_delay_seconds=1.0`; no backoff/retry on Firecrawl 429 (unlike Brave Search which retries). | High | `pipeline.log` lines 20–55; `scout.py` `scrape_firecrawl()` (no retry on 429); `researcher.py` `scrape_website()` (no retry on 429) |
| P2 | Researcher scrapes contact pages for 9 paths per lead (`scrape_contact_page`) **plus** the main page twice — up to ~11 Firecrawl calls per lead, compounding rate-limit exposure. | Medium | `researcher.py` `enrich_lead()` lines 568–636 |
| P3 | `search_cache.json`, address cache, and TPS cache are saved to disk on **every** write (`_save_cache` called per `_set_cache`), causing repeated disk I/O under load. | Medium | `search.py` `_set_cache()` line 139; `address_resolver.py` line 282; `tps_ctps.py` line 131 |
| P4 | Competitor analysis (Coordinator stage) runs Firecrawl SEO audit + address resolution per competitor for every lead — potentially many external calls per pipeline run. | Medium | `coordinator.py` lines 261–273; `competitor_analysis.py` `find_competitors_for_lead()` |
| P5 | No concurrent execution across leads within a stage (address enrichment in Scout loops `await` sequentially; Researcher `enrich_lead` loops sequentially). `asyncio` is used for I/O within a lead but not across leads. | Medium | `scout.py` `_enrich_signals_with_addresses()` lines 227–254 (sequential `for` + `await`); `researcher.py` `run()` lines 765–768 (sequential) |

---

## 4. Maintainability / tech debt

| # | Concern | Severity | Evidence |
|---|---------|----------|----------|
| T1 | **No test coverage for the four pipeline stages** (scout/researcher/profiler/coordinator) or `pipeline.py` — core business logic is untested. Tests only cover Week 2 helper tooling. | High | `tests/` directory contents; TESTING.md |
| T2 | `sys.path.insert(0, ...)` used to make `stages/` and repo-root imports work — fragile, depends on working directory, breaks under different invocation contexts. | Medium | `pipeline.py` line 13; `tests/test_week2.py` line 11; `scripts/record_metrics.py` line 9 |
| T3 | `analytics/` and `email_automation/` directories exist but are **empty** on disk — dead placeholder directories. `business_intelligence.py` writes to `analytics/`; `EmailAutomation.output_dir` is `email_automation`. | Low | Directory listing; `business_intelligence.py` line 19; `email_automation.py` line 85 |
| T4 | Duplicate `record_call` method in `metrics_dashboard.py` (see B2). | Medium | `metrics_dashboard.py` lines 105 & 411 |
| T5 | `config.yaml` has duplicate keys (see B7). | Low | `config.yaml` lines 60–76 |
| T6 | Stage `__init__` methods load prompts via `open('prompts/..._prompt.txt')` using relative paths — depends on CWD being the repo root. | Low | `scout.py` line 42; `researcher.py` line 49; `profiler.py` line 22; `coordinator.py` lines 27–31 |
| T7 | Inter-stage JSON schemas exist as docs (`schemas/*.json`) but are not enforced at runtime (Profiler does its own ad-hoc `_validate_profiled_leads`). | Low | `schemas/*.json`; `profiler.py` `_validate_profiled_leads()` |

---

## 5. Concerns found in tests (coverage gaps, NOT production debt)

Per the skill gotcha, these live in `tests/` and are coverage gaps, not production technical debt:

- `tests/test_week2_from_scripts.py` imports from non-existent `stages.call_script` / `stages.video_audit` (broken import paths).
- No tests for pipeline stages, `pipeline.py`, or `config_loader.py`.
- No mocking library; external services are avoided rather than mocked.

Source: TESTING.md; `tests/test_week2_from_scripts.py` lines 16–17.

---

## 6. Observability / operational gaps

| # | Concern | Severity | Evidence |
|---|---------|----------|----------|
| O1 | No CI/CD pipeline (no GitHub Actions/GitLab CI/Jenkins config found). | Medium | Directory listing (no `.github/`, `.gitlab-ci.yml`, `Jenkinsfile`) |
| O2 | No containerization (no `Dockerfile`, `docker-compose.yml`, K8s manifests). | Low | Directory listing |
| O3 | No alerting, health checks, or distributed tracing found; logging is file + stdout only. | Low | `config_loader.py` logging config; no OpenTelemetry/Sentry/PagerDuty imports |
| O4 | `pipeline.log` grows unbounded (no log rotation configured in `logging.basicConfig`). | Low | `config_loader.py` lines 62–63 (`FileHandler` without rotation) |

---

## 7. Data / compliance notes

| # | Concern | Severity | Evidence |
|---|---------|----------|----------|
| D1 | `exclusion_list.csv` has header only (no entries); `suppression_list.csv` has commented examples only — compliance lists are empty/unused. | Low | `leads/exclusion_list.csv` line 1; `leads/suppression_list.csv` lines 1–6 |
| D2 | `leads/processed_leads.json` registry (dedup across runs) is referenced in code but not observed on disk — dedup state may not persist between runs yet. | Low | `researcher.py` `_save_processed_leads()`; directory listing of `leads/` |

---

## Evidence

- `F:\LeadEnGen\.env` (committed real API keys)
- `F:\LeadEnGen\pipeline.log` (Firecrawl 429 evidence, lines 20–55, 103–116)
- `F:\LeadEnGen\tps_ctps.py` line 221 (`asyncio.run` nesting)
- `F:\LeadEnGen\scripts/metrics_dashboard.py` lines 105 & 411 (duplicate `record_call`)
- `F:\LeadEnGen\tests/test_week2_from_scripts.py` lines 16–17 (broken imports)
- `F:\LeadEnGen\stages/scout.py`, `researcher.py` (no retry on Firecrawl 429)
- `F:\LeadEnGen\pipeline.py` lines 44–73 (no try/except around stages)
- `F:\LeadEnGen\config.yaml` lines 60–76 (duplicate keys)
- Directory listing of `F:\LeadEnGen\` (no CI/CD, no Docker, empty `analytics/`/`email_automation/`)

---

[ASK USER] 1: Should the committed `.env` with real API keys be removed and `.env` added to `.gitignore` (repo has zero commits, so history can be cleaned now)?
[ASK USER] 2: Should the `asyncio.run` nesting bug in `tps_ctps.py` `filter_leads()` and the duplicate `record_call` in `metrics_dashboard.py` be fixed as part of this work, or are they known/accepted?
[ASK USER] 3: Is adding test coverage for the four pipeline stages a priority, and should `tests/test_week2_from_scripts.py` be fixed or removed?
[ASK USER] 4: Should Firecrawl 429 handling (retry/backoff like Brave Search) be added, given it's observed failing in production logs?
[TODO] Confirm whether `leads/processed_leads.json` is expected to exist (not observed on disk).