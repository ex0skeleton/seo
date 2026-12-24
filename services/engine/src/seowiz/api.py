from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from seowiz import __version__
from seowiz.crawl_store import (
    delete_crawl_data,
    diff_crawls,
    export_crawl,
    inspect_url_detail,
    query_issues_summary,
    query_urls,
)
from seowiz.crawler import (
    cancel_crawl,
    get_crawl_row,
    list_project_crawls,
    normalize_url,
    start_crawl_background,
)
from seowiz.db import (
    create_notification,
    get_all_settings,
    get_conn,
    get_duckdb_path,
    init_db,
    set_settings,
    utc_now,
)
from seowiz.doctor import run_doctor
from seowiz.jobs import event_bus, list_jobs
from seowiz.models_registry import list_models_status
from seowiz.vault import delete_secret, list_providers_status, set_secret


def _normalize_domain(raw: str) -> str:
    value = raw.strip().lower()
    if not value:
        raise ValueError("Domain cannot be empty.")
    if "://" not in value:
        value = f"https://{value}"
    parsed = urlparse(value)
    host = (parsed.hostname or "").strip()
    if not host or "." not in host:
        raise ValueError("Enter a valid domain (for example, example.com).")
    return host


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    domain: str = Field(min_length=3, max_length=255)
    notes: str = Field(default="", max_length=1000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    domain: str | None = Field(default=None, min_length=3, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class SettingsUpdate(BaseModel):
    values: dict[str, str]


class SecretUpdate(BaseModel):
    value: str = Field(min_length=1, max_length=512)


class CrawlCreate(BaseModel):
    start_url: str = Field(min_length=4, max_length=1000)
    mode: str = Field(default="spider")
    url_list: list[str] = Field(default_factory=list)
    max_urls: int = Field(default=500, ge=1, le=25000)
    concurrency: int = Field(default=6, ge=1, le=32)
    respect_robots: bool = True
    follow_subdomains: bool = False
    user_agent: str | None = None


class ExtractorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: str = Field(default="css")
    expression: str = Field(min_length=1, max_length=300)
    attribute: str = Field(default="", max_length=80)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="SEOWiz Local Engine",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8787",
        "http://localhost:8787",
        "tauri://localhost",
        "http://tauri.localhost",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "seowiz-engine", "version": __version__}


@app.get("/api/doctor")
def doctor() -> dict[str, Any]:
    return run_doctor()


@app.get("/api/projects")
def list_projects() -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY updated_at DESC"
        ).fetchall()
        return {"projects": [dict(r) for r in rows]}


@app.post("/api/projects", status_code=201)
def create_project(body: ProjectCreate) -> dict[str, Any]:
    try:
        domain = _normalize_domain(body.domain)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    pid = str(uuid.uuid4())
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO projects (id, name, domain, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (pid, body.name.strip(), domain, body.notes.strip(), now, now),
        )
    notif = create_notification(
        "success",
        "Project created",
        f"{body.name.strip()} ({domain}) is ready.",
    )
    event_bus.publish("notification.created", notif)
    event_bus.publish("projects.changed", {"id": pid})
    return {
        "id": pid,
        "name": body.name.strip(),
        "domain": domain,
        "notes": body.notes.strip(),
        "created_at": now,
        "updated_at": now,
    }


@app.patch("/api/projects/{project_id}")
def update_project(project_id: str, body: ProjectUpdate) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Project not found.")
        name = body.name.strip() if body.name is not None else existing["name"]
        notes = body.notes.strip() if body.notes is not None else existing["notes"]
        try:
            domain = (
                _normalize_domain(body.domain)
                if body.domain is not None
                else existing["domain"]
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        now = utc_now()
        conn.execute(
            "UPDATE projects SET name = ?, domain = ?, notes = ?, updated_at = ? WHERE id = ?",
            (name, domain, notes, now, project_id),
        )
        updated = dict(
            conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        )
    event_bus.publish("projects.changed", {"id": project_id})
    return updated


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Project not found.")
        name = existing["name"]
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))

    duck_path = get_duckdb_path(project_id)
    if duck_path.exists():
        try:
            duck_path.unlink()
        except OSError:
            pass

    notif = create_notification("info", "Project removed", f"Deleted project '{name}'.")
    event_bus.publish("notification.created", notif)
    event_bus.publish("projects.changed", {"id": project_id})
    return {"deleted": True, "id": project_id}


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return {"settings": get_all_settings()}


