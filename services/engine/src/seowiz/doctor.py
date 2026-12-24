from __future__ import annotations

import platform
import shutil
import sys
from pathlib import Path
from typing import Any

import psutil

from seowiz import __version__
from seowiz.config import get_paths
from seowiz.models_registry import list_models_status
from seowiz.vault import list_providers_status


def _detect_chromium_browser() -> dict[str, str | bool | None]:
    candidates = [
        ("Microsoft Edge", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        ("Microsoft Edge", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        ("Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        ("Google Chrome", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        ("Brave", r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"),
    ]
    for name, path_str in candidates:
        if Path(path_str).exists():
            return {"found": True, "name": name, "path": path_str}
    for cmd in ("msedge", "google-chrome", "chromium", "chromium-browser"):
        resolved = shutil.which(cmd)
        if resolved:
            return {"found": True, "name": cmd, "path": resolved}
    return {"found": False, "name": None, "path": None}


def _drive_info(path_str: str) -> dict[str, Any] | None:
    try:
        usage = shutil.disk_usage(path_str)
        return {
            "path": path_str,
            "total_gb": round(usage.total / (1024**3), 1),
            "used_gb": round(usage.used / (1024**3), 1),
            "free_gb": round(usage.free / (1024**3), 1),
        }
    except Exception:
        return None


def run_doctor() -> dict[str, Any]:
    paths = get_paths()
    vm = psutil.virtual_memory()
    browser = _detect_chromium_browser()
    ollama_path = shutil.which("ollama")
    node_path = shutil.which("node")
    git_path = shutil.which("git")

    data_drive = _drive_info(paths.data_dir.anchor or str(paths.data_dir))
    sys_drive = _drive_info("C:\\") if platform.system() == "Windows" else None

    warnings: list[dict[str, str]] = []
    if sys_drive and sys_drive["free_gb"] < 6.0:
        warnings.append(
            {
                "level": "warn",
                "title": "Low system drive (C:) space",
                "message": f"Only {sys_drive['free_gb']} GB free on C:. SEOWiz keeps its databases, caches, and AI models on {paths.data_dir} to protect C:.",
            }
        )
    if data_drive and data_drive["free_gb"] < 5.0:
        warnings.append(
            {
                "level": "warn",
                "title": "Low data drive space",
                "message": f"Only {data_drive['free_gb']} GB free on {data_drive['path']}. Consider clearing old crawls or expanding storage.",
            }
        )
    total_ram_gb = vm.total / (1024**3)
    if total_ram_gb <= 8.5:
        warnings.append(
            {
                "level": "info",
                "title": "Lean Memory Profile active",
                "message": f"Detected {total_ram_gb:.1f} GB usable RAM. Tier 1 ONNX INT8 models (~33–120 MB) run smoothly with lazy unloading enabled.",
            }
        )
    if not browser["found"]:
        warnings.append(
            {
                "level": "warn",
                "title": "No Chromium browser detected",
                "message": "Install Edge or Chrome to enable optional Playwright JavaScript rendering in M2 without downloading a bundled browser.",
            }
        )

    vault_status = list_providers_status()
    models_status = list_models_status()

    configured_keys = sum(1 for p in vault_status["providers"] if p["configured"])
    installed_models = sum(1 for m in models_status["models"] if m["installed"])

    checks = [
        {
            "id": "python",
            "label": "Python Engine",
            "status": "ok",
            "detail": f"Python {sys.version.split()[0]} (SEOWiz v{__version__})",
        },
        {
            "id": "storage",
            "label": "Data Storage",
            "status": "ok" if (data_drive and data_drive["free_gb"] >= 5.0) else "warn",
            "detail": f"{paths.data_dir} ({data_drive['free_gb'] if data_drive else '?'} GB free)",
        },
        {
            "id": "memory",
            "label": "System Memory",
            "status": "ok" if vm.available / (1024**3) >= 1.0 else "warn",
            "detail": f"{vm.available / (1024**3):.1f} GB free / {total_ram_gb:.1f} GB usable",
        },
        {
            "id": "browser",
            "label": "JS Rendering Browser",
            "status": "ok" if browser["found"] else "warn",
            "detail": f"{browser['name']} ({browser['path']})" if browser["found"] else "Not detected",
        },
        {
            "id": "vault",
            "label": "Credential Vault",
            "status": "ok" if "fail" not in vault_status["vault_backend"].lower() else "warn",
            "detail": f"{configured_keys} API key(s) configured",
        },
        {
            "id": "models",
            "label": "Local AI Models",
            "status": "ok" if installed_models > 0 else "info",
            "detail": f"{installed_models} installed (downloader activates in M4)",
        },
        {
            "id": "ollama",
            "label": "Ollama (Optional Tier 2)",
            "status": "ok" if ollama_path else "info",
            "detail": ollama_path or "Not installed (optional for 16+ GB RAM PCs)",
        },
    ]

    return {
        "version": __version__,
        "os": f"{platform.system()} {platform.release()}",
        "cpu_cores": psutil.cpu_count(logical=False) or 1,
        "cpu_threads": psutil.cpu_count(logical=True) or 1,
        "ram_total_gb": round(total_ram_gb, 1),
        "ram_available_gb": round(vm.available / (1024**3), 1),
        "data_dir": str(paths.data_dir),
        "db_path": str(paths.db_path),
        "drives": [d for d in (sys_drive, data_drive) if d is not None],
        "runtimes": {
            "python": sys.version.split()[0],
            "node": node_path,
            "git": git_path,
            "ollama": ollama_path,
        },
        "browser": browser,
        "checks": checks,
        "warnings": warnings,
        "configured_keys": configured_keys,
        "installed_models": installed_models,
    }
