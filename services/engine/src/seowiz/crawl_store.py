from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from seowiz.audit_rules import RULE_META
from seowiz.config import get_paths
from seowiz.db import get_conn, get_duckdb

URL_COLS = [
    "crawl_id",
    "url",
    "normalized_url",
    "final_url",
    "status_code",
    "redirect_chain_json",
    "redirect_hops",
    "has_redirect_loop",
    "content_type",
    "response_time_ms",
    "byte_size",
    "title",
    "title_len",
    "title_px",
    "meta_desc",
    "meta_desc_len",
    "meta_desc_px",
    "h1_first",
    "h1_count",
    "h2_count",
    "h3_count",
    "heading_skip",
    "word_count",
    "canonical",
    "canonical_status",
    "meta_robots",
    "x_robots_tag",
    "indexable",
    "indexability_reason",
    "hreflang_json",
    "schema_types_json",
    "schema_errors_json",
    "og_title",
    "og_image",
    "img_total",
    "img_missing_alt",
    "internal_outlinks",
    "external_outlinks",
    "inlinks_count",
    "internal_pagerank",
    "depth",
    "in_sitemap",
    "is_orphan",
    "md5_hash",
    "simhash",
    "custom_json",
    "error_text",
    "fetched_at",
]


def ensure_duck_schema(project_id: str) -> None:
    with get_duckdb(project_id) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS crawl_urls (
                crawl_id VARCHAR,
                url VARCHAR,
                normalized_url VARCHAR,
                final_url VARCHAR,
                status_code INTEGER,
                redirect_chain_json VARCHAR,
                redirect_hops INTEGER,
                has_redirect_loop BOOLEAN,
                content_type VARCHAR,
                response_time_ms INTEGER,
                byte_size INTEGER,
                title VARCHAR,
                title_len INTEGER,
                title_px INTEGER,
                meta_desc VARCHAR,
                meta_desc_len INTEGER,
                meta_desc_px INTEGER,
                h1_first VARCHAR,
                h1_count INTEGER,
                h2_count INTEGER,
                h3_count INTEGER,
                heading_skip BOOLEAN,
                word_count INTEGER,
                canonical VARCHAR,
                canonical_status VARCHAR,
                meta_robots VARCHAR,
                x_robots_tag VARCHAR,
                indexable BOOLEAN,
                indexability_reason VARCHAR,
                hreflang_json VARCHAR,
                schema_types_json VARCHAR,
                schema_errors_json VARCHAR,
                og_title VARCHAR,
                og_image VARCHAR,
                img_total INTEGER,
                img_missing_alt INTEGER,
                internal_outlinks INTEGER,
                external_outlinks INTEGER,
                inlinks_count INTEGER,
                internal_pagerank DOUBLE,
                depth INTEGER,
                in_sitemap BOOLEAN,
                is_orphan BOOLEAN,
                md5_hash VARCHAR,
                simhash VARCHAR,
                custom_json VARCHAR,
                error_text VARCHAR,
                fetched_at VARCHAR
            );
            CREATE TABLE IF NOT EXISTS crawl_links (
                crawl_id VARCHAR,
                source_url VARCHAR,
                target_url VARCHAR,
                anchor_text VARCHAR,
                rel VARCHAR,
                is_internal BOOLEAN,
                is_nofollow BOOLEAN
            );
            CREATE TABLE IF NOT EXISTS crawl_issues (
                crawl_id VARCHAR,
                rule_id VARCHAR,
                severity VARCHAR,
                category VARCHAR,
                url VARCHAR,
                detail VARCHAR,
                why_it_matters VARCHAR,
                recommendation VARCHAR
            );
            """
        )


def save_crawl_data(
    project_id: str,
    crawl_id: str,
    pages: list[dict[str, Any]],
    links: list[dict[str, Any]],
    issues: list[dict[str, Any]],
) -> None:
    ensure_duck_schema(project_id)
    with get_duckdb(project_id) as conn:
        conn.execute("DELETE FROM crawl_urls WHERE crawl_id = ?", [crawl_id])
        conn.execute("DELETE FROM crawl_links WHERE crawl_id = ?", [crawl_id])
        conn.execute("DELETE FROM crawl_issues WHERE crawl_id = ?", [crawl_id])

        if pages:
            placeholders = ",".join(["?"] * len(URL_COLS))
            rows = [tuple(p.get(c) for c in URL_COLS) for p in pages]
            conn.executemany(f"INSERT INTO crawl_urls VALUES ({placeholders})", rows)

        if links:
            link_rows = [
                (
                    crawl_id,
                    lnk["source_url"],
                    lnk["target_url"],
                    lnk.get("anchor_text", "")[:240],
                    lnk.get("rel", "")[:120],
                    bool(lnk["is_internal"]),
                    bool(lnk.get("is_nofollow", False)),
                )
                for lnk in links
            ]
            conn.executemany("INSERT INTO crawl_links VALUES (?,?,?,?,?,?,?)", link_rows)

        if issues:
            issue_rows = [
                (
                    i["crawl_id"],
                    i["rule_id"],
                    i["severity"],
                    i["category"],
                    i["url"],
                    i["detail"],
                    i["why_it_matters"],
                    i["recommendation"],
                )
                for i in issues
            ]
            conn.executemany("INSERT INTO crawl_issues VALUES (?,?,?,?,?,?,?,?)", issue_rows)


def delete_crawl_data(project_id: str, crawl_id: str) -> None:
    ensure_duck_schema(project_id)
    with get_duckdb(project_id) as conn:
        conn.execute("DELETE FROM crawl_urls WHERE crawl_id = ?", [crawl_id])
        conn.execute("DELETE FROM crawl_links WHERE crawl_id = ?", [crawl_id])
        conn.execute("DELETE FROM crawl_issues WHERE crawl_id = ?", [crawl_id])


def query_urls(
    project_id: str,
    crawl_id: str,
    *,
    search: str = "",
    status_group: str = "all",
    indexable: str = "all",
    rule_id: str = "",
    orphan_only: bool = False,
    sort_by: str = "inlinks_count",
    sort_dir: str = "desc",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    ensure_duck_schema(project_id)
    allowed_sort = {
        "normalized_url",
        "status_code",
        "response_time_ms",
        "title_len",
        "word_count",
        "depth",
        "inlinks_count",
        "internal_pagerank",
        "redirect_hops",
        "img_missing_alt",
    }
    col = sort_by if sort_by in allowed_sort else "inlinks_count"
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"

    clauses = ["u.crawl_id = ?"]
    params: list[Any] = [crawl_id]

    if search.strip():
        like = f"%{search.strip().lower()}%"
        clauses.append("(LOWER(u.normalized_url) LIKE ? OR LOWER(u.title) LIKE ? OR LOWER(u.h1_first) LIKE ?)")
        params.extend([like, like, like])

    if status_group == "2xx":
        clauses.append("u.status_code >= 200 AND u.status_code < 300")
    elif status_group == "3xx":
        clauses.append("u.status_code >= 300 AND u.status_code < 400")
    elif status_group == "4xx":
        clauses.append("u.status_code >= 400 AND u.status_code < 500")
    elif status_group == "5xx":
        clauses.append("u.status_code >= 500")
    elif status_group == "error":
        clauses.append("(u.status_code = 0 OR u.status_code >= 400)")

    if indexable == "yes":
        clauses.append("u.indexable = TRUE")
    elif indexable == "no":
        clauses.append("u.indexable = FALSE")

    if orphan_only:
        clauses.append("u.is_orphan = TRUE")

    if rule_id.strip():
        clauses.append(
            "EXISTS (SELECT 1 FROM crawl_issues i WHERE i.crawl_id = u.crawl_id AND i.url = u.normalized_url AND i.rule_id = ?)"
        )
        params.append(rule_id.strip())

    where_sql = " AND ".join(clauses)
    with get_duckdb(project_id) as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM crawl_urls u WHERE {where_sql}", params
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT u.*
            FROM crawl_urls u
            WHERE {where_sql}
            ORDER BY u.{col} {direction}, u.normalized_url ASC
            LIMIT ? OFFSET ?
            """,
            [*params, max(1, min(500, limit)), max(0, offset)],
        )
        cols = [d[0] for d in rows.description]
        items = [dict(zip(cols, r)) for r in rows.fetchall()]

    return {"total": int(total), "limit": limit, "offset": offset, "items": items}


