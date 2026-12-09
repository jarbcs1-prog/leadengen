# INTEGRATIONS.md — External APIs, Databases, Auth, Monitoring

**Project:** Daily UK Lead Pipeline for Raw Ideas.
**Generated:** Phase 3 of acquire-codebase-knowledge workflow. All claims traceable to source files, config, or terminal output. Unknowns marked `[TODO]`; team-intent gaps marked `[ASK USER]`.

---

## 1. External service integrations

| Service | Purpose | Config key | Auth | Evidence |
|---------|---------|------------|------|----------|
| Ollama | Local LLM inference for signal extraction, labeling, outreach-kit generation | `ollama` | None (local) | `config.yaml` lines 9–16; `config_loader.py` `get_ollama_config()`; `.env.template` `OLLAMA_BASE_URL` |
| Firecrawl | Web scraping (markdown + html) for signal enrichment, website audit, contact-page scraping | `firecrawl` | Bearer token (`api_key`) | `config.yaml` lines 19–29; `scout.py` `scrape_firecrawl()`; `researcher.py` `scrape_website()`; `seo_audit.py` `audit_website()` |
| Companies House | UK company registry search + details + officers (entity resolution) | `companies_house` | Basic Auth (API key as username, empty password) | `config.yaml` lines 31–34; `researcher.py` `_ch_auth()` (line 52) |
| Brave Search | Primary web search (free tier: 2000 queries/month) | `brave` | `X-Subscription-Token` header | `config.yaml` lines 41–45; `search.py` `BraveSearch` |
| DuckDuckGo | HTML-search fallback (no API key) | `duckduckgo` | None | `config.yaml` lines 47–50; `search.py` `DuckDuckGoSearch` |
| SerpAPI | Optional paid search provider | `serpapi` | `api_key` param | `config.yaml` lines 36–39; `search.py` `SerpAPISearch` |
| Google Maps Places API | Address → company resolution (text search, place details, geocode) | `google_maps` | `key` query param | `config.yaml` lines 53–68; `address_resolver.py` |
| TPS/CTPS API | UK cold-calling compliance (residential/corporate preference registers) | `tps_ctps` | Bearer token | `config.yaml` lines 200–207; `tps_ctps.py` `TPSCTPSService` |
| SMTP | Outbound email for outreach sequences | `email` (from_email defaults `alex@rawideas.ro`) | SMTP user/pass | `email_automation.py` `__init__` (lines 88–93); `config.yaml` has no `email` section — `[ASK USER]` |

### Credentials / env vars (from `.env.template`)

`FIRECRAWL_API_KEY`, `COMPANIES_HOUSE_API_KEY`, `SERPAPI_API_KEY`, `BRAVE_SEARCH_API_KEY`, `OLLAMA_BASE_URL`, `OLLAMA_*_MODEL`, `PIPELINE_TARGET_LEADS`, `PIPELINE_MARKET`, `PIPELINE_RUN_DATE`, `TPS_API_KEY`, `GOOGLE_MAPS_API_KEY`.

Source: `.env.template` lines 1–31.

**Security concern:** `.env` (committed to the repo) contains real, non-placeholder values for Firecrawl, Companies House, SerpAPI, Brave, Google Maps, and TPS keys. See `CONCERNS.md`.

---

## 2. Databases / storage

| Item | Detail | Evidence |
|------|--------|----------|
| Database | None. No database driver or ORM is a declared dependency. | `requirements.txt` (no pg/mysql/sqlite/sqlalchemy/prisma) |
| Persistence | JSON files on disk (`outputs/`, `leads/`) and CSV (`exclusion_list.csv`, `suppression_list.csv`) | `pipeline.py` stage outputs; `export_leads.py`; `tps_ctps.py` `ExclusionList` |
| Caches | Disk JSON caches: `search_cache.json` (present), `address_resolver_cache.json`, `tps_ctps_cache.json` (code-referenced, not observed on disk) | `search.py` `_save_cache()`; `address_resolver.py` `_save_cache()`; `tps_ctps.py` `_save_cache()` |
| Processed-leads registry | `leads/processed_leads.json` (code-referenced, not observed on disk) | `researcher.py` `_save_processed_leads()`; `coordinator.py` `_save_processed_leads()` |

No connection pooling, migrations, or schema-migration tooling. `[TODO]` confirm no database is provisioned out-of-repo (e.g., managed PostgreSQL accessed via a secret not in config).

---

## 3. Authentication & authorization

- No user authentication, sessions, JWT, OAuth, or RBAC exists in the codebase.
- Service authentication is API-key based:
  - Ollama: none (local, trusted network).
  - Firecrawl: `Authorization: Bearer <api_key>`.
  - Companies House: `Authorization: Basic <base64(api_key:)>`, empty password.
  - Brave: `X-Subscription-Token: <api_key>`.
  - Google Maps: `key=<api_key>` query param.
  - TPS/CTPS: `Authorization: Bearer <api_key>`.
  - SMTP: `smtp_user`/`smtp_password` login with STARTTLS.

