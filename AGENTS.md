# AGENTS.md — SEOWiz Context & Engineering Rules

Read this file first before making any changes to the **SEOWiz** repository.

## 1. Product Identity & Confirmed Decisions
- **Name:** **SEOWiz**
- **Product model:** Option C — *Local-first, self-hosted All-in-One SEO Intelligence Suite* (*Local-First Core + Pluggable Intelligence*: core runs at $0/month offline/local/free-tier; paid APIs like DataForSEO or cloud LLMs are optional BYOK plug-ins).
- **Audience:** Internal team first, cleanly architected so `seowiz-engine` can scale later to Docker multi-user self-hosted server and Cloud SaaS (Postgres/`pgvector` + ClickHouse).
- **Confirmed branding & defaults:**
  - **Logo:** Processed transparent assets committed in `apps/web/public/brand/` (regeneratable via `scripts/process_logo.py`). Dark UI uses orange (`#FF6A00`) + crisp white (`#F4F4F6`). Light PDF reports use original orange + black (`seowiz-logo-light.png` / `seowiz-mark-light.png`).
  - **UI style:** Dark-grey frosted glass (`rgba(28,28,34,0.62)`, `backdrop-filter: blur(20px)`, subtle ambient radial gradient, hairline `rgba(255,255,255,0.085)` borders), **white primary accent**, **sparing `#FF6A00` brand orange**, `Inter` + `JetBrains Mono` (`tabular-nums`). Keep UI simple, calm, and explicit (toasts on success/fail, confirmation modals for destructive actions, actionable *why it matters* + *how to fix* suggestions).
  - **Default local embedding model (M4):** **English-only** `BAAI/bge-small-en-v1.5` (INT8 ONNX, ~33 MB). Multilingual (`intfloat/multilingual-e5-small`) stays opt-in in Settings.
  - **Storage location:** Never commit data/DB/models. Configurable via `SEOWIZ_DATA_DIR` (defaults to `D:\SEOWizData` on Windows if `D:\` exists, else `%LOCALAPPDATA%\SEOWizData` on Windows, else `~/.seowiz-data` on macOS/Linux).

## 2. Current Milestone Status
- **DONE — M0:** Foundation, SQLite WAL + DuckDB helper, OS Credential Vault (`keyring`), AI models registry, System Doctor, SSE EventBus, logo processing, frosted-glass React 19 UI shell, `Ctrl+K` palette, Overview, Projects, Settings.
- **DONE — M1:** Async HTTP/2 Technical SEO Crawler (`spider`/`sitemap`/`list`), `robots.txt`, XML sitemaps, manual redirect chain & loop resolver, `selectolax` Lexbor HTML5 parser, custom CSS/Regex extractors, BFS depth, orphan detection, internal PageRank, MD5 + SimHash near-duplicates, hreflang reciprocity, JSON-LD validation, 30+ actionable SEO rules, DuckDB store, crawl-to-crawl diff, URL Inspector drawer, CSV/JSON/multi-sheet XLSX exports, CLI `seowiz crawl`.
- **NEXT — M2:** JS Rendering (Playwright reusing system Edge/Chrome — do NOT force-download bundled Chromium), Raw HTML vs. Rendered DOM diff, CrUX + PageSpeed Insights API integration, AI Bot `robots.txt` matrix (`GPTBot`, `OAI-SearchBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended`), `llms.txt` validator & generator, no-JS LLM readability score.
- **Full roadmap & specs:** Read `docs/HANDOFF.md` and `docs/MASTER_PLAN.md`.

## 3. Hard Engineering Rules
1. **Zero fake/mock data.** Unbuilt modules display clean roadmap previews (`ModulePreviewPage.tsx`). Every metric shown in live pages must come from real local DB/API responses.
2. **Keep it lean on RAM & disk.** Do NOT switch to Electron, do NOT pull PyTorch, do NOT bundle a duplicate Chromium binary. Prefer `selectolax` (`lexbor`), DuckDB, SQLite, and **ONNX Runtime INT8** models with lazy loading/unloading.
3. **Note on `selectolax >= 1.0`:** Always import `from selectolax.lexbor import LexborHTMLParser` (the old `selectolax.parser` Modest backend raises `ImportError`).
4. **Shared service layer:** Desktop UI, CLI (`cli.py`), and upcoming MCP server (`M5`) must ALL call the same `seowiz` Python modules — never duplicate business logic inside FastAPI routes.
5. **Secrets go in OS Credential Vault (`vault.py` / `keyring`).** Never store API keys or OAuth tokens in SQLite or plaintext JSON.
6. **Hardware awareness:** Original dev PC had 5.9 GB usable RAM and low `C:` space. Keep defaults safe for modest laptops (Tier 2 larger LLMs remain opt-in/auto-detected via Ollama or Cloud BYOK).

## 4. Repository Layout
```text
SEOWiz/
├── AGENTS.md                        # This file (agent context)
├── README.md                        # Human overview & quick start
├── start-seowiz.ps1 / .sh           # Portable local dev launchers
├── scripts/process_logo.py          # Transparent dark/light logo & .ico generator
├── docs/
│   ├── HANDOFF.md                   # Exact M0+M1 state & M2 implementation spec
│   ├── SETUP_NEW_MACHINE.md         # Cross-platform setup & starter prompt
│   ├── MASTER_PLAN.md               # Full architecture, AI matrix, CLI/MCP, M0-M8
│   └── SEO_INDUSTRY_BLUEPRINT.md    # Industry analysis, PDF critique & feature taxonomy
├── services/engine/                 # Python 3.12 FastAPI + Typer + DuckDB + SQLite
│   ├── pyproject.toml
│   ├── src/seowiz/
│   │   ├── config.py                # Portable SEOWIZ_DATA_DIR & default settings
│   │   ├── db.py                    # SQLite schema + DuckDB per-project connection helper
│   │   ├── vault.py                 # OS Credential Manager (keyring)
│   │   ├── jobs.py                  # Job queue + SSE EventBus
│   │   ├── models_registry.py       # Tier 1 ONNX INT8 & Tier 2 GGUF/Ollama catalog
│   │   ├── doctor.py                # Hardware, drives, browser, vault & model diagnostics
│   │   ├── audit_rules.py           # Graph metrics, SimHash/MD5, 30+ SEO rules, health score
│   │   ├── crawl_store.py           # DuckDB CRUD, filters, URL detail, diff, CSV/JSON/XLSX export
│   │   ├── crawler.py               # Async HTTP/2 crawler pipeline + cancel + SSE progress
│   │   ├── api.py                   # FastAPI REST + SSE server (:8787)
│   │   └── cli.py                   # Typer CLI (doctor, projects, crawl, serve)
│   └── tests/test_m1_crawler.py     # Self-contained E2E M1 regression test
└── apps/web/                        # React 19 + Vite + TypeScript + Tailwind v4
    ├── public/brand/                # Transparent SEOWiz PNGs, favicons & .ico
    └── src/
        ├── index.css                # Frosted-glass design tokens
        ├── types.ts                 # Shared TS interfaces
        ├── lib/api.ts               # Typed REST client + SSE subscriber
        ├── components/              # BrandLogo, Sidebar, Topbar, CommandPalette, ConfirmModal, GlassCard
        └── pages/                   # OverviewPage, ProjectsPage, CrawlerPage, SettingsPage, ModulePreviewPage
```

## 5. Verification Commands (Always Run Before Completing a Milestone)
```powershell
# Frontend typecheck + production bundle
npm --prefix apps/web run build

# CLI health & help
services/engine/.venv/Scripts/seowiz.exe doctor
services/engine/.venv/Scripts/seowiz.exe crawl --help

# M1 end-to-end crawler, rules, diff & export test (auto-cleans temp data)
services/engine/.venv/Scripts/python.exe services/engine/tests/test_m1_crawler.py
```
On macOS/Linux replace `Scripts/python.exe` with `bin/python` and `Scripts/seowiz.exe` with `bin/seowiz`.
