from __future__ import annotations

import asyncio
import http.server
import threading
import uuid

from seowiz import crawl_store, crawler, db, jobs
from seowiz.config import get_paths

PAGES = {
    "/": (
        200,
        {},
        (
            '<html><head>'
            '<title>Home Page — Test SEO Site</title>'
            '<meta name="description" content="Welcome to our test SEO site with full technical audit checks.">'
            '<link rel="canonical" href="http://127.0.0.1:18999/">'
            '<link rel="alternate" hreflang="en" href="http://127.0.0.1:18999/">'
            '<link rel="alternate" hreflang="fr" href="http://127.0.0.1:18999/fr">'
            '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"TestOrg"}</script>'
            '</head><body>'
            '<h1>Welcome Home</h1>'
            '<p>' + ("content word " * 210) + '</p>'
            '<span class="price">$99</span>'
            '<img src="a.png">'
            '<a href="/about">About</a>'
            '<a href="/dup1">Dup1</a>'
            '<a href="/dup2">Dup2</a>'
            '<a href="/old">OldChain</a>'
            '<a href="/broken">Broken</a>'
            '<a href="/fr">FR</a>'
            '</body></html>'
        ),
    ),
    "/about": (
        200,
        {},
        (
            '<html><head><title>About</title>'
            '<script type="application/ld+json">{BAD JSON</script></head>'
            '<body><h2>Subheading skipped H1</h2><p>' + ("about text " * 50) + '</p></body></html>'
        ),
    ),
    "/fr": (
        200,
        {},
        (
            '<html><head><title>French Version</title>'
            '<link rel="canonical" href="http://127.0.0.1:18999/fr"></head>'
            '<body><h1>Bonjour</h1><p>' + ("bonjour texte " * 40) + '</p></body></html>'
        ),
    ),
    "/dup1": (
        200,
        {},
        '<html><head><title>Duplicate Title</title></head><body><h1>Same</h1><p>'
        + ("identical paragraph words here for md5 check " * 15)
        + "</p></body></html>",
    ),
    "/dup2": (
        200,
        {},
        '<html><head><title>Duplicate Title</title></head><body><h1>Same</h1><p>'
        + ("identical paragraph words here for md5 check " * 15)
        + "</p></body></html>",
    ),
    "/old": (301, {"Location": "/mid"}, ""),
    "/mid": (302, {"Location": "/about"}, ""),
    "/broken": (404, {}, "<html><body>Not found</body></html>"),
    "/orphan": (
        200,
        {},
        '<html><head><title>Orphan Page</title></head><body><h1>Lonely</h1><p>'
        + ("orphan text " * 30)
        + "</p></body></html>",
    ),
    "/sitemap.xml": (
        200,
        {"Content-Type": "application/xml"},
        "<urlset><url><loc>http://127.0.0.1:18999/</loc></url><url><loc>http://127.0.0.1:18999/orphan</loc></url></urlset>",
    ),
    "/robots.txt": (
        200,
        {"Content-Type": "text/plain"},
        "User-agent: *\nAllow: /\nSitemap: http://127.0.0.1:18999/sitemap.xml\n",
    ),
}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        status, hdrs, body = PAGES.get(self.path, (404, {}, ""))
        self.send_response(status)
        self.send_header("Content-Type", hdrs.get("Content-Type", "text/html; charset=utf-8"))
        for k, v in hdrs.items():
            if k != "Content-Type":
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *args: object) -> None:
        pass