Source: `config_loader.py`; `researcher.py` `_ch_auth()`; `search.py` `BraveSearch.search()` headers; `address_resolver.py` `_make_request()`; `tps_ctps.py` `_check_api()`; `email_automation.py` `_send_smtp()`.

No API gateway, no JWT authorizer, no IAM roles. `[ASK USER]` whether API-key rotation or secret management (e.g., a secret manager) is required.

---

## 4. Monitoring, logging & observability

| Item | Detail | Evidence |
|------|--------|----------|
| Logging | Python `logging`, configured by `config_loader.load_config()`; writes to `pipeline.log` (file) + stdout (StreamHandler), `force=True` | `config_loader.py` lines 56–67; `pipeline.log` |
| Log level | Configurable via `config.yaml` `logging.log_level` (default INFO) | `config.yaml` lines 78–80; `config_loader.py` line 58 |
| Log file | `pipeline.log` | `config.yaml` `logging.log_file` |
| Log format | `%(asctime)s [%(levelname)s] %(name)s: %(message)s` | `config_loader.py` line 61 |
| HTTP request logging | `httpx` INFO lines logged to `pipeline.log` (every GET/POST with status) | `pipeline.log` lines 1–125 |
| Warnings | API failures logged as `logger.warning` via `_log_failure` | `pipeline.log` lines 20–22 (Firecrawl 429 warnings) |
| Metrics / dashboards | `scripts/metrics_dashboard.py` (`MetricsDashboard`, `DailyMetrics`, biweekly report) and `stages/business_intelligence.py` (`BusinessIntelligence`) — standalone, not wired into pipeline run; no Prometheus/Grafana/CloudWatch integration | `scripts/metrics_dashboard.py`; `stages/business_intelligence.py` |
| Alerting | None found | `[TODO]` confirm no alerting (email/Slack/PagerDuty) configured |
| Tracing | None found (no OpenTelemetry/X-Ray) | `[TODO]` |
| Health checks | None found | `[TODO]` |

---

## 5. Compliance integrations (UK)

| Item | Detail | Evidence |
|------|--------|----------|
| PECR mode | Only Ltd/LLP/PLC/clinic/practice targeted; no sole traders without consent | `config.yaml` `compliance.pecr_mode` + `allowed_company_types`; README "Compliance (UK PECR)" |
| Suppression list | `leads/suppression_list.csv` (commented examples only) | `leads/suppression_list.csv` |
| Exclusion list | `leads/exclusion_list.csv` (header only; no entries) | `leads/exclusion_list.csv` |
| TPS/CTPS screening | Telephone numbers checked against TPS/CTPS; fail-open if API unconfigured | `config.yaml` `tps_ctps`; `tps_ctps.py` |
| Opt-out text | "Reply 'remove' to unsubscribe" in emails | README line 194; `profiler.py` email body PS |

---

## 6. What is NOT integrated

- No CRM integration (no Salesforce/HubSpot/etc.).
- No email-sending service provider (SendGrid/Mailgun/SES) — only raw SMTP.
- No Slack/Teams/webhook notifications.
- No cloud provider SDK (no boto3/azure-sdk) despite AWS/Azure skills being listed in the environment.
- No database, no data warehouse, no ETL orchestration (no Airflow/Prefect/Dagster).
- No CI/CD (no GitHub Actions/GitLab CI/Jenkins config found).

---

## Evidence

- `F:\LeadEnGen\.env.template` (env var inventory)
- `F:\LeadEnGen\config.yaml` (all service config sections)
- `F:\LeadEnGen\.env` (committed real keys — security concern)
- `F:\LeadEnGen\stages/search.py`, `address_resolver.py`, `tps_ctps.py`, `seo_audit.py`, `researcher.py` (`_ch_auth`)
- `F:\LeadEnGen\stages/email_automation.py` (SMTP)
- `F:\LeadEnGen\scripts/metrics_dashboard.py`, `stages/business_intelligence.py` (monitoring placeholders)
- `F:\LeadEnGen\config_loader.py` (logging config)
- `F:\LeadEnGen\pipeline.log` (runtime log evidence)
- `F:\LeadEnGen\leads/exclusion_list.csv`, `leads/suppression_list.csv`
- `F:\LeadEnGen\README.md` (Compliance section)

---

[ASK USER] 1: `config.yaml` has no `email:` section, yet `email_automation.py` reads `self.config.get('email', {})` with hardcoded defaults. Is SMTP email configured via env/defaults only, or is a missing `email` config section a gap?
[ASK USER] 2: Is secret management (rotation, a secrets manager) required, or is the committed `.env` acceptable for this internal tool?
[ASK USER] 3: Are monitoring/alerting (metrics dashboards, alerts, health checks) in scope, or are `metrics_dashboard.py`/`business_intelligence.py` offline reporting tools only?
[TODO] Confirm no CRM, email ESP, or cloud-SDK integration exists (none found in dependencies or imports).