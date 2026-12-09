# Daily UK Lead Pipeline for SEO, GEO and other similar technical services

Automated 4-stage lead generation and enrichment pipeline targeting UK businesses for SEO, GEO and other technical services.

## Project Structure

```
E:\Work\
├── pipeline.py                     # Main orchestrator (Scout → Researcher → Profiler → Coordinator)
├── config.yaml                     # Pipeline configuration
├── .env                            # API keys (copied from .env.template)
├── .env.template                   # API key template
├── config_loader.py                # Config + .env loader with ${ENV} substitution
├── export_leads.py                 # Lead export utility
├── exclusion_list.csv              # PECR exclusion list
├── requirements.txt                # Python dependencies
├── README.md                       # This file
│
├── stages/                         # Pipeline stages + search + competitor analysis
│   ├── scout.py                    # Stage 1: Complaint & friction signal hunter
│   ├── researcher.py               # Stage 2: Entity resolution & technical audit
│   ├── profiler.py                 # Stage 3: Categorization & outreach kits
│   ├── coordinator.py              # Stage 4: QA, dedup, ranking, competitor analysis, brief
│   ├── search.py                   # Search providers (Brave/DDG/SerpAPI)
│   ├── competitor_analysis.py      # Competitor discovery & comparison
│   ├── address_resolver.py         # UK address resolution (injected seam)
│   ├── business_intelligence.py    # Pipeline performance analytics
│   ├── company_house.py            # Companies House API client (entity resolution seam)
│   ├── contact_extractor.py        # Pure contact info extraction seam (regex over text)
│   ├── coordinator.py              # Stage 4: QA, dedup, ranking, competitor analysis, brief
│   ├── deduplicator.py             # Lead dedup seam (company_number → website → fuzzy name)
│   ├── email_automation.py         # Automated email outreach
│   ├── http_client.py              # HTTP client seam with retry/backoff
│   ├── lead_registry.py            # Processed-leads registry seam
│   ├── profiler.py                 # Stage 3: Categorization & outreach kits
│   ├── researcher.py               # Stage 2: Entity resolution & technical audit
│   ├── sales_call_prep.py          # Pre-call research briefs
│   ├── sales_negotiation.py        # Objection handling & closing
│   ├── sales_qualification.py      # BANT/MEDDIC/SPIN lead qualification
│   ├── scout.py                    # Stage 1: Complaint & friction signal hunter
│   ├── search.py                   # Search providers (Brave/DDG/SerpAPI)
│   ├── competitor_analysis.py      # Competitor discovery & comparison
│   ├── tps_ctps.py                 # TPS/CTPS compliance checking
│   └── search_cache.json           # Persistent search cache
│
├── scripts/                        # Supporting scripts
│   ├── ab_testing.py               # A/B testing for outreach kits & scripts
│   ├── call_script.py              # Call script engine
│   ├── followup_workflow.py        # Follow-up task workflow
│   ├── metrics_dashboard.py        # Metrics dashboard & reporting
│   ├── record_metrics.py           # Metrics recording
│   ├── video_audit.py              # Video audit script generator
│   └── video_audit_template.j2     # Video audit Jinja2 template
│
├── tests/                          # Test scripts
│   ├── test_week2.py               # Week 2 feature tests (from stages/)
│   └── test_week2_from_scripts.py  # Week 2 feature tests (from scripts/)
│
├── schemas/                        # JSON schemas between stages
│   ├── scout_schema.json
│   ├── researcher_schema.json
│   └── profiler_schema.json
│
├── prompts/                        # LLM prompt templates
│   ├── scout_prompt.txt
│   ├── researcher_prompt.txt
│   ├── profiler_prompt.txt
│   ├── coordinator_prompt.txt
│   └── brief_template.md
│
├── leads/                         # Suppression list & lead exports
│   ├── suppression_list.csv       # PECR suppression / opt-out list
│   ├── 2026-12-08/                # Date-based lead exports
│   └── 2026-12-09/
│
└── outputs/                       # Pipeline outputs, sorted by run date
    ├── 2023-10-01/
    │   ├── 2023-10-01_scout.json
    │   └── 2023-10-01_researcher.json
    ├── 2026-12-08/
    │   ├── 2026-12-08_scout.json
    │   ├── 2026-12-08_researcher.json
    │   ├── 2026-12-08_profiler.json
    │   ├── 2026-12-08_brief.md
    │   └── 2026-12-08_archive.json
    └── 2026-12-09/
        ├── 2026-12-09_scout.json
        ├── 2026-12-09_researcher.json
        ├── 2026-12-09_profiler.json
        ├── 2026-12-09_brief.md
        └── 2026-12-09_archive.json
```

