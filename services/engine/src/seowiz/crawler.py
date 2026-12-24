from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
import xml.etree.ElementTree as ET
from collections import deque
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser

from seowiz.audit_rules import (
    compute_graph_metrics,
    compute_md5,
    compute_simhash,
    estimate_pixel_width,
    evaluate_audit_rules,
    same_domain,
)
from seowiz.crawl_store import save_crawl_data
from seowiz.db import create_notification, get_conn, utc_now
from seowiz.jobs import create_job, event_bus, update_job

MAX_BODY_BYTES = 2 * 1024 * 1024  # 2 MB cap per HTML response to protect RAM
SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".bmp",
    ".pdf", ".zip", ".rar", ".tar", ".gz", ".mp4", ".mp3", ".avi", ".mov",
    ".woff", ".woff2", ".ttf", ".eot", ".css", ".js", ".mjs", ".map",
)

# Active cancel flags keyed by crawl_id
_ACTIVE_CANCELS: dict[str, asyncio.Event] = {}
_ACTIVE_TASKS: dict[str, asyncio.Task[None]] = {}


def normalize_url(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "https").lower()
    if scheme not in ("http", "https"):
        return ""
    netloc = (parsed.netloc or "").lower()
    # Drop default ports
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    elif scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]
    path = parsed.path or "/"
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def _is_skippable_asset(url: str) -> bool:
    path = urlparse(url).path.lower()
    return any(path.endswith(ext) for ext in SKIP_EXTENSIONS)


