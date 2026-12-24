from __future__ import annotations

import os
import platform
from dataclasses import dataclass
from pathlib import Path


def _resolve_default_data_dir() -> Path:
    env_override = os.environ.get("SEOWIZ_DATA_DIR")
    if env_override:
        return Path(env_override)
    if platform.system() == "Windows":
        if Path("D:\\").exists():
            return Path(r"D:\SEOWizData")
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            return Path(local_app) / "SEOWizData"
    return Path.home() / ".seowiz-data"


DEFAULT_DATA_DIR = _resolve_default_data_dir()


@dataclass(frozen=True)
class Paths:
    data_dir: Path
    db_path: Path
    analytics_dir: Path
    models_dir: Path
    exports_dir: Path
    cache_dir: Path


def get_paths(data_dir: Path | None = None) -> Paths:
    root = Path(data_dir or DEFAULT_DATA_DIR).resolve()
    paths = Paths(
        data_dir=root,
        db_path=root / "seowiz.db",
        analytics_dir=root / "analytics",
        models_dir=root / "models",
        exports_dir=root / "exports",
        cache_dir=root / "cache",
    )
    for folder in (
        paths.data_dir,
        paths.analytics_dir,
        paths.models_dir,
        paths.exports_dir,
        paths.cache_dir,
    ):
        folder.mkdir(parents=True, exist_ok=True)
    return paths


DEFAULT_SETTINGS: dict[str, str] = {
    "data_dir": str(DEFAULT_DATA_DIR),
    "default_embedding_model": "bge-small-en-v1.5",
    "ai_lazy_unload_minutes": "5",
    "crawler_user_agent": "SEOWizBot/0.1 (+https://local.seowiz)",
    "crawler_default_concurrency": "6",
    "crawler_respect_robots": "true",
    "cache_ttl_days": "14",
    "mcp_http_enabled": "false",
    "mcp_read_only": "false",
    "theme": "dark-glass",
}
