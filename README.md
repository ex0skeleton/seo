# SEOWiz

**Local-first, self-hosted All-in-One SEO Intelligence Suite** (Option C: *Local-First Core + Pluggable Intelligence*).

Built to unify what tools like Screaming Frog, AnswerThePublic, AlsoAsked, Ahrefs, and Semrush do — running locally on your PC with zero forced cloud fees, optional Hugging Face ONNX INT8 AI models, a Typer CLI, and a built-in MCP server (M5).

## Current Status
- **M0 — Foundation & Brand:** **LIVE** (Python 3.12 FastAPI engine, SQLite WAL + DuckDB store, Windows Credential Vault via `keyring`, dark/light transparent SEOWiz logo assets, frosted-glass React 19 UI, live SSE events, `Ctrl+K` palette, System Doctor)
- **M1 — Technical SEO Site Crawler:** **LIVE** (Async HTTP/2 spider/sitemap/list modes, `selectolax` Lexbor HTML5 parser, redirect chain/loop tracking, 30+ actionable SEO rules, BFS depth, orphan detection, internal PageRank, MD5 + SimHash duplicates, hreflang reciprocity, JSON-LD validation, custom CSS/Regex extractors, crawl-to-crawl diff, URL Inspector drawer, CSV/JSON/multi-sheet XLSX export, CLI `seowiz crawl`)
- **M2 — JS Rendering, CrUX/CWV & AI-Readiness/GEO:** **NEXT**
- **M3 → M8:** See [`docs/MASTER_PLAN.md`](docs/MASTER_PLAN.md) and [`docs/HANDOFF.md`](docs/HANDOFF.md)

## Quick Start (Any New Machine)
Read [`docs/SETUP_NEW_MACHINE.md`](docs/SETUP_NEW_MACHINE.md) for full instructions. Short version:

```powershell
git clone https://github.com/ex0skeleton/seo.git SEOWiz
cd SEOWiz

# 1. Python 3.12 engine (managed via uv)
uv venv services\engine\.venv --python 3.12
uv pip install --python services\engine\.venv\Scripts\python.exe -e services\engine

# 2. React 19 frosted-glass UI
npm --prefix apps\web install

# 3. Verify & Launch
services\engine\.venv\Scripts\seowiz.exe doctor
.\start-seowiz.ps1
```

On macOS/Linux, see `start-seowiz.sh` and `docs/SETUP_NEW_MACHINE.md`.

## Essential Docs (Start Here on Another Machine)
| Document | Purpose |
| :--- | :--- |
| [`AGENTS.md`](AGENTS.md) | **AI Coding Agent Context** — architecture rules, design system, done vs. next, commands |
| [`docs/HANDOFF.md`](docs/HANDOFF.md) | Exact current state snapshot, file map, verified test output & M2 build specification |
| [`docs/SETUP_NEW_MACHINE.md`](docs/SETUP_NEW_MACHINE.md) | Step-by-step setup guide (Windows / macOS / Linux) + copy-paste starter prompt |
| [`docs/MASTER_PLAN.md`](docs/MASTER_PLAN.md) | Full SEOWiz architecture, tech stack, AI model matrix, CLI/MCP spec & M0–M8 roadmap |
| [`docs/SEO_INDUSTRY_BLUEPRINT.md`](docs/SEO_INDUSTRY_BLUEPRINT.md) | Complete SEO & Digital Marketing industry feature taxonomy, PDF audit & API economics |

## Tech Stack
- **Frontend:** React 19 · Vite 6 · TypeScript · Tailwind CSS v4 (dark-grey frosted glass + white accent + sparing logo-orange `#FF6A00`) · `lucide-react` · `sonner`
- **Engine:** Python 3.12 · FastAPI · Pydantic v2 · `httpx` (HTTP/2) · `selectolax` (Lexbor HTML5) · `openpyxl` · `typer` · `rich` · `keyring` · `psutil` · `pillow`
- **Storage:** SQLite (WAL mode: state, projects, jobs, crawls, notifications, cache) + per-project **DuckDB** (`crawl_urls`, `crawl_links`, `crawl_issues`)
- **Planned Desktop Shell (M8):** Tauri v2 (uses native OS WebView2 — tiny installer, low RAM, native Acrylic/Mica glass)
- **Planned Local AI (M4):** ONNX Runtime INT8 (`BAAI/bge-small-en-v1.5` 33 MB English default, optional multilingual/intent/sentiment/NER + lazy-loaded GGUF/Ollama + optional cloud BYOK)

## CLI Commands
```powershell
seowiz doctor
seowiz projects
seowiz crawl https://example.com --max-urls 100 --mode spider --export xlsx
seowiz serve --host 127.0.0.1 --port 8787
```

## License / Usage
Internal project repository for **SEOWiz** development.
