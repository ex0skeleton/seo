from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any

from seowiz.db import create_notification, get_conn, utc_now


class EventBus:
    """In-process pub/sub bus driving real-time SSE notifications to the UI."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    def publish(self, event_type: str, data: dict[str, Any]) -> None:
        payload = {"type": event_type, "data": data, "ts": utc_now()}
        for q in list(self._subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except Exception:
                    pass


event_bus = EventBus()


def create_job(
    kind: str,
    title: str,
    *,
    project_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO jobs (id, project_id, kind, title, status, progress, stage, message, payload_json, created_at)
            VALUES (?, ?, ?, ?, 'queued', 0.0, 'Queued', 'Waiting to start', ?, ?)
            """,
            (job_id, project_id, kind, title, json.dumps(payload or {}), now),
        )
    job = get_job(job_id) or {}
    event_bus.publish("job.updated", job)
    return job


def update_job(
    job_id: str,
    *,
    status: str | None = None,
    progress: float | None = None,
    stage: str | None = None,
    message: str | None = None,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any] | None:
    fields: list[str] = []
    values: list[Any] = []
    now = utc_now()

    if status is not None:
        fields.append("status = ?")
        values.append(status)
        if status == "running":
            fields.append("started_at = COALESCE(started_at, ?)")
            values.append(now)
        if status in ("completed", "failed", "cancelled"):
            fields.append("finished_at = ?")
            values.append(now)
    if progress is not None:
        fields.append("progress = ?")
        values.append(max(0.0, min(100.0, float(progress))))
    if stage is not None:
        fields.append("stage = ?")
        values.append(stage)
    if message is not None:
        fields.append("message = ?")
        values.append(message)
    if result is not None:
        fields.append("result_json = ?")
        values.append(json.dumps(result))
    if error is not None:
        fields.append("error = ?")
        values.append(error)

    if not fields:
        return get_job(job_id)

    values.append(job_id)
    with get_conn() as conn:
        conn.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?", values)

    job = get_job(job_id)
    if job:
        event_bus.publish("job.updated", job)
        if status == "completed":
            notif = create_notification("success", f"Completed: {job['title']}", job["message"] or "Task finished cleanly.")
            event_bus.publish("notification.created", notif)
        elif status == "failed":
            notif = create_notification("error", f"Failed: {job['title']}", error or job["message"] or "Task encountered an error.")
            event_bus.publish("notification.created", notif)
    return job


def get_job(job_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
        d["result"] = json.loads(d.pop("result_json", "{}") or "{}")
        return d


def list_jobs(limit: int = 30) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
            d["result"] = json.loads(d.pop("result_json", "{}") or "{}")
            out.append(d)
        return out