def _extract_schema_info(tree: HTMLParser) -> tuple[list[str], list[str]]:
    types: set[str] = set()
    errors: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str):
                types.add(t)
            elif isinstance(t, list):
                for item in t:
                    if isinstance(item, str):
                        types.add(item)
            if "@graph" in node:
                walk(node["@graph"])

    for script in tree.css('script[type="application/ld+json"]'):
        raw = (script.text() or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
            walk(data)
            if isinstance(data, dict) and "@context" not in data:
                errors.append("JSON-LD block missing @context")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON-LD: {exc.msg}")
    return sorted(types), errors


def _extract_custom(
    tree: HTMLParser,
    raw_html: str,
    extractors: list[dict[str, Any]],
) -> dict[str, str]:
    results: dict[str, str] = {}
    for ex in extractors:
        name = ex["name"]
        kind = ex["kind"]
        expr = ex["expression"]
        attr = (ex.get("attribute") or "").strip()
        try:
            if kind == "css":
                node = tree.css_first(expr)
                if node is None:
                    results[name] = ""
                elif attr:
                    results[name] = (node.attributes.get(attr) or "").strip()[:300]
                else:
                    results[name] = (node.text(strip=True) or "")[:300]
            elif kind == "regex":
                m = re.search(expr, raw_html, re.IGNORECASE | re.DOTALL)
                results[name] = (m.group(1) if m and m.groups() else (m.group(0) if m else "")).strip()[:300]
        except Exception:
            results[name] = ""
    return results


def _parse_html_page(
    html: str,
    page_url: str,
    follow_subdomains: bool,
    extractors: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    tree = HTMLParser(html)

    # Title
    title_node = tree.css_first("title")
    title = (title_node.text(strip=True) if title_node else "")[:400]

    # Meta description & robots
    meta_desc = ""
    meta_robots = ""
    for m in tree.css("meta"):
        name_attr = (m.attributes.get("name") or "").lower()
        prop_attr = (m.attributes.get("property") or "").lower()
        content = (m.attributes.get("content") or "").strip()
        if name_attr == "description" and not meta_desc:
            meta_desc = content[:500]
        elif name_attr in ("robots", "googlebot") and content:
            meta_robots = f"{meta_robots}, {content}".strip(", ") if meta_robots else content
        elif prop_attr == "og:title":
            pass

    og_title_node = tree.css_first('meta[property="og:title"]')
    og_title = (og_title_node.attributes.get("content") or "").strip()[:300] if og_title_node else ""
    og_img_node = tree.css_first('meta[property="og:image"]')
    og_image = (og_img_node.attributes.get("content") or "").strip()[:500] if og_img_node else ""

    # Canonicals
    canonical_nodes = tree.css('link[rel~="canonical"]')
    canonical_vals = [
        normalize_url(urljoin(page_url, (n.attributes.get("href") or "").strip()))
        for n in canonical_nodes
        if (n.attributes.get("href") or "").strip()
    ]
    if len(canonical_vals) == 0:
        canonical = ""
        canonical_status = "missing"
    elif len(canonical_vals) > 1 and len(set(canonical_vals)) > 1:
        canonical = canonical_vals[0]
        canonical_status = "multiple"
    else:
        canonical = canonical_vals[0]
        if canonical == page_url:
            canonical_status = "self"
        elif same_domain(canonical, page_url, follow_subdomains=False):
            canonical_status = "cross_url"
        else:
            canonical_status = "cross_domain"

    # Hreflang
    hreflangs = []
    for ln in tree.css('link[rel="alternate"][hreflang]'):
        lang = (ln.attributes.get("hreflang") or "").strip()
        href = (ln.attributes.get("href") or "").strip()
        if lang and href:
            hreflangs.append({"lang": lang, "href": normalize_url(urljoin(page_url, href))})

    # Headings + skip detection
    headings = tree.css("h1, h2, h3, h4, h5, h6")
    h1_nodes = [n for n in headings if n.tag == "h1"]
    h1_first = (h1_nodes[0].text(strip=True) if h1_nodes else "")[:300]
    h2_count = sum(1 for n in headings if n.tag == "h2")
    h3_count = sum(1 for n in headings if n.tag == "h3")
    heading_skip = False
    prev_lvl = 0
    for n in headings:
        lvl = int(n.tag[1])
        if prev_lvl and lvl > prev_lvl + 1:
            heading_skip = True
            break
        prev_lvl = lvl

    # Images
    imgs = tree.css("img")
    img_total = len(imgs)
    img_missing_alt = sum(
        1 for im in imgs if not (im.attributes.get("alt") or "").strip()
    )

    # Structured data
    schema_types, schema_errors = _extract_schema_info(tree)

    # Custom extractors
    custom_data = _extract_custom(tree, html, extractors) if extractors else {}

    # Links
    parsed_links: list[dict[str, Any]] = []
    seen_targets: set[tuple[str, bool]] = set()
    int_out = 0
    ext_out = 0
    for a in tree.css("a[href]"):
        raw_href = (a.attributes.get("href") or "").strip()
        if not raw_href or raw_href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        resolved = normalize_url(urljoin(page_url, raw_href))
        if not resolved:
            continue
        is_int = same_domain(resolved, page_url, follow_subdomains=follow_subdomains)
        if _is_skippable_asset(resolved):
            continue
        rel = (a.attributes.get("rel") or "").lower()
        is_nf = "nofollow" in rel
        anchor = (a.text(strip=True) or "")[:240]
        parsed_links.append(
            {
                "source_url": page_url,
                "target_url": resolved,
                "anchor_text": anchor,
                "rel": rel,
                "is_internal": is_int,
                "is_nofollow": is_nf,
            }
        )
        key = (resolved, is_int)
        if key not in seen_targets:
            seen_targets.add(key)
            if is_int:
                int_out += 1
            else:
                ext_out += 1

    # Main body text for word count + MD5 + SimHash (strip scripts/styles/svg/noscript)
    for tag in tree.css("script, style, noscript, svg, template"):
        tag.decompose()
    body = tree.body
    body_text = body.text(separator=" ", strip=True) if body else ""
    words = re.findall(r"[A-Za-z0-9']+", body_text)
    word_count = len(words)

    extracted = {
        "title": title,
        "title_len": len(title),
        "title_px": estimate_pixel_width(title),
        "meta_desc": meta_desc,
        "meta_desc_len": len(meta_desc),
        "meta_desc_px": estimate_pixel_width(meta_desc, font_scale=0.82),
        "h1_first": h1_first,
        "h1_count": len(h1_nodes),
        "h2_count": h2_count,
        "h3_count": h3_count,
        "heading_skip": heading_skip,
        "word_count": word_count,
        "canonical": canonical,
        "canonical_status": canonical_status,
        "meta_robots": meta_robots,
        "hreflang_json": json.dumps(hreflangs),
        "schema_types_json": json.dumps(schema_types),
        "schema_errors_json": json.dumps(schema_errors),
        "og_title": og_title,
        "og_image": og_image,
        "img_total": img_total,
        "img_missing_alt": img_missing_alt,
        "internal_outlinks": int_out,
        "external_outlinks": ext_out,
        "md5_hash": compute_md5(body_text),
        "simhash": compute_simhash(body_text),
        "custom_json": json.dumps(custom_data),
    }
    return extracted, parsed_links


async def _fetch_robots_and_sitemaps(
    client: httpx.AsyncClient,
    start_url: str,
) -> tuple[RobotFileParser | None, list[str]]:
    parsed = urlparse(start_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    robots_url = f"{origin}/robots.txt"
    rp = RobotFileParser()
    sitemaps: list[str] = []

    try:
        res = await client.get(robots_url, timeout=8.0)
        if res.status_code == 200 and res.text:
            lines = res.text.splitlines()
            rp.parse(lines)
            for ln in lines:
                if ln.lower().startswith("sitemap:"):
                    sm = ln.split(":", 1)[1].strip()
                    if sm:
                        sitemaps.append(sm)
        else:
            rp = None
    except Exception:
        rp = None

    if not sitemaps:
        sitemaps.append(f"{origin}/sitemap.xml")
    return rp, sitemaps


async def _discover_sitemap_urls(
    client: httpx.AsyncClient,
    seed_sitemaps: list[str],
    limit: int = 2000,
) -> set[str]:
    found: set[str] = set()
    visited_sm: set[str] = set()
    queue = deque(seed_sitemaps)

    while queue and len(found) < limit and len(visited_sm) < 25:
        sm_url = queue.popleft()
        if sm_url in visited_sm:
            continue
        visited_sm.add(sm_url)
        try:
            res = await client.get(sm_url, timeout=10.0)
            if res.status_code != 200 or not res.content:
                continue
            root = ET.fromstring(res.content[: 3 * 1024 * 1024])
            for loc in root.iter():
                if loc.tag.endswith("loc") and loc.text:
                    u = loc.text.strip()
                    parent_is_sm = False
                    if u.lower().endswith(".xml") and "sitemap" in u.lower():
                        parent_is_sm = True
                    if parent_is_sm:
                        queue.append(u)
                    else:
                        nu = normalize_url(u)
                        if nu:
                            found.add(nu)
                            if len(found) >= limit:
                                break
        except Exception:
            continue
    return found


def _compute_indexability(
    status_code: int,
    content_type: str,
    meta_robots: str,
    x_robots: str,
    canonical_status: str,
) -> tuple[bool, str]:
    if status_code == 0:
        return False, "Fetch Error"
    if status_code >= 300:
        return False, f"HTTP {status_code}"
    if content_type and "text/html" not in content_type.lower():
        return False, f"Non-HTML ({content_type.split(';')[0]})"
    robots_combined = f"{meta_robots} {x_robots}".lower()
    if "noindex" in robots_combined:
        return False, "Noindex"
    if canonical_status in ("cross_url", "cross_domain"):
        return False, "Canonicalised"
    return True, "Indexable"


def _empty_page_record(crawl_id: str, url: str, in_sitemap: bool) -> dict[str, Any]:
    return {
        "crawl_id": crawl_id,
        "url": url,
        "normalized_url": url,
        "final_url": url,
        "status_code": 0,
        "redirect_chain_json": "[]",
        "redirect_hops": 0,
        "has_redirect_loop": False,
        "content_type": "",
        "response_time_ms": 0,
        "byte_size": 0,
        "title": "",
        "title_len": 0,
        "title_px": 0,
        "meta_desc": "",
        "meta_desc_len": 0,
        "meta_desc_px": 0,
        "h1_first": "",
        "h1_count": 0,
        "h2_count": 0,
        "h3_count": 0,
        "heading_skip": False,
        "word_count": 0,
        "canonical": "",
        "canonical_status": "missing",
        "meta_robots": "",
        "x_robots_tag": "",
        "indexable": False,
        "indexability_reason": "",
        "hreflang_json": "[]",
        "schema_types_json": "[]",
        "schema_errors_json": "[]",
        "og_title": "",
        "og_image": "",
        "img_total": 0,
        "img_missing_alt": 0,
        "internal_outlinks": 0,
        "external_outlinks": 0,
        "inlinks_count": 0,
        "internal_pagerank": 0.0,
        "depth": -1,
        "in_sitemap": in_sitemap,
        "is_orphan": False,
        "md5_hash": "",
        "simhash": "",
        "custom_json": "{}",
        "error_text": "",
        "fetched_at": utc_now(),
    }


def _update_crawl_row(crawl_id: str, **fields: Any) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [crawl_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE crawls SET {cols} WHERE id = ?", vals)


def get_crawl_row(crawl_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM crawls WHERE id = ?", (crawl_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["respect_robots"] = bool(d["respect_robots"])
        d["follow_subdomains"] = bool(d["follow_subdomains"])
        d["summary"] = json.loads(d.pop("summary_json", "{}") or "{}")
        return d


def list_project_crawls(project_id: str) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM crawls WHERE project_id = ? ORDER BY created_at DESC LIMIT 30",
            (project_id,),
        ).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        d["respect_robots"] = bool(d["respect_robots"])
        d["follow_subdomains"] = bool(d["follow_subdomains"])
        d["summary"] = json.loads(d.pop("summary_json", "{}") or "{}")
        out.append(d)
    return out


async def run_crawl_pipeline(
    *,
    crawl_id: str,
    job_id: str,
    project_id: str,
    start_url: str,
    mode: str,
    url_list: list[str],
    max_urls: int,
    concurrency: int,
    respect_robots: bool,
    follow_subdomains: bool,
    user_agent: str,
) -> dict[str, Any]:
    """Execute a full polite async crawl, compute link graph + rules, and persist to DuckDB."""
    cancel_event = asyncio.Event()
    _ACTIVE_CANCELS[crawl_id] = cancel_event
    t0 = time.monotonic()

    with get_conn() as conn:
        ext_rows = conn.execute(
            "SELECT name, kind, expression, attribute FROM custom_extractors WHERE project_id = ?",
            (project_id,),
        ).fetchall()
        extractors = [dict(r) for r in ext_rows]

    norm_start = normalize_url(start_url)
    _update_crawl_row(crawl_id, status="running", started_at=utc_now())
    update_job(job_id, status="running", progress=2.0, stage="Preparing", message=f"Checking robots.txt & sitemap for {norm_start}")

    headers = {
        "User-Agent": user_agent or "SEOWizBot/0.1 (+https://local.seowiz)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    pages: list[dict[str, Any]] = []
    all_links: list[dict[str, Any]] = []
    queued: deque[str] = deque()
    seen: set[str] = set()
    sitemap_urls: set[str] = set()
    throttle_delay = 0.0
    failed_count = 0

    try:
        async with httpx.AsyncClient(
            http2=True,
            headers=headers,
            follow_redirects=False,
            verify=True,
            timeout=httpx.Timeout(12.0, connect=6.0),
            limits=httpx.Limits(max_connections=max(8, concurrency * 2), max_keepalive_connections=concurrency),
        ) as client:
            rp, sm_seeds = await _fetch_robots_and_sitemaps(client, norm_start)
            sitemap_urls = await _discover_sitemap_urls(client, sm_seeds, limit=max(500, max_urls))

            if mode == "list" and url_list:
                seeds = [normalize_url(u) for u in url_list]
                for s in seeds:
                    if s and s not in seen:
                        seen.add(s)
                        queued.append(s)
            elif mode == "sitemap" and sitemap_urls:
                for s in sorted(sitemap_urls):
                    if s not in seen and len(queued) < max_urls:
                        seen.add(s)
                        queued.append(s)
                if norm_start not in seen:
                    seen.add(norm_start)
                    queued.appendleft(norm_start)
            else:
                seen.add(norm_start)
                queued.append(norm_start)

            async def fetch_one(target: str) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
                nonlocal throttle_delay
                if throttle_delay > 0:
                    await asyncio.sleep(throttle_delay)

                rec = _empty_page_record(crawl_id, target, target in sitemap_urls)
                if respect_robots and rp is not None:
                    try:
                        if not rp.can_fetch(headers["User-Agent"], target):
                            rec["indexability_reason"] = "Blocked by robots.txt"
                            rec["error_text"] = "Disallowed by robots.txt"
                            return rec, [], []
                    except Exception:
                        pass

                chain: list[dict[str, Any]] = []
                visited_hops: set[str] = {target}
                curr = target
                t_req = time.monotonic()
                final_res: httpx.Response | None = None
                body_bytes = b""

                try:
                    for hop in range(8):
                        async with client.stream("GET", curr) as resp:
                            status = resp.status_code
                            if status in (429, 503):
                                throttle_delay = min(1.5, throttle_delay + 0.2)
                            if status in (301, 302, 303, 307, 308):
                                loc = resp.headers.get("location", "").strip()
                                next_url = normalize_url(urljoin(curr, loc)) if loc else ""
                                chain.append({"url": curr, "status": status, "location": next_url})
                                rec["status_code"] = status
                                if not next_url:
                                    break
                                if next_url in visited_hops:
                                    rec["has_redirect_loop"] = True
                                    rec["final_url"] = next_url
                                    break
                                visited_hops.add(next_url)
                                curr = next_url
                                rec["final_url"] = next_url
                                continue
                            # Final non-redirect response
                            rec["status_code"] = status
                            rec["final_url"] = curr
                            rec["content_type"] = resp.headers.get("content-type", "")
                            rec["x_robots_tag"] = resp.headers.get("x-robots-tag", "")
                            if "text/html" in rec["content_type"].lower():
                                chunks = []
                                size = 0
                                async for chunk in resp.aiter_bytes():
                                    chunks.append(chunk)
                                    size += len(chunk)
                                    if size >= MAX_BODY_BYTES:
                                        break
                                body_bytes = b"".join(chunks)
                                rec["byte_size"] = size
                            else:
                                rec["byte_size"] = int(resp.headers.get("content-length") or 0)
                            final_res = resp
                            break
                except Exception as exc:
                    rec["error_text"] = f"{type(exc).__name__}: {str(exc)[:180]}"
                    rec["response_time_ms"] = int((time.monotonic() - t_req) * 1000)
                    rec["indexable"], rec["indexability_reason"] = _compute_indexability(0, "", "", "", "missing")
                    return rec, [], []

                rec["response_time_ms"] = int((time.monotonic() - t_req) * 1000)
                rec["redirect_chain_json"] = json.dumps(chain)
                rec["redirect_hops"] = len(chain)

                extracted_links: list[dict[str, Any]] = []
                new_urls: list[str] = []

                if final_res is not None and body_bytes and "text/html" in rec["content_type"].lower():
                    encoding = final_res.encoding or "utf-8"
                    html_text = body_bytes.decode(encoding, errors="replace")
                    parsed, extracted_links = _parse_html_page(
                        html_text, rec["final_url"], follow_subdomains, extractors
                    )
                    rec.update(parsed)
                    if mode == "spider":
                        for lnk in extracted_links:
                            if lnk["is_internal"]:
                                new_urls.append(lnk["target_url"])
                elif chain and rec["final_url"] and same_domain(rec["final_url"], norm_start, follow_subdomains):
                    if mode == "spider":
                        new_urls.append(rec["final_url"])

                rec["indexable"], rec["indexability_reason"] = _compute_indexability(
                    rec["status_code"],
                    rec["content_type"],
                    rec["meta_robots"],
                    rec["x_robots_tag"],
                    rec["canonical_status"],
                )
                return rec, extracted_links, new_urls

            # Controlled concurrent batch loop
            sem = asyncio.Semaphore(max(1, min(32, concurrency)))

            async def bounded_fetch(u: str) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
                async with sem:
                    return await fetch_one(u)

            last_emit = 0.0
            while queued and len(pages) < max_urls and not cancel_event.is_set():
                remaining = max_urls - len(pages)
                batch_size = min(len(queued), max(1, min(concurrency, remaining)))
                batch = [queued.popleft() for _ in range(batch_size)]
                results = await asyncio.gather(*(bounded_fetch(u) for u in batch))

                for rec, extracted_links, new_urls in results:
                    pages.append(rec)
                    all_links.extend(extracted_links)
                    if rec["status_code"] == 0 or rec["status_code"] >= 400:
                        failed_count += 1
                    for nu in new_urls:
                        if nu not in seen and len(seen) < max_urls * 4:
                            seen.add(nu)
                            queued.append(nu)

                now_mono = time.monotonic()
                if now_mono - last_emit >= 0.35 or not queued or len(pages) >= max_urls:
                    elapsed = max(0.05, now_mono - t0)
                    pct = min(88.0, (len(pages) / max(1, min(max_urls, len(seen)))) * 88.0)
                    speed = round(len(pages) / elapsed, 1)
                    curr_u = pages[-1]["normalized_url"] if pages else norm_start
                    event_bus.publish(
                        "crawl.progress",
                        {
                            "crawl_id": crawl_id,
                            "project_id": project_id,
                            "status": "running",
                            "stage": "Crawling",
                            "progress": round(pct, 1),
                            "urls_crawled": len(pages),
                            "urls_discovered": len(seen),
                            "urls_failed": failed_count,
                            "urls_per_sec": speed,
                            "elapsed_sec": round(elapsed, 1),
                            "current_url": curr_u,
                        },
                    )
                    last_emit = now_mono

        # Post-crawl graph & audit rule engine
        update_job(job_id, progress=92.0, stage="Analyzing graph & rules", message=f"Auditing {len(pages)} crawled URLs…")
        compute_graph_metrics(pages, all_links, norm_start)
        issues, sev_counts, health_score = evaluate_audit_rules(crawl_id, pages, all_links)

        save_crawl_data(project_id, crawl_id, pages, all_links, issues)

        duration = round(time.monotonic() - t0, 2)
        final_status = "cancelled" if cancel_event.is_set() else "completed"
        indexable_count = sum(1 for p in pages if p["indexable"])
        orphan_count = sum(1 for p in pages if p["is_orphan"])
        redirect_count = sum(1 for p in pages if p["redirect_hops"] > 0)
        summary = {
            "indexable_count": indexable_count,
            "non_indexable_count": len(pages) - indexable_count,
            "orphan_count": orphan_count,
            "redirect_count": redirect_count,
            "sitemap_urls_found": len(sitemap_urls),
            "links_collected": len(all_links),
        }

        _update_crawl_row(
            crawl_id,
            status=final_status,
            urls_discovered=len(seen),
            urls_crawled=len(pages),
            urls_failed=failed_count,
            error_count=sev_counts["error"],
            warning_count=sev_counts["warning"],
            notice_count=sev_counts["notice"],
            health_score=health_score,
            duration_sec=duration,
            summary_json=json.dumps(summary),
            finished_at=utc_now(),
        )

        msg = (
            f"Crawled {len(pages)} URLs in {duration}s · Health {health_score}/100 · "
            f"{sev_counts['error']} errors, {sev_counts['warning']} warnings."
        )
        update_job(
            job_id,
            status="completed" if final_status == "completed" else "cancelled",
            progress=100.0,
            stage="Done" if final_status == "completed" else "Cancelled",
            message=msg,
            result={"crawl_id": crawl_id, "health_score": health_score, "urls_crawled": len(pages)},
        )
        event_bus.publish(
            "crawl.progress",
            {
                "crawl_id": crawl_id,
                "project_id": project_id,
                "status": final_status,
                "stage": "Done" if final_status == "completed" else "Cancelled",
                "progress": 100.0,
                "urls_crawled": len(pages),
                "urls_discovered": len(seen),
                "urls_failed": failed_count,
                "health_score": health_score,
                "elapsed_sec": duration,
            },
        )
        return get_crawl_row(crawl_id) or {}

    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        _update_crawl_row(crawl_id, status="failed", error=err_msg, finished_at=utc_now())
        update_job(job_id, status="failed", stage="Error", message=err_msg, error=err_msg)
        event_bus.publish(
            "crawl.progress",
            {"crawl_id": crawl_id, "project_id": project_id, "status": "failed", "error": err_msg},
        )
        notif = create_notification("error", "Crawl failed", err_msg)
        event_bus.publish("notification.created", notif)
        raise
    finally:
        _ACTIVE_CANCELS.pop(crawl_id, None)
        _ACTIVE_TASKS.pop(crawl_id, None)


def start_crawl_background(
    *,
    project_id: str,
    start_url: str,
    mode: str = "spider",
    url_list: list[str] | None = None,
    max_urls: int = 500,
    concurrency: int = 6,
    respect_robots: bool = True,
    follow_subdomains: bool = False,
    user_agent: str = "SEOWizBot/0.1 (+https://local.seowiz)",
) -> dict[str, Any]:
    crawl_id = str(uuid.uuid4())
    norm_start = normalize_url(start_url)
    if not norm_start:
        raise ValueError("Provide a valid http:// or https:// URL.")

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO crawls (
                id, project_id, start_url, mode, status, max_urls, concurrency,
                respect_robots, follow_subdomains, user_agent, created_at
            ) VALUES (?, ?, ?, ?, 'queued', ?, ?, ?, ?, ?, ?)
            """,
            (
                crawl_id,
                project_id,
                norm_start,
                mode,
                max(1, min(25000, int(max_urls))),
                max(1, min(32, int(concurrency))),
                1 if respect_robots else 0,
                1 if follow_subdomains else 0,
                user_agent,
                utc_now(),
            ),
        )

    job = create_job("crawl", f"Crawl {urlparse(norm_start).netloc}", project_id=project_id, payload={"crawl_id": crawl_id})
    task = asyncio.create_task(
        run_crawl_pipeline(
            crawl_id=crawl_id,
            job_id=job["id"],
            project_id=project_id,
            start_url=norm_start,
            mode=mode,
            url_list=url_list or [],
            max_urls=max(1, min(25000, int(max_urls))),
            concurrency=max(1, min(32, int(concurrency))),
            respect_robots=respect_robots,
            follow_subdomains=follow_subdomains,
            user_agent=user_agent,
        )
    )
    _ACTIVE_TASKS[crawl_id] = task
    return get_crawl_row(crawl_id) or {"id": crawl_id}


def cancel_crawl(crawl_id: str) -> bool:
    ev = _ACTIVE_CANCELS.get(crawl_id)
    if ev is not None:
        ev.set()
        return True
    return False
