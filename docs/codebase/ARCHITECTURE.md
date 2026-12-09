# ARCHITECTURE.md — Layers, Patterns & Data Flow

**Project:** Daily UK Lead Pipeline for Raw Ideas.
**Generated:** Phase 3 of acquire-codebase-knowledge workflow. All claims traceable to source files, config, or terminal output. Unknowns marked `[TODO]`; team-intent gaps marked `[ASK USER]`.

---

## 1. Architecture style

The project is a **linear, sequential, async pipeline** with four stages, orchestrated by a single entry-point script. It is **not** a layered/domain-driven architecture — there are no `domain/`, `data/`, `infrastructure/`, or `application/` directories, and no such pattern is claimed in the code. There is no web server, no API layer, and no database; state is persisted as JSON/CSV files on disk.

Per the skill anti-patterns, only what the directory structure and code actually show is documented below.

---

## 2. Pipeline stages (the four layers)

| Stage | Module | Role | Input | Output |
|-------|--------|------|-------|--------|
| 1. Scout | `stages/scout.py` | Complaint & friction signal hunter | Search queries (from `config.yaml`) | `outputs/<date>_scout.json` — raw signals with source URLs |
| 2. Researcher | `stages/researcher.py` | Entity resolution & technical audit | Scout signals | `outputs/<date>_researcher.json` — verified leads with technical audits |
| 3. Profiler | `stages/profiler.py` | Categorization & outreach prep | Researched leads | `outputs/<date>_profiler.json` — labeled leads with outreach kits |
| 4. Coordinator | `stages/coordinator.py` | QA, dedup, ranking, competitor analysis, brief | Profiled leads | `outputs/<date>_brief.md` + `outputs/<date>_archive.json` |

Source: README "Pipeline Stages" table (lines 85–90); `pipeline.py` `run_pipeline()` (lines 22–79).

---

## 3. Orchestration flow (`pipeline.py`)

1. `load_config(args.config)` reads `config.yaml` and substitutes `${ENV}` vars from `.env` via `config_loader.py`.
2. Search cache cleanup runs via `stages.search.BraveSearch.cleanup_expired_cache()`.
3. `run_pipeline(config, target_leads, run_date)` executes stages sequentially, awaiting each `stage.run()`:
   - `Scout(config).run()` → `scout_output`
   - `Researcher(config).run(scout_output)` → `researcher_output`
   - `Profiler(config).run(researcher_output)` → `profiler_output`
   - `Coordinator(config).run(profiler_output)` → final archive
4. Each stage writes its own JSON output to `outputs/`; the Coordinator also writes the Markdown brief.

Source: `pipeline.py` lines 22–132.