def query_issues_summary(project_id: str, crawl_id: str) -> dict[str, Any]:
    ensure_duck_schema(project_id)
    with get_duckdb(project_id) as conn:
        rows = conn.execute(
            """
            SELECT rule_id, severity, category, COUNT(*) AS count,
                   ANY_VALUE(why_it_matters) AS why_it_matters,
                   ANY_VALUE(recommendation) AS recommendation,
                   ANY_VALUE(detail) AS sample_detail
            FROM crawl_issues
            WHERE crawl_id = ?
            GROUP BY rule_id, severity, category
            ORDER BY
                CASE severity WHEN 'error' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END,
                count DESC
            """,
            [crawl_id],
        ).fetchall()
    items = [
        {
            "rule_id": r[0],
            "severity": r[1],
            "category": r[2],
            "count": int(r[3]),
            "why_it_matters": r[4],
            "recommendation": r[5],
            "sample_detail": r[6],
        }
        for r in rows
    ]
    return {"issues": items}


def inspect_url_detail(project_id: str, crawl_id: str, url: str) -> dict[str, Any] | None:
    ensure_duck_schema(project_id)
    with get_duckdb(project_id) as conn:
        cur = conn.execute(
            "SELECT * FROM crawl_urls WHERE crawl_id = ? AND normalized_url = ? LIMIT 1",
            [crawl_id, url],
        )
        row = cur.fetchone()
        if not row:
            return None
        cols = [d[0] for d in cur.description]
        page = dict(zip(cols, row))

        page["redirect_chain"] = json.loads(page.get("redirect_chain_json") or "[]")
        page["hreflang"] = json.loads(page.get("hreflang_json") or "[]")
        page["schema_types"] = json.loads(page.get("schema_types_json") or "[]")
        page["schema_errors"] = json.loads(page.get("schema_errors_json") or "[]")
        page["custom"] = json.loads(page.get("custom_json") or "{}")

        inlinks = [
            {"source_url": r[0], "anchor_text": r[1], "is_nofollow": bool(r[2])}
            for r in conn.execute(
                """
                SELECT source_url, anchor_text, is_nofollow
                FROM crawl_links
                WHERE crawl_id = ? AND target_url = ? AND is_internal = TRUE
                LIMIT 100
                """,
                [crawl_id, url],
            ).fetchall()
        ]
        outlinks = [
            {
                "target_url": r[0],
                "anchor_text": r[1],
                "is_internal": bool(r[2]),
                "is_nofollow": bool(r[3]),
            }
            for r in conn.execute(
                """
                SELECT target_url, anchor_text, is_internal, is_nofollow
                FROM crawl_links
                WHERE crawl_id = ? AND source_url = ?
                LIMIT 150
                """,
                [crawl_id, url],
            ).fetchall()
        ]
        issues = [
            {
                "rule_id": r[0],
                "severity": r[1],
                "category": r[2],
                "detail": r[3],
                "why_it_matters": r[4],
                "recommendation": r[5],
            }
            for r in conn.execute(
                """
                SELECT rule_id, severity, category, detail, why_it_matters, recommendation
                FROM crawl_issues
                WHERE crawl_id = ? AND url = ?
                ORDER BY CASE severity WHEN 'error' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END
                """,
                [crawl_id, url],
            ).fetchall()
        ]

    return {
        "page": page,
        "inlinks": inlinks,
        "outlinks": outlinks,
        "issues": issues,
    }