## Pipeline Stages

| Stage | Role | Input | Output |
|-------|------|-------|--------|
| **1. Scout** | Complaint & Friction Signal Hunter | Search queries | `YYYY-MM-DD_scout.json` — raw signals with source URLs |
| **2. Researcher** | Entity Resolution & Audit | Scout signals | `YYYY-MM-DD_researcher.json` — verified leads with technical audits |
| **3. Profiler** | Categorization & Outreach Prep | Researched leads | `YYYY-MM-DD_profiler.json` — labeled leads with outreach kits |
| **4. Coordinator** | QA, Dedup, Ranking & Competitor Analysis | Profiled leads | `YYYY-MM-DD_brief.md` + `YYYY-MM-DD_archive.json` |

### Competitor Analysis (Stage 4 enhancement)

The Coordinator stage now performs competitor analysis for every lead in the final action queue. For each lead it:

1. **Finds direct competitors** in the same city and vertical using web search
2. **Compares key metrics** — Google rating, review count, website presence, booking system, photos, posts
3. **Identifies 1-3 competitive improvements** each competitor has over the lead business
4. **Saves competitor data** as part of the lead record (`competitors` + `competitor_count` fields)

This gives the sales team actionable intelligence for telephone conversations — they can reference specific competitors and their advantages during calls.

## Services Mapped

1. **Server-Side Tracking & Analytics** — Broken conversion tracking, missing attribution
2. **PPC & Google Ads** — Rising CPL, wasted spend, poor landing page alignment
3. **Local SEO & Google Business Profile** — Missing from map pack, low local calls
4. **AI Visibility (GEO & AEO)** — Invisible when buyers ask AI for recommendations
5. **Technical SEO & Web/CMS Engineering** — Slow loads, crawl issues, broken forms

## Target Verticals

healthcare_clinic, dental_practice, aesthetics_medspa, legal_solicitors,
accountants_tax, trades_construction, home_services, ecommerce_retail,
hospitality_restaurant, real_estate_lettings

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Secrets
```bash
cp .env.template .env
# Edit .env with your API keys:
# - FIRECRAWL_API_KEY (from firecrawl.dev)
# - COMPANIES_HOUSE_API_KEY (from developer.company-information.service.gov.uk)
# - BRAVE_SEARCH_API_KEY (from search.brave.com, required for competitor analysis)
```

### 3. Verify Ollama Models
```bash
# Ensure these models are pulled:
ollama pull qwen2.5-coder:14b    # Scout
ollama pull qwen3.5:4b           # Researcher
ollama pull deepseek-r1:7b       # Profiler
ollama pull qwen2.5:7b           # Coordinator
```

### 4. Run Pipeline
```bash
# Full pipeline (end-to-end test, 10 leads)
python pipeline.py --leads 10

# Run specific stage
python pipeline.py --stage scout
python pipeline.py --stage researcher
python pipeline.py --stage profiler
python pipeline.py --stage coordinator
```

### 5. Review Output
```bash
# Daily Action Brief (human-readable)
cat outputs/2026-12-09_brief.md

# JSON Archive with competitor data (for CRM import)
cat outputs/2026-12-09_archive.json | jq .
```

## Daily Action Brief Example

