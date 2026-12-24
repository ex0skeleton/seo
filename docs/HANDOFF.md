# SEOWiz — Development Handoff Snapshot (End of M1 → Ready for M2)

**Last updated:** 2026-12-24  
**Origin machine:** Windows 11 Pro · Ryzen 5 PRO 3500U · 5.9 GB usable RAM · `C:` ~0.77 GB free · `D:` ~12.67 GB free  
**Repo:** `https://github.com/ex0skeleton/seo.git` (`main` branch)

---

## 1. Completed & Verified Milestones

### M0 — Foundation, Branding & Frosted-Glass Shell (`COMPLETE`)
- Python 3.12 engine (`services/engine`) with FastAPI, Pydantic v2, Typer, Rich, SQLite (WAL mode), DuckDB helper, OS Credential Vault (`keyring` → Windows Credential Manager), async job queue + SSE `/api/events`.
- Processed transparent brand assets committed in `apps/web/public/brand/` via `scripts/process_logo.py` (orange + white dark-mode variants, orange + black light/PDF variants, icon-only marks, favicons, multi-size `seowiz.ico`).
- Frosted-glass dark-grey React 19 + Vite + Tailwind v4 UI (`apps/web`) with:
  - Collapsible sidebar, live `Engine Online`/`Offline` pill, project switcher, `Ctrl K` command palette, notifications bell, Sonner toasts, `ConfirmModal`.
  - Working pages: `OverviewPage`, `ProjectsPage`, `SettingsPage` (General & Storage, AI Models Registry, OS API Key Vault with 8 providers, System Doctor).
- Visually verified via browser screenshot: crisp glass depth, clean logo transparency (zero white box or dark seam), zero console errors, zero HTTP >=400 errors.

### M1 — Technical SEO Site Crawler (`COMPLETE`)
- Added `selectolax>=0.3.28` (Lexbor HTML5 backend) and `openpyxl>=3.1.5`.
- **SQLite tables added:** `crawls`, `custom_extractors`.
- **Per-project DuckDB tables:** `crawl_urls`, `crawl_links`, `crawl_issues`.
- **Capabilities live:**
  - Modes: `spider` (recursive internal), `sitemap` (XML + `<sitemapindex>`), `list` (pasted URLs).
  - Polite async HTTP/2 fetching (`httpx`), `robots.txt` check (toggleable), auto-throttle on `429`/`503`, 2 MB HTML body cap, live SSE progress + clean cancellation.
  - Manual redirect chain & loop detection (`301`/`302`/`303`/`307`/`308`).
  - Title/meta description length & approximate Google desktop pixel width, H1–H6 + hierarchy skip, word count, canonical status (`self`/`cross_url`/`cross_domain`/`missing`/`multiple`), meta robots + `X-Robots-Tag`, indexability reason, images missing alt, Open Graph basics, JSON-LD `@type` + syntax/`@context` errors, `hreflang` extraction & reciprocity validation, MD5 exact hash + 64-bit SimHash near-duplicates, custom CSS/Regex extractors.
  - Post-crawl graph: BFS click depth, inlink counts, sitemap-aware orphan detection, 20-iteration **internal PageRank (LinkRank)**.
  - 30+ actionable audit rules (severity + *why it matters* + *how to fix*) + smooth exponential Health Score (0–100).
  - UI (`CrawlerPage.tsx`): launch configurator, extractors drawer, live progress bar, KPI scorecard, Issues tab, URLs explorer (search/status/indexability/orphan/rule filter, sorting, pagination) + slide-over **URL Inspector Drawer**, **Crawl Diff** tab, and **CSV / JSON / multi-sheet XLSX** export tab.
  - CLI: `seowiz crawl <url> [--max-urls] [--mode] [--concurrency] [--ignore-robots] [--export csv|json|xlsx]`.
- **M0 polish fixes also applied:** `Ctrl K` badge in `Topbar.tsx`, `shrink-0 whitespace-nowrap` on `Downloads in M4` pill in `SettingsPage.tsx`, clean icon mark + `SEOWiz` wordmark on `OverviewPage.tsx`.

### Verified Test Results (Origin Machine)
- `npm --prefix apps/web run build` → **PASSED** (`dist/assets/index-*.js` ~364 kB, CSS ~40 kB).
- `seowiz.exe doctor` → **PASSED** (Python 3.12.12, Edge detected, WinVaultKeyring OK).
- `seowiz.exe crawl --help` → **PASSED**.
- `services/engine/tests/test_m1_crawler.py` → **`M1_E2E_ALL_PASSED`**:
  - Local HTTP fixture with intentional SEO defects: 7 URLs crawled, smoothed Health Score `36.2`.
  - Fired 15 rules simultaneously (`broken_outbound_link`, `duplicate_h1`, `duplicate_title`, `exact_duplicate_content`, `hreflang_no_return`, `http_4xx`, `images_missing_alt`, `insecure_http`, `invalid_schema`, `missing_canonical`, `missing_h1`, `missing_meta_desc`, `redirect_chain`, `thin_content`, `title_too_short`).
  - Verified custom CSS extractor (`Price -> $99`), JSON-LD `Organization`, 2-hop redirect chain, orphan detection, crawl diff (`+1 / -6` URLs), CSV/JSON/XLSX exports.

