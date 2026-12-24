from __future__ import annotations

import asyncio
import json
import uuid
import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from seowiz import __version__
from seowiz.crawl_store import export_crawl
from seowiz.crawler import normalize_url, run_crawl_pipeline
from seowiz.db import get_conn, init_db, utc_now
from seowiz.doctor import run_doctor
from seowiz.jobs import create_job

app = typer.Typer(
    name="seowiz",
    help="SEOWiz — Local-first All-in-One SEO Intelligence CLI",
    no_args_is_help=True,
)
console = Console()


@app.command()
def version() -> None:
    """Print the SEOWiz engine version."""
    console.print(f"[bold]SEOWiz[/bold] v{__version__}")


@app.command()
def doctor(as_json: bool = typer.Option(False, "--json", help="Output raw JSON.")) -> None:
    """Check PC hardware, storage drives, browser, vault, and local AI readiness."""
    init_db()
    report = run_doctor()
    if as_json:
        typer.echo(json.dumps(report, indent=2))
        return

    table = Table(title=f"SEOWiz System Doctor (v{report['version']})", show_lines=False)
    table.add_column("Check", style="bold white")
    table.add_column("Status")
    table.add_column("Details")

    status_color = {"ok": "green", "warn": "yellow", "info": "cyan", "error": "red"}
    for item in report["checks"]:
        color = status_color.get(item["status"], "white")
        table.add_row(item["label"], f"[{color}]{item['status'].upper()}[/{color}]", item["detail"])

    console.print(table)
    if report["warnings"]:
        console.print("\n[bold]Notes & Recommendations:[/bold]")
        for w in report["warnings"]:
            console.print(f"  • [yellow]{w['title']}:[/yellow] {w['message']}")


@app.command()
def projects() -> None:
    """List saved SEOWiz projects."""
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT name, domain, updated_at FROM projects ORDER BY updated_at DESC").fetchall()
    if not rows:
        console.print("No projects yet. Create one in the SEOWiz UI or via POST /api/projects.")
        return
    table = Table(title="SEOWiz Projects")
    table.add_column("Name", style="bold white")
    table.add_column("Domain", style="cyan")
    table.add_column("Updated")
    for r in rows:
        table.add_row(r["name"], r["domain"], r["updated_at"][:19])
    console.print(table)


@app.command()
def crawl(
    url: str = typer.Argument(..., help="Target website URL to crawl."),
    max_urls: int = typer.Option(100, "--max-urls", help="Maximum URLs to crawl."),
    mode: str = typer.Option("spider", "--mode", help="spider | sitemap"),
    concurrency: int = typer.Option(6, "--concurrency", help="Concurrent HTTP requests."),
    ignore_robots: bool = typer.Option(False, "--ignore-robots", help="Ignore robots.txt directives."),
    export: str = typer.Option("", "--export", help="Optional export format: csv | json | xlsx."),
) -> None:
    """Run a technical SEO crawl directly from the command line."""
    init_db()
    raw = url.strip()
    if "://" not in raw:
        raw = f"https://{raw}"
    norm = normalize_url(raw)
    if not norm:
        console.print("[red]Invalid URL provided.[/red]")
        raise typer.Exit(1)

    with get_conn() as conn:
        row = conn.execute("SELECT id FROM projects WHERE domain = ? LIMIT 1", (norm.split("/")[2],)).fetchone()
        if row:
            project_id = row["id"]
        else:
            project_id = str(uuid.uuid4())
            now = utc_now()
            host = norm.split("/")[2]
            conn.execute(
                "INSERT INTO projects (id, name, domain, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (project_id, host, host, "Auto-created by CLI crawl", now, now),
            )
        crawl_id = str(uuid.uuid4())
        conn.execute(
            """
            INSERT INTO crawls (id, project_id, start_url, mode, status, max_urls, concurrency, respect_robots, follow_subdomains, user_agent, created_at)
            VALUES (?, ?, ?, ?, 'queued', ?, ?, ?, 0, 'SEOWizBot/0.1', ?)
            """,
            (crawl_id, project_id, norm, mode, max_urls, concurrency, 0 if ignore_robots else 1, utc_now()),
        )

    job = create_job("crawl", f"CLI Crawl {norm}", project_id=project_id)
    console.print(f"[bold]Crawling[/bold] {norm} (max {max_urls} URLs, mode={mode})...")
    result = asyncio.run(
        run_crawl_pipeline(
            crawl_id=crawl_id,
            job_id=job["id"],
            project_id=project_id,
            start_url=norm,
            mode=mode,
            url_list=[],
            max_urls=max_urls,
            concurrency=concurrency,
            respect_robots=not ignore_robots,
            follow_subdomains=False,
            user_agent="SEOWizBot/0.1 (+https://local.seowiz)",
        )
    )
    console.print(
        f"[green]Done![/green] Crawled [bold]{result.get('urls_crawled', 0)}[/bold] URLs in {result.get('duration_sec', 0)}s · "
        f"Health: [bold]{result.get('health_score', 0)}/100[/bold] · "
        f"Errors: [red]{result.get('error_count', 0)}[/red] · "
        f"Warnings: [yellow]{result.get('warning_count', 0)}[/yellow]"
    )
    if export:
        _data, fname, _mime = export_crawl(project_id, crawl_id, export)
        console.print(f"Exported report: [cyan]D:\\SEOWizData\\exports\\{fname}[/cyan]")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host (keep 127.0.0.1 for local-only)."),
    port: int = typer.Option(8787, "--port", help="HTTP port for SEOWiz engine API."),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on code changes."),
) -> None:
    """Start the local SEOWiz FastAPI engine server."""
    init_db()
    console.print(f"[bold]SEOWiz Engine v{__version__}[/bold] listening on http://{host}:{port}")
    uvicorn.run("seowiz.api:app", host=host, port=port, reload=reload)