def diff_crawls(project_id: str, base_crawl_id: str, compare_crawl_id: str) -> dict[str, Any]:
    """Compare base (older) vs compare (newer) crawl snapshots."""
    ensure_duck_schema(project_id)
    with get_duckdb(project_id) as conn:
        def load_map(cid: str) -> dict[str, dict[str, Any]]:
            rows = conn.execute(
                """
                SELECT normalized_url, status_code, title, h1_first, canonical, indexable
                FROM crawl_urls WHERE crawl_id = ?
                """,
                [cid],
            ).fetchall()
            return {
                r[0]: {
                    "url": r[0],
                    "status_code": r[1],
                    "title": r[2] or "",
                    "h1_first": r[3] or "",
                    "canonical": r[4] or "",
                    "indexable": bool(r[5]),
                }
                for r in rows
            }

        def load_issue_pairs(cid: str) -> set[tuple[str, str]]:
            return {
                (r[0], r[1])
                for r in conn.execute(
                    "SELECT rule_id, url FROM crawl_issues WHERE crawl_id = ?",
                    [cid],
                ).fetchall()
            }

        a = load_map(base_crawl_id)
        b = load_map(compare_crawl_id)
        ia = load_issue_pairs(base_crawl_id)
        ib = load_issue_pairs(compare_crawl_id)

    added = sorted(set(b) - set(a))
    removed = sorted(set(a) - set(b))
    common = sorted(set(a) & set(b))

    status_changes = []
    title_changes = []
    indexability_changes = []
    for u in common:
        pa, pb = a[u], b[u]
        if pa["status_code"] != pb["status_code"]:
            status_changes.append({"url": u, "from": pa["status_code"], "to": pb["status_code"]})
        if pa["title"] != pb["title"]:
            title_changes.append({"url": u, "from": pa["title"], "to": pb["title"]})
        if pa["indexable"] != pb["indexable"]:
            indexability_changes.append({"url": u, "from": pa["indexable"], "to": pb["indexable"]})

    new_issues = [
        {"rule_id": rid, "url": u, "severity": RULE_META.get(rid, ("notice",))[0]}
        for (rid, u) in sorted(ib - ia)
    ]
    fixed_issues = [
        {"rule_id": rid, "url": u, "severity": RULE_META.get(rid, ("notice",))[0]}
        for (rid, u) in sorted(ia - ib)
    ]

    return {
        "base_crawl_id": base_crawl_id,
        "compare_crawl_id": compare_crawl_id,
        "added_count": len(added),
        "removed_count": len(removed),
        "status_changes_count": len(status_changes),
        "title_changes_count": len(title_changes),
        "indexability_changes_count": len(indexability_changes),
        "new_issues_count": len(new_issues),
        "fixed_issues_count": len(fixed_issues),
        "added_urls": added[:100],
        "removed_urls": removed[:100],
        "status_changes": status_changes[:100],
        "title_changes": title_changes[:100],
        "indexability_changes": indexability_changes[:100],
        "new_issues": new_issues[:150],
        "fixed_issues": fixed_issues[:150],
    }