@app.put("/api/settings")
def update_settings(body: SettingsUpdate) -> dict[str, Any]:
    updated = set_settings(body.values)
    notif = create_notification("success", "Settings saved", "Your SEOWiz preferences were updated.")
    event_bus.publish("notification.created", notif)
    return {"settings": updated}


@app.get("/api/vault")
def get_vault_status() -> dict[str, Any]:
    return list_providers_status()


@app.put("/api/vault/{provider_id}")
def put_vault_secret(provider_id: str, body: SecretUpdate) -> dict[str, Any]:
    try:
        set_secret(provider_id, body.value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    notif = create_notification(
        "success",
        "API key stored securely",
        f"Saved '{provider_id}' in Windows Credential Manager.",
    )
    event_bus.publish("notification.created", notif)
    return list_providers_status()


@app.delete("/api/vault/{provider_id}")
def remove_vault_secret(provider_id: str) -> dict[str, Any]:
    try:
        delete_secret(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    notif = create_notification(
        "info",
        "API key removed",
        f"Removed '{provider_id}' from OS Credential Vault.",
    )
    event_bus.publish("notification.created", notif)
    return list_providers_status()


@app.get("/api/models")
def get_models() -> dict[str, Any]:
    return list_models_status()


@app.get("/api/jobs")
def get_jobs() -> dict[str, Any]:
    return {"jobs": list_jobs(40)}


@app.get("/api/notifications")
def get_notifications() -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
        items = []
        for row in rows:
            d = dict(row)
            d["read"] = bool(d["read"])
            d["meta"] = json.loads(d.pop("meta_json", "{}") or "{}")
            items.append(d)
        unread = sum(1 for item in items if not item["read"])
        return {"notifications": items, "unread_count": unread}


@app.post("/api/notifications/read-all")
def mark_all_read() -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute("UPDATE notifications SET read = 1 WHERE read = 0")
    return {"ok": True}


# --- M1 Technical SEO Crawler & Extractors ---


@app.get("/api/projects/{project_id}/crawls")
def api_list_crawls(project_id: str) -> dict[str, Any]:
    return {"crawls": list_project_crawls(project_id)}


@app.post("/api/projects/{project_id}/crawls", status_code=202)
async def api_start_crawl(project_id: str, body: CrawlCreate) -> dict[str, Any]:
    with get_conn() as conn:
        proj = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
    if body.mode not in ("spider", "sitemap", "list"):
        raise HTTPException(status_code=400, detail="mode must be spider, sitemap, or list.")
    raw_url = body.start_url.strip()
    if "://" not in raw_url:
        raw_url = f"https://{raw_url}"
    norm = normalize_url(raw_url)
    if not norm:
        raise HTTPException(status_code=400, detail="Invalid start URL.")

    settings = get_all_settings()
    ua = (body.user_agent or "").strip() or settings.get("crawler_user_agent", "SEOWizBot/0.1")
    try:
        crawl = start_crawl_background(
            project_id=project_id,
            start_url=norm,
            mode=body.mode,
            url_list=body.url_list,
            max_urls=body.max_urls,
            concurrency=body.concurrency,
            respect_robots=body.respect_robots,
            follow_subdomains=body.follow_subdomains,
            user_agent=ua,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return crawl


@app.get("/api/projects/{project_id}/crawls/{crawl_id}")
def api_get_crawl(project_id: str, crawl_id: str) -> dict[str, Any]:
    row = get_crawl_row(crawl_id)
    if not row or row["project_id"] != project_id:
        raise HTTPException(status_code=404, detail="Crawl not found.")
    return row


@app.post("/api/projects/{project_id}/crawls/{crawl_id}/cancel")
def api_cancel_crawl(project_id: str, crawl_id: str) -> dict[str, Any]:
    row = get_crawl_row(crawl_id)
    if not row or row["project_id"] != project_id:
        raise HTTPException(status_code=404, detail="Crawl not found.")
    return {"cancelled": cancel_crawl(crawl_id), "crawl_id": crawl_id}


@app.delete("/api/projects/{project_id}/crawls/{crawl_id}")
def api_delete_crawl(project_id: str, crawl_id: str) -> dict[str, Any]:
    row = get_crawl_row(crawl_id)
    if not row or row["project_id"] != project_id:
        raise HTTPException(status_code=404, detail="Crawl not found.")
    cancel_crawl(crawl_id)
    with get_conn() as conn:
        conn.execute("DELETE FROM crawls WHERE id = ?", (crawl_id,))
    delete_crawl_data(project_id, crawl_id)
    return {"deleted": True, "id": crawl_id}


@app.get("/api/projects/{project_id}/crawls/{crawl_id}/issues")
def api_crawl_issues(project_id: str, crawl_id: str) -> dict[str, Any]:
    return query_issues_summary(project_id, crawl_id)


@app.get("/api/projects/{project_id}/crawls/{crawl_id}/urls")
def api_crawl_urls(
    project_id: str,
    crawl_id: str,
    search: str = "",
    status_group: str = "all",
    indexable: str = "all",
    rule_id: str = "",
    orphan_only: bool = False,
    sort_by: str = "inlinks_count",
    sort_dir: str = "desc",
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    return query_urls(
        project_id,
        crawl_id,
        search=search,
        status_group=status_group,
        indexable=indexable,
        rule_id=rule_id,
        orphan_only=orphan_only,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )


@app.get("/api/projects/{project_id}/crawls/{crawl_id}/url-detail")
def api_url_detail(
    project_id: str,
    crawl_id: str,
    url: str = Query(..., min_length=1),
) -> dict[str, Any]:
    detail = inspect_url_detail(project_id, crawl_id, url)
    if not detail:
        raise HTTPException(status_code=404, detail="URL not found in crawl.")
    return detail


@app.get("/api/projects/{project_id}/crawls-diff")
def api_diff_crawls(
    project_id: str,
    base_id: str = Query(...),
    compare_id: str = Query(...),
) -> dict[str, Any]:
    return diff_crawls(project_id, base_id, compare_id)


@app.get("/api/projects/{project_id}/crawls/{crawl_id}/export")
def api_export_crawl(
    project_id: str,
    crawl_id: str,
    fmt: str = Query(default="xlsx"),
) -> Response:
    try:
        payload, filename, mime = export_crawl(project_id, crawl_id, fmt)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        content=payload,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/projects/{project_id}/extractors")
def api_list_extractors(project_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM custom_extractors WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
    return {"extractors": [dict(r) for r in rows]}


@app.post("/api/projects/{project_id}/extractors", status_code=201)
def api_create_extractor(project_id: str, body: ExtractorCreate) -> dict[str, Any]:
    if body.kind not in ("css", "regex"):
        raise HTTPException(status_code=400, detail="Extractor kind must be css or regex.")
    eid = str(uuid.uuid4())
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO custom_extractors (id, project_id, name, kind, expression, attribute, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (eid, project_id, body.name.strip(), body.kind, body.expression.strip(), body.attribute.strip(), now),
        )
    return {
        "id": eid,
        "project_id": project_id,
        "name": body.name.strip(),
        "kind": body.kind,
        "expression": body.expression.strip(),
        "attribute": body.attribute.strip(),
        "created_at": now,
    }


@app.delete("/api/projects/{project_id}/extractors/{extractor_id}")
def api_delete_extractor(project_id: str, extractor_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM custom_extractors WHERE id = ? AND project_id = ?",
            (extractor_id, project_id),
        )
    return {"deleted": True, "id": extractor_id}


@app.get("/api/events")
async def stream_events() -> StreamingResponse:
    async def generator() -> AsyncIterator[str]:
        queue = event_bus.subscribe()
        try:
            yield f"data: {json.dumps({'type': 'connected', 'data': {'version': __version__}})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(queue)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
