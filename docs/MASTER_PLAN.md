# SEOWiz â€” Master Architecture & Implementation Plan

> **Status:** Active Development — **M0 & M1 COMPLETE**, **M2 NEXT** (see `docs/HANDOFF.md`)  
> **Product:** **SEOWiz** â€” Local-first, self-hosted All-in-One SEO Intelligence Suite (Option C)  
> **Audience:** Internal team first â†’ architected to scale into self-hosted multi-user server & Cloud SaaS later

---

## 1. Is Option C a Good Choice? (Honest Verdict)

**Yes â€” with one critical architectural rule: *"Local-First Core + Pluggable Intelligence."***

Why Option C is strong when you have no rush:
- **Unified intelligence graph (real advantage over duct-taped tools):** In Screaming Frog + AnswerThePublic + Ahrefs, crawl data, keywords, GSC clicks, semantic clusters, and logs live in separate silos. Inside SEOWiz, *one crawl + one query database* lets every module cross-reference the others automatically (e.g., *orphan page Ã— GSC impressions Ã— semantic similarity Ã— AI bot access*).
- **Zero forced monthly bill:** Everything that can run from your PC + free APIs works immediately at **\$0/month**. Paid data APIs (DataForSEO, cloud LLMs) are optional plug-in providers that unlock global Semrush/Ahrefs-grade metrics when you add keys.
- **Avoid the #1 trap:** Don't build all 10 modules simultaneously. Ship in **clean vertical milestones (M0â€“M8)** so every phase produces a working, testable SEOWiz build.

---

## 2. Your PC Reality Check (Shapes Every Tech Decision)

I inspected your machine so our architecture fits your *actual* hardware instead of crashing it:

| Resource | Detected Value | Architectural Implication |
| :--- | :--- | :--- |
| **OS** | Windows 11 Pro | Native WebView2 built in â†’ **Tauri v2** works cleanly |
| **CPU** | AMD Ryzen 5 PRO 3500U (4C / 8T) | Great for async I/O crawling + INT8 ONNX CPU inference |
| **RAM** | **5.9 GB usable** (~1.2 GB currently free) + Vega 8 (2 GB reserved) | **Rule out Electron & always-on 7B LLMs!** Use lightweight UI, lazy-loaded models, capped worker pools |
| **Drive C:** | **4.6 GB free** / 95 GB used | **Do NOT put build caches, Python venvs, crawls, or AI models on C:!** |
| **Drive D:** | **14.3 GB free** / 123.1 GB used | Put `SEOWiz` workspace, data DBs, and quantized AI models on **D:** (or external/upgraded drive later) |
| **Installed Tools** | Node `v24.22.0`, Python `3.15.0`, `uv`, Git, `winget` | Use `uv` to install a pinned **Python 3.12** venv (Py 3.15 lacks many ML/ONNX wheels!). Skip Docker/Rust during dev to save C: space. |

> [!WARNING]
> **Disk space note:** With **4.6 GB free on C:** and **14.3 GB free on D:**, we should keep our dev environment lean (no bundled Chromium duplicate â€” reuse system Edge/Chrome for JS rendering; no PyTorch â€” use **ONNX Runtime INT8** which is ~50Ã— smaller; store all app data/models under `D:\SEOWizData`). When we install Rust/Tauri later to compile the final `.exe` installer, we can point `CARGO_HOME` and `RUSTUP_HOME` to `D:` (or CI via GitHub Actions free Windows runner so your PC never compiles Rust locally!).

---

## 3. Recommended Tech Stack (Future-Proof, Lean, Scalable)

### Chosen Stack: **React 19 + TypeScript (UI) Â· Python 3.12 FastAPI (Core Engine) Â· SQLite + DuckDB (Local DB) Â· Tauri v2 (Desktop Shell)**