def main() -> None:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 18999), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    db.init_db()
    pid = "test-m1-" + uuid.uuid4().hex[:6]
    now = db.utc_now()
    with db.get_conn() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, domain, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (pid, "M1Test", "127.0.0.1", "", now, now),
        )
        conn.execute(
            "INSERT INTO custom_extractors (id, project_id, name, kind, expression, attribute, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), pid, "Price", "css", ".price", "", now),
        )

    def do_crawl(mode: str) -> tuple[str, dict]:
        cid = str(uuid.uuid4())
        with db.get_conn() as conn:
            conn.execute(
                """
                INSERT INTO crawls (id, project_id, start_url, mode, status, max_urls, concurrency, respect_robots, follow_subdomains, user_agent, created_at)
                VALUES (?, ?, ?, ?, 'queued', 50, 4, 1, 0, 'SEOWizBot', ?)
                """,
                (cid, pid, "http://127.0.0.1:18999/", mode, db.utc_now()),
            )
        job = jobs.create_job("crawl", "M1_TEST_RUN", project_id=pid)
        res = asyncio.run(
            crawler.run_crawl_pipeline(
                crawl_id=cid,
                job_id=job["id"],
                project_id=pid,
                start_url="http://127.0.0.1:18999/",
                mode=mode,
                url_list=[],
                max_urls=50,
                concurrency=4,
                respect_robots=True,
                follow_subdomains=False,
                user_agent="SEOWizBot",
            )
        )
        return cid, res

    c1, r1 = do_crawl("spider")
    c2, _r2 = do_crawl("sitemap")
    iss = crawl_store.query_issues_summary(pid, c1)["issues"]
    rule_ids = {i["rule_id"] for i in iss}
    home_d = crawl_store.inspect_url_detail(pid, c1, "http://127.0.0.1:18999/")
    old_d = crawl_store.inspect_url_detail(pid, c1, "http://127.0.0.1:18999/old")
    orph_d = crawl_store.inspect_url_detail(pid, c2, "http://127.0.0.1:18999/orphan")
    diff = crawl_store.diff_crawls(pid, c1, c2)
    csv_b, csv_n, _ = crawl_store.export_crawl(pid, c1, "csv")
    json_b, json_n, _ = crawl_store.export_crawl(pid, c1, "json")
    xlsx_b, xlsx_n, _ = crawl_store.export_crawl(pid, c1, "xlsx")

    print("SPIDER:", r1["urls_crawled"], "urls, score=", r1["health_score"])
    print("RULES_TRIGGERED:", sorted(rule_ids))
    assert home_d is not None and old_d is not None and orph_d is not None
    assert "http_4xx" in rule_ids
    assert "redirect_chain" in rule_ids
    assert "duplicate_title" in rule_ids
    assert "exact_duplicate_content" in rule_ids
    assert "invalid_schema" in rule_ids
    assert "missing_h1" in rule_ids
    assert "images_missing_alt" in rule_ids
    assert "hreflang_no_return" in rule_ids
    assert "insecure_http" in rule_ids
    assert home_d["page"]["custom"]["Price"] == "$99"
    assert home_d["page"]["schema_types"] == ["Organization"]
    assert old_d["page"]["redirect_hops"] == 2
    assert orph_d["page"]["is_orphan"] is True
    assert diff["added_count"] >= 1 and diff["removed_count"] >= 1
    assert len(xlsx_b) > 2000 and len(csv_b) > 500 and len(json_b) > 500

    print("CUSTOM_EXTRACT:", home_d["page"]["custom"])
    print("SCHEMA_TYPES:", home_d["page"]["schema_types"])
    print("OLD_REDIRECT_HOPS:", old_d["page"]["redirect_hops"])
    print("ORPHAN_DETECTED:", orph_d["page"]["is_orphan"])
    print("DIFF:", f"+{diff['added_count']} / -{diff['removed_count']} URLs")
    print("EXPORTS:", f"csv={len(csv_b)} json={len(json_b)} xlsx={len(xlsx_b)}")

    with db.get_conn() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (pid,))
        conn.execute("DELETE FROM notifications WHERE title LIKE '%M1_TEST_RUN%'")
    dp = db.get_duckdb_path(pid)
    if dp.exists():
        dp.unlink()
    ex_dir = get_paths().exports_dir
    for name in (csv_n, json_n, xlsx_n):
        fp = ex_dir / name
        if fp.exists():
            fp.unlink()
    srv.shutdown()
    print("M1_E2E_ALL_PASSED")


if __name__ == "__main__":
    main()