---

## 2. Known Minor Notes / Polish Ideas
1. On initial cold boot of `start-seowiz.ps1`, if the UI loads slightly before uvicorn binds `:8787`, the topbar briefly shows `Offline` before SSE reconnects. A small retry/exponential backoff on initial `refreshAll()` or `/api/health` readiness wait in `start-seowiz.ps1` would make cold launch feel instant.
2. When moving to a machine with more RAM/SSD, you can also run **optional** Tier 2 Ollama models (`qwen2.5:7b`) later in M4 — the architecture already supports both modest laptops and 16–32 GB workstations.
3. The original uploaded logo JPEG is not committed (no need), since all processed transparent PNGs + `.ico` are already in `apps/web/public/brand/`.

---

## 3. Exact Next Milestone: **M2 — JS Rendering, CrUX/CWV & AI-Readiness/GEO**

Pick up right here on the new machine:

### Backend (`services/engine/src/seowiz/`)
1. **`ai_readiness.py`** (100% Free & Local):
   - Fetch `/robots.txt` and evaluate explicit `Allow`/`Disallow` access for key AI & search bots:
     - `Googlebot`, `Bingbot`, `Google-Extended`, `GPTBot`, `OAI-SearchBot`, `ChatGPT-User`, `ClaudeBot`, `Claude-Web`, `PerplexityBot`, `Perplexity-User`, `Applebot-Extended`, `CCBot`, `Bytespider`, `Amazonbot`.
   - Fetch and validate `/llms.txt` (and `/llms-full.txt`): existence, status, Markdown H1/summary/links structure, broken links, plus **auto-generate a clean draft `llms.txt`** directly from the latest M1 crawl (`crawl_urls` titles, H1s, descriptions, top PageRank pages!).
   - **No-JS LLM Readability Check:** Compare raw HTML extracted body word count & core tags (`title`, `h1`, `canonical`, `meta_desc`, `links`, `schema`) against SPA shell indicators (`#root`, `#app`, `__NEXT_DATA__`, script-heavy empty body) — flag pages AI crawlers cannot read without JS.
   - Persist results in SQLite `ai_audits` table + expose REST endpoints under `/api/projects/{project_id}/ai-readiness`.
2. **`js_renderer.py`** (Optional Playwright reusing **system Edge / Chrome** — zero duplicate 400 MB browser download!):
   - Add optional dependency group `js` (`playwright`) or install lightweight `playwright` *without* running `playwright install chromium` — launch with `channel="msedge"` / `channel="chrome"` (auto-detected from `doctor.py`!).
   - Implement **Raw HTML vs. Rendered DOM Diff** for a given URL (or sampled crawl URLs): diff `title`, `h1`, `canonical`, `meta_robots`, `word_count`, internal links added only by JS, JSON-LD injected only by JS, console errors, hydration warnings.
   - Graceful fallback message when Playwright/Edge isn't installed.
3. **`cwv.py`** (Free Google APIs):
   - **CrUX API** (`chromeuxreport.googleapis.com`) & **PageSpeed Insights API** (`pagespeedonline/v5/runPagespeed`) using optional `google_psi` key from OS Credential Vault (`vault.get_secret("google_psi")`).
   - Cache results in SQLite `api_cache` using existing `cache_ttl_days` setting!
   - Parse field metrics (`LCP`, `INP`, `CLS`, `TTFB`, `FCP`) + lab Lighthouse category scores & top opportunities.

### Frontend (`apps/web/src/pages/AiReadinessPage.tsx`)
- Replace the `M2` preview screen (`ModulePreviewPage`) with a real frosted-glass **AI Readiness & GEO** page containing:
  1. **AI Bot `robots.txt` Matrix** (search bots vs. AI training bots vs. AI retrieval bots, green/amber/red status pills).
  2. **`llms.txt` Validator & Generator** (live check, score, one-click draft generated from M1 crawl, Copy / Download `llms.txt`).
  3. **Raw vs. Rendered JS DOM Diff Inspector** (side-by-side comparison table showing JS-only links/titles/canonicals/schema + console errors).
  4. **Core Web Vitals (CrUX + PageSpeed)** card (works as soon as `google_psi` key is added in *Settings → API Keys*).
- Update `Sidebar.tsx` (remove `M2` badge), `OverviewPage.tsx` (mark `M2` live), and add `seowiz ai-check <url>` to `cli.py`.
- Add `services/engine/tests/test_m2_ai_readiness.py` and verify `npm --prefix apps/web run build` + `test_m1_crawler.py` + `test_m2_ai_readiness.py` all pass.