| Layer | Technology | Why it wins for SEOWiz |
| :--- | :--- | :--- |
| **Desktop Shell** *(packaging phase)* | **Tauri v2** (native Windows WebView2) | **~5â€“15 MB installer**, **~40â€“80 MB RAM idle** (vs. Electron's 200 MB / 400+ MB RAM), native Windows 11 **frosted glass (Acrylic/Mica)**, system tray, auto-updater, CLI & sidecar management. During early dev, run in app-mode window with zero Rust needed! |
| **Frontend UI** | **React 19 + Vite + TypeScript + Tailwind CSS v4** | Fast, modern, huge ecosystem. **`TanStack Table` (virtualized)** handles 100k+ crawled URLs smoothly; **`Apache ECharts`** powers search wheels, rank charts, geo-grids & link graphs; **`Lucide`** icons; **`Sonner`** toasts; **`cmdk`** (`Ctrl+K` palette). |
| **Core Engine / Local API** | **Python 3.12 + FastAPI + Pydantic v2** (managed by `uv`) | Single shared engine behind Desktop UI, CLI, and MCP Server. Best-in-class SEO/NLP/data ecosystem. Easy WebSocket/SSE streaming for live crawl progress and notifications. |
| **Crawler & Parser** | **`httpx` (async/HTTP2) + `selectolax` (C-speed HTML) + `extruct` (JSON-LD/Microdata/RDFa) + `trafilatura` (main content)** | 5â€“10Ã— faster and much lower RAM than BeautifulSoup/Selenium. Optional **Playwright** reusing system Edge/Chrome (zero extra browser download!) only for JS-rendered pages or raw-vs-rendered DOM diffing. |
| **Background Jobs** | **Built-in async task scheduler (`asyncio` + persistent SQLite job queue)** | Zero Redis/Celery overhead on a user's PC. Pause, resume, retry, cancel, and survive app restarts. Cleanly swappable for Redis/BullMQ/Temporal in cloud mode. |
| **Local Storage** | **SQLite** (WAL mode + FTS5 + `sqlite-vec`) **+ DuckDB** | **SQLite** = projects, settings, encrypted API keys, audit rules, job queue, vector embeddings, cached API responses. **DuckDB** = blazing-fast OLAP queries over massive crawls (1M+ URLs), server log files, and rank history without choking RAM! |
| **Local AI Runtime** | **ONNX Runtime (`onnxruntime`) + `tokenizers` + optional `llama-cpp-python` / Ollama** | Runs Hugging Face **INT8 quantized** models in **< 400 MB RAM** on CPU with zero PyTorch bloat! Optional local GGUF / Ollama for generative tasks; optional cloud LLMs via BYO API key. |
| **CLI** | **Typer + Rich** (`seowiz` command) | Clean terminal interface sharing the exact same engine calls; scriptable JSON output for automation/CI. |
| **Built-in MCP Server** | **Official Python `mcp` SDK (FastMCP)** | Both **`stdio`** (`seowiz mcp`) and **`Streamable HTTP`** (`http://127.0.0.1:8787/mcp`). Lets Antigravity, Claude Desktop, Cursor, etc. drive SEOWiz directly! |
| **Secrets Storage** | **OS Credential Vault (`keyring` â†’ Windows Credential Manager)** | Never stores API keys or Google OAuth tokens in plaintext JSON files. |
| **Scale-Up Path** | **Docker + PostgreSQL (`pgvector`) + ClickHouse** | Same FastAPI + React codebase moves to team server or Cloud SaaS by swapping the repository adapter layer â€” zero rewrite. |

### Why not Pure Node/TypeScript or Go/Rust?
- **Pure Node/TS** is nice (single language) and could work, *but* Python decisively wins on **SEO extraction (`selectolax`, `extruct`, `trafilatura`), DuckDB analytics, Hugging Face model support, clustering (`scikit-learn`/HDBSCAN), and log/NLP libraries**.
- **Go/Rust core** adds massive compile/iteration overhead (and fills your C: drive) with negligible benefit for single-site crawls (which are network-I/O-bound, not CPU-bound). You can always rewrite one hot worker in Rust later *only* if profiling ever demands it.

---

## 4. System Architecture

```mermaid
flowchart TB
    subgraph Clients["User & Agent Interfaces"]
        UI["SEOWiz Desktop UI<br/>(Tauri v2 / React 19 / Frosted Glass)"]
        CLI["SEOWiz CLI<br/>(Typer: seowiz crawl / audit / kw / logs)"]
        MCP["External AI Agents<br/>(Claude, Antigravity, Cursor)"]
    end

    subgraph Core["seowiz-engine (Python 3.12 Â· Localhost API + FastMCP)"]
        API["FastAPI REST + SSE/WebSocket"]
        MCPS["Built-in MCP Server<br/>(stdio + Streamable HTTP :8787/mcp)"]
        SVC["Shared Service Layer<br/>(Auth, Projects, Job Queue, Cache, Rules)"]

        subgraph Modules["Feature Engines"]
            M1["Crawler & Tech Audit"]
            M2["Search Listening & PAA"]
            M3["Keywords, Content & Briefs"]
            M4["Rank, Competitor & Backlinks"]
            M5["Log Analyser & Bot Verifier"]
            M6["AI Visibility / GEO Engine"]
        end

        AI["Hybrid AI Router<br/>(ONNX INT8 Local Â· Optional Ollama/GGUF Â· Cloud BYOK)"]
    end

    subgraph Data["Local Storage (D:\\SEOWizData)"]
        SQL["SQLite + FTS5 + sqlite-vec<br/>(state, cache, jobs, embeddings)"]
        DUCK["DuckDB + Parquet<br/>(huge crawls, logs, time-series)"]
        VAULT["Windows Credential Manager<br/>(API keys & OAuth tokens)"]
    end

    subgraph External["Internet & Pluggable Providers"]
        FREE["Target Sites Â· Autocomplete Â· Robots Â· Sitemaps<br/>GSC Â· GA4 Â· CrUX Â· PageSpeed Â· OpenPageRank"]
        PAID["Optional Paid APIs<br/>DataForSEO Â· Serper/SerpApi Â· OpenAI/Gemini/Claude/Perplexity"]
    end

    UI <--> API
    CLI <--> SVC
    MCP <--> MCPS
    API --> SVC
    MCPS --> SVC
    SVC --> Modules
    Modules --> AI
    Modules --> Data
    SVC --> VAULT
    Modules --> FREE
    Modules -.->|if key configured| PAID
```

### Core Engineering Guarantees
1. **Strict Adapter Pattern for Data Providers:** Every external call goes through an interface (`KeywordProvider`, `SerpProvider`, `BacklinkProvider`, `LlmProvider`, `EmbeddingProvider`). Swap free â†” paid providers with one dropdown in Settings.
2. **Aggressive Cache Layer:** Cache SERP/autocomplete/keyword/backlink responses in SQLite by `(provider, query, locale, device)` with configurable TTLs (7â€“30 days) so you never waste API credits or get rate-limited.
3. **Polite Adaptive Crawler:** Respects concurrency limits, per-host delay, auto-throttling on `429`/`503`, `robots.txt` (with optional override for your own sites), and tiered fetching (raw HTTP first â†’ Playwright JS rendering *only* when SPA markers are detected or DOM-diff mode is toggled on).
4. **Full Job Observability:** Every background crawl, AI batch, or import emits structured SSE events â†’ live progress bar, speed (URLs/sec), ETA, warnings, cancellation, and toast summary on success/failure.

---

## 5. Complete SEOWiz Module Map (Free Local vs. Optional API Keys)

Everything works immediately in **Free/Local Mode**, and upgrades cleanly when you plug in optional keys:

| # | Module | Works **\$0 / Local / Free Keys** | Unlocks With **Optional Paid Keys** |
| :--- | :--- | :--- | :--- |
| **1** | **Project Workspace & Dashboard** | Multi-project hub, health scores, crawl trends, notifications, `Ctrl+K` command palette | Team sync / multi-user RBAC (future server mode) |
| **2** | **Technical SEO Crawler** *(Screaming Frog core)* | Async crawl, subdomains/sitemaps/list mode, HTTP codes, redirect chains/loops, meta/headings/images/alt, canonicals, robots, hreflang reciprocity, JSON-LD/Schema validation, orphan detection, internal PageRank, MD5/SimHash duplicates, custom CSS/XPath/Regex extraction, **crawl-to-crawl diff**, CSV/XLSX/JSON/PDF export, optional **Playwright raw vs. JS DOM diff** | Scheduled cloud crawls (future) |
| **3** | **Search Listening & Question Explorer** *(AnswerThePublic + AlsoAsked)* | Live **autocomplete matrix** (Google, Bing, YouTube, Amazon, TikTok) across questions/prepositions/comparisons/alphabeticals, **visual radial search wheel** + tree view, CSV export, new-suggestion diff alerts | Exact search volume, CPC, KD enrichment (DataForSEO / Google Ads API); deeper live PAA trees (Serper/SerpApi) |
| **4** | **Keyword Intelligence & Clustering** | Import GSC/CSV lists, **local vector-embedding semantic clustering**, **local DeBERTa intent classification**, cannibalization detection (GSC Ã— URLs), topical cluster map | Live Keyword Magic discovery, historical volume, seasonality, keyword gap, traffic potential (DataForSEO) |
| **5** | **Content Optimizer & Briefs** | On-page scorer (NLP terms, readability, heading structure, entity NER), content-decay detection (from GSC), **local/cloud AI content briefs**, internal-link suggestions via **embedding similarity**, schema generator | SERP competitor full-page scraping & top-20 entity benchmarking (DataForSEO/Firecrawl) |
| **6** | **AI Search / GEO / AEO Suite** | **AI bot `robots.txt` audit** (`GPTBot`, `OAI-SearchBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended`), **`llms.txt` validator & generator**, no-JS LLM readability check, entity/`sameAs` audit, citation-readiness scoring | **Live Brand Visibility tracker** across ChatGPT, Gemini, Perplexity, Claude & Google AI Overviews + sentiment & citation-domain gaps |
| **7** | **Server Log File Analyser** | Stream-parse Nginx/Apache/Cloudflare/CDN logs via DuckDB, **DNS/ASN real-vs-spoofed bot verification** (Googlebot + AI bots), crawl budget waste, hit-to-index ratio, status codes seen by bots vs. users | Automated Cloudflare Logpush sync |
| **8** | **Rank Tracking & SERP Monitor** | Exact Google Search Console position/CTR/impression trends (free!), manual SERP spot-checks | Daily multi-country/city/mobile rank tracking, SERP features, volatility & Share of Voice (DataForSEO / Serper) |
| **9** | **Competitor & Backlink Explorer** | Public domain authority via **OpenPageRank API** (free tier), quick competitor sitemap/on-page comparison, outbound/broken link checks | Live backlinks, referring domains, new/lost links, anchors, Link Intersect, toxic link flags, competitor traffic & ad copy (DataForSEO Backlinks/Labs) |
| **10** | **Integrations, Performance & Reports** | **Google Search Console**, **GA4**, **CrUX** (real-user CWV), **PageSpeed Insights**, **IndexNow**, white-label HTML/PDF audit reports, webhook/Slack alerts | Automated weekly/monthly client portal emails |

---

## 6. Task-Specific AI Model Matrix (Hugging Face + Local + Cloud)

We pick the **smallest, sharpest model for each exact job** â€” never throw a huge LLM at something a 33 MB classifier does better and 100Ã— faster!

### Tier 1 â€” Always-Available Ultra-Light Local Models (ONNX INT8 Â· CPU-friendly)
Stored on `D:\SEOWizData\models` and **downloaded on demand** inside *Settings â†’ AI Models* (with progress bars, disk-size display, delete button, and integrity checksum!).

| SEO Task | Recommended Model | Size (INT8) | Why this model |
| :--- | :--- | :--- | :--- |
| **Semantic Embeddings** *(cannibalization, clustering, internal links, low-relevance outliers)* | `BAAI/bge-small-en-v1.5` *(English)* or `intfloat/multilingual-e5-small` *(100+ langs incl. Bangla)* | ~33 MB / ~118 MB | Best quality-to-size ratio; 384-dim vectors fit effortlessly in `sqlite-vec` |
| **Search Intent Classification** *(Info / Comm / Trans / Nav / Local)* | `MoritzLaurer/DeBERTa-v3-xsmall-mnli-fever-anli-ling-wanli` *(zero-shot)* | ~70â€“90 MB | Classifies thousands of keywords in seconds with no LLM cost |
| **Sentiment Analysis** *(brand mentions, AI answers, reviews)* | `cardiffnlp/twitter-roberta-base-sentiment-latest` *(or multilingual XLM-R)* | ~120 MB | Reliable Pos/Neu/Neg polarity scores for monitoring |
| **Named Entity Recognition (Entity SEO)** | `dslim/bert-base-NER` or `urchade/gliner_small-v2.1` | ~110â€“150 MB | Extracts brands, products, people, orgs & locations for entity-gap audits |
| **Near-Duplicate Detection** | *Algorithmic* MD5 + SimHash / MinHash (LSH) | 0 MB | Instant exact & near-duplicate checks, zero RAM spike |
| **Readability & Keyword Density** | *Algorithmic* (Flesch/SMOG, BM25/TF-IDF, n-grams) | 0 MB | Deterministic, explainable scores |

> **Total Tier 1 footprint if all downloaded:** **~350â€“450 MB on disk**, loaded lazily **one model at a time** (evicted after idle timeout) so RAM overhead stays **< 350 MB**!

### Tier 2 â€” Optional Local Generative LLM (GGUF via `llama.cpp` or Ollama)
Used for: rewriting titles/meta descriptions, drafting alt text, generating `llms.txt`, summarizing crawl issues, drafting content briefs/outlines, suggesting plain-English fixes.
- **Modest PC profile (â‰¤ 8 GB RAM, like current laptop):** `Qwen2.5-1.5B-Instruct` (Q4_K_M, ~1.0 GB, **only loads during active batch, then unloads immediately!**).
- **Team / Power PC profile (16â€“32 GB RAM or GPU):** `Qwen2.5-7B-Instruct` or `Llama-3.2/3.3` or `Gemma` via **Ollama** / LM Studio auto-detection.

### Tier 3 â€” Optional Cloud LLMs (BYOK)
- **OpenAI / Google Gemini / Anthropic Claude / Groq / OpenRouter**
- Mandatory *only* for **live AI Visibility (GEO) brand-mention probing** (asking real ChatGPT/Gemini/Perplexity engines if they recommend your brand), and optional for high-quality long-form content briefs or heavy batch audits.

---

## 7. Built-in CLI & MCP Server Specification

Because UI, CLI, and MCP all call the **exact same `seowiz-engine` service layer**, there is zero duplicated logic.

### How Built-in MCP Works
- **Localhost HTTP mode (when Desktop app is running):** `http://127.0.0.1:8787/mcp` (Streamable HTTP, disabled or enabled via toggle in *Settings â†’ Integrations â†’ MCP*, protected by an auto-generated local bearer token).
- **Headless `stdio` mode (works even when UI is closed):** Run `seowiz mcp` â€” any AI client (Claude Desktop, Antigravity, Cursor, VS Code) spawns it and accesses your projects, crawls, and tools directly.
- **Safety guardrails:** Read-only mode toggle, domain allowlist option, explicit rate-limit caps so an AI agent cannot accidentally spam 100k external requests or blow paid API credits.

### Planned MCP Tools (initial set)
| Tool | Purpose |
| :--- | :--- |
| `list_projects` / `create_project` | Manage SEOWiz workspaces |
| `start_crawl` / `get_crawl_status` / `get_crawl_summary` | Trigger crawls & inspect live status/KPIs |
| `query_urls` / `query_issues` / `inspect_url` | Filter crawled pages, errors, DOM diffs, schema, headers |
| `compare_crawls` | Show regressions/fixes between two crawl snapshots |
| `check_ai_readiness` | Audit `robots.txt` AI bots, `llms.txt`, and no-JS readability |
| `expand_keywords` / `get_paa_tree` | AnswerThePublic-style autocomplete & PAA expansion |
| `cluster_keywords` / `classify_intent` | Local ONNX embedding clusters & intent labels |
| `find_semantic_issues` / `suggest_internal_links` | Cannibalization, outliers & vector-matched link targets |
| `analyze_log_file` | Parse server logs & verify genuine vs. spoofed bots |
| `export_report` | Generate CSV, JSON, XLSX, or Markdown/PDF audit |

### Planned CLI Commands
```powershell
seowiz doctor                          # Check hardware, D: storage, Edge/Chrome, AI models, API keys
seowiz crawl https://example.com       # Run technical crawl (--js-render, --max-urls, --output)
seowiz audit https://example.com       # Crawl + AI-readiness + issue scorecard
seowiz keywords "kitchen cabinet"      # Autocomplete matrix + wheel data (--lang, --country, --source)
seowiz logs ./access.log               # Parse logs + bot verification summary
seowiz ai-check https://example.com    # Check GPTBot/ClaudeBot/PerplexityBot/llms.txt
seowiz serve --port 8787               # Run headless local server (for future team self-hosting)
seowiz mcp                             # Start stdio MCP server for AI agents
```

---

## 8. Data Storage & Future Scale-Up Path

- **Local Mode (Now):**
  - `D:\SEOWizData\seowiz.db` â€” **SQLite** (projects, settings, jobs, issues metadata, keyword lists, API cache, `sqlite-vec` embeddings, FTS5 search).
  - `D:\SEOWizData\analytics\` â€” **DuckDB + Parquet** per project/crawl (URL rows, links graph, redirect chains, log entries, rank history). Fast compression + instant SQL filtering across millions of rows!
  - `D:\SEOWizData\models\` â€” Downloaded ONNX INT8 / GGUF models (manageable inside UI).
  - `D:\SEOWizData\exports\` â€” Generated PDFs, CSV/XLSX reports, raw snapshots.
- **Self-Hosted Team Mode (Phase 2 scaling):**
  - Run `seowiz serve` in Docker on a company server â†’ add simple JWT/API-key auth + workspace RBAC â†’ teammates connect via browser or desktop client.
- **Cloud SaaS Mode (Phase 3 scaling):**
  - Swap SQLite â†’ **PostgreSQL (`pgvector` + TimescaleDB)**, DuckDB local files â†’ **ClickHouse / S3 Parquet**, `asyncio` job queue â†’ **Redis + BullMQ / Temporal**, add Stripe credit metering & white-label agency domains.

---

## 9. Branding, Logo & Frosted-Glass UI/UX Spec *(Recorded for Implementation)*

Uploaded logo reference:

![SEOWiz uploaded logo](../apps/web/public/brand/seowiz-logo-dark.png)

### Logo Preparation (when implementation begins)
- **Remove pure white background** â†’ generate transparent **PNGs (512, 256, 128, 64, 32 px)** + multi-size Windows **`.ico`** + crisp **SVG vector**.
- **Dark-mode contrast variant (important!):** The uploaded icon has **orange (`#FF6A00`-ish)** + **black** ring/text. On our dark-grey frosted-glass UI, the black ring segment and black `"SEO"` letters would blend in and vanish! We will create:
  - **Dark UI version:** Signature **orange** + crisp **white/light-silver** (`#F4F4F6`) replacing black.
  - **Light / PDF report version:** Original **orange + black** on white paper.
- Pair cleanly with **SEOWiz** wordmark in sidebar & splash screen.

### Visual Design System (Dark-Grey Frosted Glass + White Accent)
- **Base canvas:** Deep neutral charcoal (`#121215` â†’ `#18181C`) with subtle soft ambient radial glow so frosted glass actually *reads* as frosted glass.
- **Glass panels:** `rgba(28, 28, 33, 0.68)`, `backdrop-filter: blur(18px) saturate(135%)`, hairline border `1px solid rgba(255, 255, 255, 0.08)`, subtle top inner highlight `rgba(255, 255, 255, 0.05)`.
- **Primary accent:** Clean **White (`#FFFFFF` / `#F4F4F6`)** for active nav indicators, primary buttons, and key numbers; **Logo Orange (`#FF6A00`)** used *sparingly* for brand mark, active sparklines, and growth highlights.
- **Semantic colors (muted, readable):** Emerald (pass/gain), Amber (warning/decay), Coral-Red (critical/4xx/5xx/lost), Sky (info/crawling).
- **Typography:** **`Inter`** (or `Geist`) for UI headers/body + **`JetBrains Mono`** with `tabular-nums` for URLs, status codes, metrics, and log lines.

### UX & Feedback Standards (Non-negotiable across every screen)
- **Clear live feedback:** Determinate progress bars, URLs/sec, current stage label (*Fetching â†’ Rendering JS â†’ Validating Schema â†’ Running Embeddings*), cancel/pause buttons.
- **Toasts & inline prompts:** Every action (crawl start/finish/fail, export saved, model downloaded, API key verified, MCP toggled, error encountered) gives a crisp notification explaining **what happened + next step**.
- **Actionable issue cards:** Never just say `"Missing H1"`. Always show **Severity Â· Affected URLs Â· Why it matters Â· Exact fix suggestion Â· One-click AI rewrite / Export list / Ask via MCP**.
- **Confirmation & recovery:** Clear confirmation modal for destructive actions (delete crawl/project/model), auto-save settings, friendly empty states explaining free vs. optional API setup.
- **Simplicity first:** Clean collapsible left sidebar, top global `Ctrl+K` command bar + active project switcher + background jobs bell, no cluttered spreadsheet chaos.

---

## 10. Phased Implementation Roadmap (M0 â†’ M8)

No rushing â€” each milestone ships a **complete, working, verified** vertical slice:

| Milestone | Scope | Key "Done" Criteria |
| :--- | :--- | :--- |
| **M0 â€” Foundation & Brand** | Repo structure (`apps/web`, `services/engine`, `packages/`), `uv` Python 3.12 env on D:, SQLite/DuckDB init, Credential Vault, `seowiz doctor`, logo background removal + dark/light variants + SVG/ICO, Frosted-Glass Design System shell, toast/notification/job-SSE framework, Settings & Model/API-Key manager | App launches cleanly on Windows, frosted-glass dark UI renders smoothly, `seowiz doctor` reports PC/storage/runtime health, settings persist |
| **M1 â€” Technical SEO Crawler** *(Screaming Frog core)* | Async HTTP/2 crawler, sitemap/list/subdomain modes, `robots.txt` parser, redirect chain/loop resolver, status/HTML/meta/H1-H6/image/alt/canonical/hreflang/JSON-LD auditor, orphan & internal PageRank graph, MD5/SimHash duplicates, custom CSS/XPath/Regex extractors, virtualized 100k-row table, issue drawer with fix suggestions, crawl diff, CSV/XLSX/JSON export | Crawl a real 1,000+ page site fast within low RAM, inspect issues with actionable suggestions, compare 2 crawls, export clean report |
| **M2 â€” JS Rendering, CWV & AI-Readiness** | Optional Playwright (system Edge/Chrome) JS rendering, **raw HTML vs. rendered DOM diff**, CrUX + PageSpeed Insights integration, **AI Bot `robots.txt` matrix** (`GPTBot`, `ClaudeBot`, `PerplexityBot`, etc.), **`llms.txt` validator & generator**, no-JS LLM readability score | Detect JS-only links/canonicals, show real-user CWV, score any site's AI crawler readiness & export a valid `llms.txt` |
| **M3 â€” Search Listening (AnswerThePublic + AlsoAsked)** | Multi-source autocomplete engine (Google, Bing, YouTube, Amazon, TikTok), modifier matrix (questions/prepositions/comparisons/alphabetical), **interactive visual Search Wheel** (ECharts) + categorized lists + new-suggestion alerts, optional live PAA tree explorer | Enter any seed keyword â†’ get categorized suggestions + visual wheel + CSV export in seconds |
| **M4 â€” Local AI Engine & Semantic Intelligence** | Download manager for **Tier 1 Hugging Face ONNX INT8 models** (`bge-small` / `multilingual-e5`, DeBERTa intent, RoBERTa sentiment, NER) + lazy-loader/unloader, semantic similarity cannibalization finder, low-relevance outlier view, embedding-based **internal link recommender**, keyword clustering & intent tagging, optional **Tier 2 local GGUF/Ollama** & **Tier 3 cloud BYOK** router | All Tier 1 models run on CPU within < 400 MB RAM; cannibalization clusters, intent tags & internal-link suggestions work completely offline |
| **M5 â€” Built-in CLI & MCP Server** | Full `seowiz` CLI (`crawl`, `audit`, `keywords`, `ai-check`, `logs`, `mcp`, `serve`), **FastMCP server** (`stdio` + `Streamable HTTP :8787/mcp`), safety guardrails (read-only toggle, bearer token, domain allowlist), MCP setup copy-paste snippet generator inside Settings | Antigravity / Claude Desktop connects to SEOWiz MCP, runs an audit, reads issues, and expands keywords end-to-end |
| **M6 â€” GSC, GA4, Content Briefs & Rank Monitor** | Google Search Console & GA4 OAuth (stored in Windows Credential Manager), real clicks/CTR/impressions overlaid on crawled URLs, content decay detector, keyword cannibalization (GSC Ã— URLs), AI Content Brief builder, On-Page scorer, IndexNow pinging | Verified site pulls real GSC/GA4 data, flags decaying pages, generates data-backed SEO content briefs |
| **M7 â€” Log File Analyser, Backlinks & Paid API Plugins** | DuckDB streaming log parser (Nginx/Apache/Cloudflare), DNS/ASN **real vs. spoofed search/AI bot verification**, **OpenPageRank** free authority, optional **DataForSEO / Serper / Live AI Visibility (GEO)** plug-in connectors with aggressive SQLite caching & cost estimator | Parse a 100k+ line log file in seconds, spot spoofed bots & crawl-budget waste, seamlessly unlock full backlink/rank/GEO tracking when API keys are added |
| **M8 â€” Reports, Desktop Installer & Team-Ready Prep** | Polished white-label HTML/PDF executive reports (light orange+black logo variant), scheduled local audits + notifications, **Tauri v2 Windows installer (`.exe`/`.msi`)** with native Acrylic/Mica glass & system tray, optional Docker `seowiz serve` config for future team scaling | Installable `SEOWiz` PC app, clean onboarding, full docs & tested upgrade path to multi-user server |

---

## 11. Confirmed Decisions (Approved Before M0)

> **All 4 confirmed by project owner:**
> 1. **Location:** `D:\SEOWiz` and `D:\SEOWizData` on origin machine (now made portable via `SEOWIZ_DATA_DIR` with automatic fallback on other PCs/OSes).
> 2. **Dark-mode logo:** Black ring/text converted to crisp white on dark frosted-glass UI (orange preserved); original orange + black kept for light PDF reports.
> 3. **Default local embedding model (M4):** **English-only** (`BAAI/bge-small-en-v1.5`, ~33 MB INT8 ONNX). Multilingual stays opt-in in Settings.
> 4. **Milestone roadmap:** **M0 → M8** approved as listed above (**M0 and M1 are now complete** — see `docs/HANDOFF.md`).

Original decisions checklist kept below for context:

1. **Project folder location:** Given C: only has **4.6 GB free** and D: has **14.3 GB free**, is it okay if we place the project & data at **`D:\SEOWiz`** and **`D:\SEOWizData`** (instead of the default C: scratch folder)?
2. **Dark-mode logo tweak:** Okay to convert the **black** ring/text in your uploaded logo to **crisp white** on the dark frosted-glass UI (keeping the **orange** magnifying glass/growth bars), while keeping the original **orange + black** version for light PDF reports?
3. **Default local embedding language:** Should we default to **English-only** (`bge-small-en-v1.5`, ~33 MB â€” lighter/faster) or **Multilingual** (`multilingual-e5-small`, ~118 MB â€” supports English, Bangla, Hindi, Arabic, European languages, etc.)? *(Both can be toggled in Settings!)*
4. **Milestone approval:** Happy with **M0 â†’ M8** order (Core Shell â†’ Crawler â†’ JS/CWV/AI-Readiness â†’ AnswerThePublic â†’ Local AI â†’ CLI & MCP â†’ GSC/GA4/Content â†’ Logs & Optional Paid APIs â†’ Tauri Installer)?