def export_crawl(project_id: str, crawl_id: str, fmt: str) -> tuple[bytes, str, str]:
    """Export crawl data as csv, json, or multi-sheet xlsx; also saves a copy in D:\\SEOWizData\\exports."""
    ensure_duck_schema(project_id)
    with get_conn() as sconn:
        meta = sconn.execute("SELECT * FROM crawls WHERE id = ?", (crawl_id,)).fetchone()
    crawl_meta = dict(meta) if meta else {"id": crawl_id}

    with get_duckdb(project_id) as conn:
        u_cur = conn.execute(
            "SELECT * FROM crawl_urls WHERE crawl_id = ? ORDER BY inlinks_count DESC",
            [crawl_id],
        )
        u_cols = [d[0] for d in u_cur.description]
        urls = [dict(zip(u_cols, r)) for r in u_cur.fetchall()]

        i_cur = conn.execute(
            "SELECT rule_id, severity, category, url, detail, why_it_matters, recommendation FROM crawl_issues WHERE crawl_id = ? ORDER BY severity, rule_id",
            [crawl_id],
        )
        i_cols = [d[0] for d in i_cur.description]
        issues = [dict(zip(i_cols, r)) for r in i_cur.fetchall()]

        l_cur = conn.execute(
            "SELECT source_url, target_url, anchor_text, rel, is_internal, is_nofollow FROM crawl_links WHERE crawl_id = ? LIMIT 25000",
            [crawl_id],
        )
        l_cols = [d[0] for d in l_cur.description]
        links = [dict(zip(l_cols, r)) for r in l_cur.fetchall()]

    fmt_l = fmt.lower()
    short_id = crawl_id[:8]
    exports_dir = get_paths().exports_dir

    if fmt_l == "json":
        payload = json.dumps({"crawl": crawl_meta, "urls": urls, "issues": issues}, indent=2).encode("utf-8")
        filename = f"seowiz-crawl-{short_id}.json"
        mime = "application/json"
    elif fmt_l == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=u_cols)
        writer.writeheader()
        writer.writerows(urls)
        payload = buf.getvalue().encode("utf-8-sig")
        filename = f"seowiz-crawl-{short_id}.csv"
        mime = "text/csv; charset=utf-8"
    elif fmt_l == "xlsx":
        wb = Workbook()
        header_fill = PatternFill(start_color="18181D", end_color="18181D", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        ws_sum = wb.active
        ws_sum.title = "Summary"
        ws_sum.append(["Metric", "Value"])
        for cell in ws_sum[1]:
            cell.fill = header_fill
            cell.font = header_font
        for k in (
            "start_url",
            "mode",
            "status",
            "urls_crawled",
            "error_count",
            "warning_count",
            "notice_count",
            "health_score",
            "duration_sec",
            "finished_at",
        ):
            ws_sum.append([k, crawl_meta.get(k, "")])

        def write_sheet(name: str, cols: list[str], rows: list[dict[str, Any]]) -> None:
            ws = wb.create_sheet(title=name)
            ws.append(cols)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            for r in rows:
                ws.append([str(r.get(c, ""))[:32000] for c in cols])

        compact_cols = [
            "normalized_url",
            "status_code",
            "indexable",
            "indexability_reason",
            "title",
            "title_len",
            "meta_desc",
            "meta_desc_len",
            "h1_first",
            "h1_count",
            "word_count",
            "canonical",
            "depth",
            "inlinks_count",
            "internal_pagerank",
            "is_orphan",
            "redirect_hops",
            "response_time_ms",
            "img_missing_alt",
            "schema_types_json",
        ]
        write_sheet("URLs", compact_cols, urls)
        write_sheet("Issues", i_cols, issues)
        write_sheet("Redirects", ["normalized_url", "status_code", "redirect_hops", "final_url", "redirect_chain_json"], [u for u in urls if u.get("redirect_hops", 0) > 0])
        write_sheet("Links", l_cols, links)

        out = io.BytesIO()
        wb.save(out)
        payload = out.getvalue()
        filename = f"seowiz-crawl-{short_id}.xlsx"
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise ValueError(f"Unsupported export format: {fmt}")

    try:
        (Path(exports_dir) / filename).write_bytes(payload)
    except OSError:
        pass

    return payload, filename, mime