CLI: `python pipeline.py --leads 10` (full), `python pipeline.py --stage scout|researcher|profiler|coordinator` (single stage, reads prior stage's output file from `outputs/`).

---

## 4. Stage implementation pattern

Every stage follows the same class-based pattern:

```python
class <Stage>:
    def __init__(self, config: Dict[str, Any]):
        # reads its config section, instantiates collaborators (SearchManager,
        # AddressResolver, TPSCTPSService, ExclusionList, SEOAuditor), loads prompt
    async def run(self, prior_stage_output) -> Dict[str, Any]:
        # core logic; writes JSON to self.output_dir / f"{run_date}_<stage>.json"
```

Common helpers repeated across stages:
- `logger = logging.getLogger(__name__)`
- `_log_failure(service, url, error)` — logs operational failures
- `_rate_limit()` — async sleep to enforce min interval between external API calls
- `httpx.AsyncClient(timeout=...)` for all external HTTP
- `json.dump(output, f, indent=2)` to persist results

Source: `scout.py`, `researcher.py`, `profiler.py`, `coordinator.py`, `search.py`, `address_resolver.py`.

---

## 5. Data flow between stages

```
config.yaml + .env
      |
      v
[Scout]  search queries -> Brave/DDG/SerpAPI -> Firecrawl scrape -> Ollama (format=json)
                                             -> AddressResolver enrichment
      |                                          -> outputs/<date>_scout.json (signals)
      v
[Researcher] signals -> Companies House (search/details/officers) -> website discovery
                      -> Firecrawl scrape of website + contact pages
                      -> contact info extraction (regex) + technical/search/tracking audit
                      -> TPS/CTPS + exclusion-list filtering
      |                      -> outputs/<date>_researcher.json (researched_leads)
      v
[Profiler] researched leads -> Ollama (format=json) labeling + outreach kit
                             -> local fallback labeling if LLM fails/retries exhausted
                             -> index key UK-{CITY}-{VERTICAL}-{SEQ}
      |                      -> outputs/<date>_profiler.json (profiled_leads)
      v
[Coordinator] profiled leads -> validate (PECR/contact/complaint flags)
                             -> deduplicate (company_number > website > fuzzy name)
                             -> rank (tier + urgency + value + contact + decision-maker)
                             -> competitor analysis (search + SEO audit + haversine distance)
                             -> Jinja2 brief + JSON archive
      |                      -> outputs/<date>_brief.md + outputs/<date>_archive.json
```

Source: stage `run()` methods; `config.yaml` stage sections; README pipeline diagram.

---

## 6. Supporting modules (collaborators)

| Module | Responsibility | Used by |
|--------|---------------|---------|
| `stages/search.py` | SearchManager with Brave (primary) → DuckDuckGo (fallback) → SerpAPI providers; disk-persistent search cache | Scout, Researcher, CompetitorAnalysis |
| `stages/address_resolver.py` | Google Maps Places/Geocode address → company resolution; disk cache | Scout, Researcher, CompetitorAnalysis |
| `stages/tps_ctps.py` | TPS/CTPS phone check service + ExclusionList CSV do-not-call list | Researcher |
| `stages/seo_audit.py` | Firecrawl-based SEO/GEO website audit (10 checks, 0–100 score) | CompetitorAnalysis |
| `stages/competitor_analysis.py` | Competitor discovery within radius (haversine), attach to leads | Coordinator |
| `stages/business_intelligence.py` | Pipeline performance analytics, daily/weekly reports | (standalone; not wired into pipeline.py run) |
| `stages/email_automation.py` | SMTP email sequences & templates (initial audit + 3 follow-ups + breakup) | (standalone; not wired into pipeline.py run) |
| `stages/sales_call_prep.py` | Pre-call research briefs | (standalone) |
| `stages/sales_negotiation.py` | Objection handling + negotiation strategies (SPIN/Sandler/Challenger) | (standalone) |
| `stages/sales_qualification.py` | BANT/MEDDIC/SPIN lead qualification | (standalone) |

Note: `business_intelligence.py`, `email_automation.py`, and the sales modules are standalone tooling — none are imported or called by `pipeline.py` or the four pipeline stages. `[ASK USER]` whether these are intended to be integrated into the pipeline run or remain offline tooling.

---

## 7. Schemas (stage contracts)

Three JSON schemas document the inter-stage data shape (descriptive, not enforced in code):
- `schemas/scout_schema.json` — `run_date`, `market`, `signals[]` (signal_id, business_name_mentioned, city_or_area, vertical, source_url, complaint_or_friction_summary, likely_service_angles)
- `schemas/researcher_schema.json` — `researched_leads[]` (lead_id, company_name, website, address, contact_person, public_email, public_phone, audit_findings, top_immediate_pains, recommended_raw_ideas_offer)
- `schemas/profiler_schema.json` — `profiled_leads[]` (index_key, labels{priority_tier, primary_service_tag, vertical_tag, outreach_channel_primary}, quick_close_thesis, outreach_kit)

Source: `schemas/*.json`. Code does not validate against these schemas at runtime (the Profiler does its own `_validate_profiled_leads` structural check).

---

## 8. Concurrency & rate-limiting model

- All stage `run()` methods are `async`; orchestration uses `asyncio.run()` / `await`.
- Each external API caller enforces its own `_rate_limit()` (min interval between requests) and, where applicable, an `asyncio.Semaphore` for max concurrency (e.g., BraveSearch `max_concurrent=1`, AddressResolver `max_concurrent=1`).
- Retry with exponential backoff on 429/timeout for Brave Search (`max_retries=3`, `backoff_base=2.0`).
- Firecrawl calls are sequential with `request_delay_seconds=1.0` between them (observed 429 rate-limiting in `pipeline.log`).

Source: `search.py`, `address_resolver.py`, `scout.py`, `researcher.py`, `pipeline.log`.

---

## 9. What is NOT present (explicitly)

- No web framework / API layer / HTTP server.
- No database or ORM; no connection pooling.
- No authentication/authorization layer (API keys are read from config/env).
- No message queue / task broker.
- No dependency injection container; collaborators are instantiated directly in stage constructors.
- No schema validation library (schemas are JSON docs only).

---

## Evidence

- `F:\LeadEnGen\pipeline.py` (orchestration, CLI)
- `F:\LeadEnGen\stages/scout.py`, `researcher.py`, `profiler.py`, `coordinator.py`
- `F:\LeadEnGen\stages/search.py`, `address_resolver.py`, `tps_ctps.py`, `seo_audit.py`, `competitor_analysis.py`
- `F:\LeadEnGen\schemas/*.json`
- `F:\LeadEnGen\config.yaml`
- `F:\LeadEnGen\README.md` (Pipeline Stages table)
- `F:\LeadEnGen\pipeline.log` (rate-limiting evidence)

---

[ASK USER] 1: Are `business_intelligence.py`, `email_automation.py`, and the `sales_*` modules intended to be invoked as part of the pipeline run, or are they intentionally offline/standalone tooling?
[ASK USER] 2: Is there an intended architectural pattern beyond the linear pipeline (e.g., should stages become pluggable workers, or is the linear orchestrator the target)?
[TODO] Confirm whether the inter-stage JSON schemas are enforced anywhere (no runtime validation library found).