```markdown
# Daily Action Brief — 2026-12-09

## Run Summary
- Signals found: 47
- Leads verified: 12
- Tier A (Hot): 5
- Tier B (Warm): 4
- Blockers: ["3 leads missing public contact"]

## 🔥 Top Priority Call Queue (Tier A)
| # | Index Key | Company | City | Contact | Top Pain | Opener |
|---|-----------|---------|------|---------|----------|--------|
| 1 | UK-MAN-DEN-001 | Smile Dental | Manchester | Dr. J. Smith, 0161 2xx xxxx | Booking form 500 error, missing map pack | "Hi Dr. Smith..." |

## 🏢 Competitor Intelligence
Each lead in the archive now includes a `competitors` array with direct competitors,
their ratings, review counts and 1-3 competitive advantages for use in sales calls.

## ⚠️ Gaps to Fix Tomorrow
- [ ] 3 leads need LinkedIn lookup for email
- [ ] Trustpilot rate limited after 20 requests
```

## Compliance (UK PECR)

- ✅ Only targets **Ltd, LLP, PLC, clinics, practices** (no sole traders without consent)
- ✅ Uses **publicly available** contact info only (Companies House, website, ICO)
- ✅ Maintains **suppression_list.csv** for opt-outs (stored in `leads/`)
- ✅ Includes opt-out line in every email: *"Reply 'remove' to unsubscribe"*
- ✅ TPS/CTPS screening for telephone outreach

## Configuration

Edit `config.yaml` to customize:
- Search queries & target verticals/cities
- Model assignments per stage
- Audit checklists
- Priority tier thresholds
- Dedup sensitivity

## Model Recommendations

| Stage | Model | Why |
|-------|-------|-----|
| Scout | `qwen2.5-coder:14b` | Structured extraction, follows JSON schema |
| Researcher | `qwen3.5:4b` | Fast reasoning for audit analysis |
| Profiler | `deepseek-r1:7b` | Creative UK B2B outreach copy |
| Coordinator | `qwen2.5:7b` | Logical ranking & QA |

## Troubleshooting

| Issue | Fix |
|-------|-----|
| "No signals found" | Check Firecrawl API key, increase search queries in config |
| "Companies House 401" | Verify API key at developer.company-information.service.gov.uk |
| "Ollama connection failed" | Ensure `ollama serve` running, check `OLLAMA_BASE_URL` |
| "JSON parse error" | Lower temperature in config, check model supports `format=json` |
| "No competitors found" | Ensure BRAVE_SEARCH_API_KEY is configured in .env |

## Architecture & Deep Modules

The pipeline stages depend on injected **seams** (protocols) rather than concrete implementations, so each concern can be tested in isolation:

| Seam / deep module | File | Responsibility | Injected into |
|--------------------|------|----------------|---------------|
| Address resolver | `stages/address_resolver.py` | Google Maps address → company resolution (`AddressResolverProtocol`) | Scout, Researcher, CompetitorAnalysis |
| Companies House client | `stages/company_house.py` | UK company registry search/details/officers | Researcher |
| Contact extractor | `stages/contact_extractor.py` | Pure regex email/phone extraction from scraped text | Researcher |
| Lead registry | `stages/lead_registry.py` | `processed_leads.json` load/save/is_processed/mark_processed | Researcher, Coordinator |
| Deduplicator | `stages/deduplicator.py` | company_number → website → fuzzy-name dedup with tier-preference merge | Coordinator |
| HTTP client | `stages/http_client.py` | httpx wrapper with 429 retry/backoff (`HttpClientProtocol`) | CompanyHouseClient |

Researcher and Coordinator constructors accept optional seam instances (defaulting to the real implementations), so existing invocation (`python pipeline.py`) is unchanged. Fixes applied: TPS/CTPS `asyncio.run()` nesting crash removed; duplicate `metrics_dashboard.record_call` eliminated.

## License

Internal tool for Raw Ideas (rawideas.ro) — not for redistribution.
