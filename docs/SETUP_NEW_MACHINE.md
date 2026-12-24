# Setup SEOWiz on a New Machine

This guide gets you running in ~3 minutes on Windows (10/11), macOS, or Linux.

## Prerequisites
- **Git**
- **Node.js 20+** (built with Node 24)
- **[uv](https://docs.astral.sh/uv/)** (fast Python package & runtime manager — automatically installs Python 3.12 without disturbing your system Python!)
- Optional: Microsoft Edge or Google Chrome (reused later in M2 for JS rendering without downloading a duplicate Chromium binary)

---

## Option A — Windows Setup (PowerShell)

```powershell
# 1. Clone into any directory you prefer
git clone https://github.com/ex0skeleton/seo.git SEOWiz
cd SEOWiz

# 2. (Optional) Choose where local DBs, DuckDB analytics, exports & AI models live
# Default is D:\SEOWizData if D:\ exists, otherwise %LOCALAPPDATA%\SEOWizData
# $env:SEOWIZ_DATA_DIR = "C:\SEOWizData"

# 3. Create pinned Python 3.12 venv & install SEOWiz engine in editable mode
uv venv services\engine\.venv --python 3.12
uv pip install --python services\engine\.venv\Scripts\python.exe -e services\engine

# 4. Install frontend dependencies
npm --prefix apps\web install

# 5. Verify system health & run M1 regression test
services\engine\.venv\Scripts\seowiz.exe doctor
services\engine\.venv\Scripts\python.exe services\engine\tests\test_m1_crawler.py
npm --prefix apps\web run build

# 6. Launch SEOWiz (starts engine :8787 + UI :5173 + opens Edge app window)
.\start-seowiz.ps1
```

> **Tip for low-space drives:** If your `C:` drive is tight, set `$env:UV_CACHE_DIR`, `$env:UV_PYTHON_INSTALL_DIR`, and pass `--cache <drive>:\SEOWizData\cache\npm` to `npm install` before running steps 3–4.

---

## Option B — macOS / Linux Setup

```bash
git clone https://github.com/ex0skeleton/seo.git SEOWiz
cd SEOWiz

uv venv services/engine/.venv --python 3.12
uv pip install --python services/engine/.venv/bin/python -e services/engine
npm --prefix apps/web install

services/engine/.venv/bin/seowiz doctor
services/engine/.venv/bin/python services/engine/tests/test_m1_crawler.py
npm --prefix apps/web run build

chmod +x start-seowiz.sh
./start-seowiz.sh
```

Then open **http://127.0.0.1:5173** in your browser.

---

## Note About Local Data & API Keys
- Local projects, crawl databases (`.duckdb`), SQLite state (`seowiz.db`), exports, and downloaded AI models are **intentionally excluded from Git** (`.gitignore`). Each machine creates its own clean `SEOWIZ_DATA_DIR` on first run.
- Optional API keys (PageSpeed/CrUX, OpenPageRank, OpenAI, Gemini, Claude, Perplexity, DataForSEO, Serper) are stored securely in your OS Credential Manager (Windows Credential Manager / macOS Keychain / Linux Secret Service) via **Settings → API Keys (Vault)**.

---

## Copy-Paste Prompt for Continuing With an AI Coding Agent on the New Machine

Once cloned and opened in your AI IDE/agent (Antigravity, Claude Code, Cursor, Codex, etc.), paste this:

> Read `AGENTS.md`, `docs/HANDOFF.md`, and `docs/MASTER_PLAN.md` to load full context for SEOWiz. Confirm M0 and M1 tests pass on this machine (install deps if needed following `docs/SETUP_NEW_MACHINE.md`), then start implementing **Milestone M2 (JS Rendering via system Edge/Chrome, Raw vs Rendered DOM diff, CrUX/PageSpeed CWV integration, AI Bot `robots.txt` matrix, and `llms.txt` validator/generator)** following our exact frosted-glass dark UI and engineering rules.
