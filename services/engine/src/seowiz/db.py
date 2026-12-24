from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import duckdb

from seowiz.config import DEFAULT_SETTINGS, Paths, get_paths


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    domain TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    progress REAL NOT NULL DEFAULT 0.0,
    stage TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT NOT NULL DEFAULT '{}',
    error TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    level TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0,
    meta_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_cache (
    cache_key TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_models_state (
    model_id TEXT PRIMARY KEY,
    installed INTEGER NOT NULL DEFAULT 0,
    local_path TEXT,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    installed_at TEXT,
    last_used_at TEXT
);

CREATE TABLE IF NOT EXISTS crawls (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    start_url TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'spider',
    status TEXT NOT NULL DEFAULT 'queued',
    max_urls INTEGER NOT NULL DEFAULT 500,
    concurrency INTEGER NOT NULL DEFAULT 6,
    respect_robots INTEGER NOT NULL DEFAULT 1,
    follow_subdomains INTEGER NOT NULL DEFAULT 0,
    user_agent TEXT NOT NULL DEFAULT '',
    urls_discovered INTEGER NOT NULL DEFAULT 0,
    urls_crawled INTEGER NOT NULL DEFAULT 0,
    urls_failed INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    warning_count INTEGER NOT NULL DEFAULT 0,
    notice_count INTEGER NOT NULL DEFAULT 0,
    health_score REAL NOT NULL DEFAULT 0.0,
    duration_sec REAL NOT NULL DEFAULT 0.0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    error TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS custom_extractors (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    expression TEXT NOT NULL,
    attribute TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_created ON jobs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_api_cache_expires ON api_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_crawls_project ON crawls(project_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_extractors_project ON custom_extractors(project_id);
"""


def init_db(paths: Paths | None = None) -> Paths:
    p = paths or get_paths()
    with sqlite3.connect(p.db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        now = utc_now()
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                (key, value, now),
            )
        conn.commit()
    return p


@contextmanager
def get_conn(paths: Paths | None = None) -> Iterator[sqlite3.Connection]:
    p = paths or get_paths()
    conn = sqlite3.connect(p.db_path, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_duckdb_path(project_id: str, paths: Paths | None = None) -> Path:
    p = paths or get_paths()
    safe_id = "".join(ch for ch in project_id if ch.isalnum() or ch in ("-", "_"))
    return p.analytics_dir / f"{safe_id}.duckdb"


@contextmanager
def get_duckdb(project_id: str, paths: Paths | None = None) -> Iterator[duckdb.DuckDBPyConnection]:
    db_file = get_duckdb_path(project_id, paths)
    conn = duckdb.connect(str(db_file))
    try:
        yield conn
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def get_all_settings(paths: Paths | None = None) -> dict[str, str]:
    with get_conn(paths) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        merged = dict(DEFAULT_SETTINGS)
        for row in rows:
            merged[row["key"]] = row["value"]
        return merged


def set_settings(updates: dict[str, str], paths: Paths | None = None) -> dict[str, str]:
    now = utc_now()
    with get_conn(paths) as conn:
        for key, value in updates.items():
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (str(key), str(value), now),
            )
    return get_all_settings(paths)


def create_notification(
    level: str,
    title: str,
    message: str,
    meta: dict[str, Any] | None = None,
    paths: Paths | None = None,
) -> dict[str, Any]:
    import uuid

    nid = str(uuid.uuid4())
    now = utc_now()
    meta_str = json.dumps(meta or {})
    with get_conn(paths) as conn:
        conn.execute(
            """
            INSERT INTO notifications (id, level, title, message, read, meta_json, created_at)
            VALUES (?, ?, ?, ?, 0, ?, ?)
            """,
            (nid, level, title, message, meta_str, now),
        )
    return {
        "id": nid,
        "level": level,
        "title": title,
        "message": message,
        "read": False,
        "meta": meta or {},
        "created_at": now,
    }
