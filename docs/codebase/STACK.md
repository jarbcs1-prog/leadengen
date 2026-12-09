# STACK.md — Technology Stack

**Project:** Daily UK Lead Pipeline for Raw Ideas (rawideas.ro) — automated 4-stage lead generation pipeline targeting UK businesses for technical services (server-side tracking, PPC/Google Ads, local SEO/GBP, AI visibility/GEO/AEO, technical SEO/web engineering).

**Generated:** Phase 3 of acquire-codebase-knowledge workflow. All claims traceable to source files, config, or terminal output. Unknowns marked `[TODO]`; team-intent gaps marked `[ASK USER]`.

---

## 1. Language & Runtime

| Item | Value | Evidence |
|------|-------|----------|
| Primary language | Python 3 | `pipeline.py` shebang `#!/usr/bin/env python3` (line 1) |
| Runtime | Local CPython interpreter; standalone scripts, no container, no web server | `pipeline.py`, `export_leads.py` invoked via `python pipeline.py` (README Quick Start) |
| LLM runtime | Ollama (local LLM inference), base URL `http://localhost:11434` | `config.yaml` `ollama.base_url`; `.env.template` `OLLAMA_BASE_URL`; `config_loader.py` `get_ollama_config()` |
| Models per stage | Scout: `qwen2.5-coder:14b`; Researcher: `qwen3.5:4b`; Profiler: `deepseek-r1:7b`; Coordinator: `qwen2.5:7b` | `config.yaml` `ollama.models`; README "Model Recommendations" table |
| Temperature | 0.1 (low, structured output) | `config.yaml` `ollama.temperature` |
| Async concurrency | `asyncio` throughout all stages | `pipeline.py` `async def run_pipeline`; stage `run()` methods are `async` |
| HTTP client | `httpx` (async) | `requirements.txt` line 2; `httpx.AsyncClient` used in every stage |
| Python version | Not pinned in repo | `requirements.txt` has no `python_requires`; `[TODO]` confirm minimum Python version |

No web framework, no ORM, no database driver is declared as a dependency. Data is persisted as JSON/CSV files on disk.

---

## 2. Frameworks & Libraries

### Production dependencies (`requirements.txt`)

| Package | Version | Purpose | Evidence |
|---------|---------|---------|----------|
| httpx | >=0.27.0 | Async HTTP client for all external API calls | `requirements.txt` line 2 |
| pyyaml | >=6.0 | YAML config parsing (`config.yaml`) | `requirements.txt` line 3 |
| python-dotenv | >=1.0.0 | `.env` loading with `${ENV}` substitution | `requirements.txt` line 4; `config_loader.py` line 9 |
| jinja2 | >=3.1.0 | Jinja2 templates for brief markdown and email bodies | `requirements.txt` line 5; `coordinator.py` `jinja2.Template`; `email_automation.py` `jinja2.Template` |
| beautifulsoup4 | >=4.12.0 | HTML parsing for DuckDuckGo search scraping | `requirements.txt` line 6; `search.py` `BeautifulSoup` |
| orjson | >=3.9.0 | Optional faster JSON parsing | `requirements.txt` line 9 (commented "Optional") |

### Development / test tooling (`requirements.txt`, dev section)

| Package | Version | Purpose | Evidence |
|---------|---------|---------|----------|
| pytest | >=8.0.0 | Test framework | `requirements.txt` line 12 |
| pytest-asyncio | >=0.23.0 | Async test support | `requirements.txt` line 13 |

Linters, formatters, type checkers: none declared in `requirements.txt`. `[ASK USER]` whether the team enforces black/ruff/mypy locally.

---

## 3. What is NOT in the stack

- No web framework (FastAPI/Flask/Django absent) — `metrics_dashboard.py` docstring mentions "FastAPI-based dashboard with WebSocket updates" but no FastAPI import or dependency exists in the repo. `[ASK USER]` whether a dashboard is planned or the docstring is aspirational.
- No database (PostgreSQL/MySQL/SQLite/Prisma/SQLAlchemy absent) — storage is JSON/CSV files on disk (`outputs/`, `leads/`, cache JSON files).
- No containerization: no `Dockerfile`, `docker-compose.yml`, or Kubernetes manifests found.
- No CI/CD config: no `.github/workflows`, `.gitlab-ci.yml`, `Jenkinsfile`, etc.

---

## Evidence

- `F:\LeadEnGen\requirements.txt`
- `F:\LeadEnGen\config.yaml` (ollama, firecrawl, companies_house, serpapi, brave, duckduckgo, google_maps, tps_ctps sections)
- `F:\LeadEnGen\.env.template`
- `F:\LeadEnGen\config_loader.py`
- `F:\LeadEnGen\pipeline.py`
- `F:\LeadEnGen\README.md`

---

[ASK USER] 1: Confirm the minimum supported Python version and whether the team pins it (e.g., in a `.python-version` or pyproject.toml).
[ASK USER] 2: Confirm whether linting/formatting/type-checking tooling (black, ruff, mypy) is expected but not yet declared.
[ASK USER] 3: Is the FastAPI metrics dashboard in `metrics_dashboard.py` docstring planned work, or should the docstring be treated as aspirational/not implemented?