from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict, deque
from typing import Any
from urllib.parse import urlparse

# Approximate Google desktop character pixel width map (proportional heuristic)
_NARROW_CHARS = set("ijltI1.,:;|!'()[]{}- ")
_WIDE_CHARS = set("mwMWGOQ@#%&")


def estimate_pixel_width(text: str, font_scale: float = 1.0) -> int:
    if not text:
        return 0
    total = 0.0
    for ch in text:
        if ch in _NARROW_CHARS:
            total += 4.2
        elif ch in _WIDE_CHARS:
            total += 12.2
        elif ch.isupper():
            total += 9.8
        else:
            total += 7.4
    return int(round(total * font_scale))


def compute_md5(text: str) -> str:
    norm = re.sub(r"\s+", " ", (text or "").strip().lower())
    if not norm:
        return ""
    return hashlib.md5(norm.encode("utf-8", errors="ignore")).hexdigest()


def compute_simhash(text: str) -> str:
    """Fast 64-bit SimHash over word 3-shingles for near-duplicate detection."""
    words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    if len(words) < 20:
        return ""
    shingles = (
        [" ".join(words[i : i + 3]) for i in range(len(words) - 2)]
        if len(words) >= 3
        else words
    )
    vec = [0] * 64
    for s in shingles[:600]:
        digest = int.from_bytes(
            hashlib.blake2b(s.encode("utf-8", errors="ignore"), digest_size=8).digest(),
            "big",
        )
        for bit in range(64):
            if digest & (1 << bit):
                vec[bit] += 1
            else:
                vec[bit] -= 1
    out = 0
    for bit in range(64):
        if vec[bit] > 0:
            out |= 1 << bit
    return f"{out:016x}"


def hamming_hex(h1: str, h2: str) -> int:
    if not h1 or not h2:
        return 64
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def compute_graph_metrics(
    pages: list[dict[str, Any]],
    links: list[dict[str, Any]],
    start_url: str,
) -> None:
    """Compute BFS crawl depth, inlinks count, orphan flag, and internal PageRank in-place."""
    by_url: dict[str, dict[str, Any]] = {p["normalized_url"]: p for p in pages}
    norm_start = _strip_slash_root(start_url)
    if norm_start not in by_url and pages:
        norm_start = pages[0]["normalized_url"]

    out_adj: dict[str, set[str]] = defaultdict(set)
    in_adj: dict[str, set[str]] = defaultdict(set)

    for lnk in links:
        if not lnk["is_internal"]:
            continue
        src = lnk["source_url"]
        tgt = lnk["target_url"]
        if src in by_url and tgt in by_url and src != tgt:
            out_adj[src].add(tgt)
            in_adj[tgt].add(src)

    # BFS depth from start URL
    depth_map: dict[str, int] = {}
    if norm_start in by_url:
        depth_map[norm_start] = 0
        q: deque[str] = deque([norm_start])
        while q:
            curr = q.popleft()
            d = depth_map[curr]
            for nxt in out_adj.get(curr, ()):
                if nxt not in depth_map:
                    depth_map[nxt] = d + 1
                    q.append(nxt)

    # Internal PageRank (20 iterations, damping=0.85)
    n = len(pages)
    if n > 0:
        damping = 0.85
        ranks = {u: 1.0 / n for u in by_url}
        for _ in range(20):
            dangling = sum(ranks[u] for u in by_url if not out_adj.get(u))
            next_ranks: dict[str, float] = {}
            base = (1.0 - damping) / n + damping * (dangling / n)
            for u in by_url:
                s = sum(ranks[src] / len(out_adj[src]) for src in in_adj.get(u, ()))
                next_ranks[u] = base + damping * s
            ranks = next_ranks
        max_r = max(ranks.values()) or 1.0
        for u, p in by_url.items():
            p["internal_pagerank"] = round((ranks[u] / max_r) * 100.0, 2)

    for u, p in by_url.items():
        inlinks = len(in_adj.get(u, ()))
        p["inlinks_count"] = inlinks
        p["depth"] = depth_map.get(u, -1)
        is_root = u == norm_start
        p["is_orphan"] = bool(not is_root and inlinks == 0 and (p["in_sitemap"] or p["status_code"] == 200))


def _strip_slash_root(url: str) -> str:
    return url.split("#", 1)[0]


# Rule metadata catalog: rule_id -> (severity, category, why_it_matters, recommendation)
RULE_META: dict[str, tuple[str, str, str, str]] = {
    "http_5xx": (
        "error",
        "HTTP & Status",
        "Server errors stop search engines and users from accessing pages and waste crawl budget.",
        "Inspect server/app logs for exceptions and restore a 200 OK response or remove internal links.",
    ),
    "http_4xx": (
        "error",
        "HTTP & Status",
        "Broken internal pages hurt user experience, leak link equity, and create crawl errors.",
        "Restore the page, add a 301 redirect to the closest relevant URL, or update internal links.",
    ),
    "redirect_loop": (
        "error",
        "Redirects",
        "Redirect loops make URLs permanently inaccessible to both browsers and crawlers.",
        "Trace the redirect chain and break the circular rule so it resolves to a 200 OK destination.",
    ),
    "redirect_chain": (
        "warning",
        "Redirects",
        "Multi-hop redirect chains slow down page loads and dilute crawler efficiency.",
        "Point links and redirects directly to the final destination URL in a single 301 hop.",
    ),
    "redirect_temp": (
        "notice",
        "Redirects",
        "Temporary 302/307 redirects tell crawlers the move may revert and don't always consolidate signals cleanly.",
        "Switch to a 301 permanent redirect if the destination change is permanent.",
    ),
    "fetch_error": (
        "error",
        "HTTP & Status",
        "Timeouts, DNS, or TLS failures prevent crawlers and visitors from loading the URL.",
        "Verify DNS, SSL certificate validity, firewall rules, and origin uptime.",
    ),
    "missing_title": (
        "error",
        "Metadata",
        "Title tags are one of the strongest on-page ranking signals and define the clickable SERP headline.",
        "Add a unique, descriptive <title> tag (30–60 chars, under ~580px) summarizing the page.",
    ),
    "duplicate_title": (
        "warning",
        "Metadata",
        "Duplicate titles confuse search engines about which URL should rank for a topic.",
        "Rewrite each title so every indexable page targets a distinct primary query.",
    ),
    "title_too_long": (
        "notice",
        "Metadata",
        "Titles wider than ~600px get truncated with an ellipsis in Google search results.",
        "Tighten the title to ~50–60 characters with primary keywords near the front.",
    ),
    "title_too_short": (
        "notice",
        "Metadata",
        "Very short titles miss keyword context and reduce click-through appeal.",
        "Expand the title to clearly describe the page topic and brand where helpful.",
    ),
    "missing_meta_desc": (
        "warning",
        "Metadata",
        "Without a meta description, Google writes snippets automatically which often lower CTR.",
        "Write a compelling, unique meta description (~120–155 chars) matching search intent.",
    ),
    "duplicate_meta_desc": (
        "notice",
        "Metadata",
        "Identical meta descriptions miss opportunities to tailor search snippets per page.",
        "Customize meta descriptions for each key landing page.",
    ),
    "meta_desc_too_long": (
        "notice",
        "Metadata",
        "Descriptions over ~160 chars (~960px) often truncate in SERPs.",
        "Condense the key value proposition and call to action into 120–155 characters.",
    ),
    "missing_h1": (
        "warning",
        "Headings",
        "Missing H1 headings weaken topical clarity for users, screen readers, and crawlers.",
        "Add one clear H1 describing the main page subject.",
    ),
    "multiple_h1": (
        "notice",
        "Headings",
        "Multiple H1 tags can dilute structural hierarchy if used for logos or UI chrome.",
        "Keep a single main H1 and demote secondary headings to H2–H6.",
    ),
    "duplicate_h1": (
        "notice",
        "Headings",
        "Repeated H1s across URLs can signal boilerplate templates or thin differentiation.",
        "Differentiate H1 headings so each page states its unique purpose.",
    ),
    "heading_skip": (
        "notice",
        "Headings",
        "Skipping heading levels (e.g. H1 directly to H3) hurts document outline clarity and accessibility.",
        "Nest headings sequentially (H1 → H2 → H3).",
    ),
    "missing_canonical": (
        "warning",
        "Canonicals",
        "Pages without a canonical tag risk duplicate-URL fragmentation from query parameters or variants.",
        "Add a self-referencing <link rel=\"canonical\" href=\"...\"> to indexable pages.",
    ),
    "canonical_cross_domain": (
        "warning",
        "Canonicals",
        "A cross-domain canonical tells Google to index the external URL instead of yours.",
        "Confirm this is intentional (syndication); otherwise point canonical to this domain.",
    ),
    "multiple_canonicals": (
        "error",
        "Canonicals",
        "Multiple canonical tags cause search engines to ignore all of them.",
        "Emit exactly one <link rel=\"canonical\"> element in <head>.",
    ),
    "noindex_in_sitemap": (
        "error",
        "Indexability",
        "Submitting a noindex URL inside your XML sitemap sends conflicting signals to Google.",
        "Remove the URL from the XML sitemap or remove the noindex directive if it should rank.",
    ),
    "images_missing_alt": (
        "warning",
        "Images",
        "Missing alt text harms accessibility and hides visual context from Google Image search.",
        "Add concise, descriptive alt text to informative images (empty alt=\"\" only for decorative).",
    ),
    "thin_content": (
        "warning",
        "Content",
        "Pages with fewer than 200 body words often struggle to rank or trigger helpful-content filters.",
        "Expand with useful answers, specs, or examples — or consolidate/noindex utility pages.",
    ),
    "exact_duplicate_content": (
        "error",
        "Duplicates",
        "Exact duplicate pages split ranking signals and waste crawl budget.",
        "301 redirect duplicates, set a canonical to the preferred URL, or differentiate the content.",
    ),
    "near_duplicate_content": (
        "warning",
        "Duplicates",
        "Near-duplicate pages compete with each other and dilute topical authority.",
        "Review pages flagged as similar and merge overlapping ones or add unique value.",
    ),
    "orphan_page": (
        "warning",
        "Internal Links",
        "Orphan pages have zero internal links pointing to them, making discovery and ranking hard.",
        "Add contextual internal links from related hubs, navigation, or category pages.",
    ),
    "deep_crawl_depth": (
        "notice",
        "Internal Links",
        "Pages more than 4 clicks from the homepage receive less crawler focus and PageRank.",
        "Flatten navigation or link key deep pages from category/hub pages.",
    ),
    "invalid_schema": (
        "error",
        "Structured Data",
        "Malformed JSON-LD prevents rich results (product stars, FAQs, breadcrumbs) from qualifying.",
        "Fix JSON syntax and include @context and @type matching Schema.org specs.",
    ),
    "hreflang_no_return": (
        "error",
        "International",
        "Missing return (reciprocal) hreflang tags cause Google to ignore the entire alternate-language cluster.",
        "Ensure every target page referenced in hreflang links back with matching alternate tags.",
    ),
    "insecure_http": (
        "error",
        "Security",
        "Serving pages over plain HTTP hurts trust, browser warnings, and HTTPS ranking preference.",
        "Enable HTTPS and force a site-wide 301 redirect from http:// to https://.",
    ),
    "slow_response": (
        "warning",
        "Performance",
        "Slow server TTFB (> 1,200 ms) degrades Core Web Vitals and throttles crawler throughput.",
        "Investigate caching, database queries, CDN edge caching, or server capacity.",
    ),
    "broken_outbound_link": (
        "notice",
        "Internal Links",
        "Pages linking to broken internal URLs hurt user journeys and waste link equity.",
        "Update anchor hrefs to live destinations or remove dead links.",
    ),
}


def evaluate_audit_rules(
    crawl_id: str,
    pages: list[dict[str, Any]],
    links: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, int], float]:
    """Run all M1 technical SEO rules and return (issues, severity_counts, health_score)."""
    issues: list[dict[str, Any]] = []

    def add(rule_id: str, url: str, detail: str) -> None:
        sev, cat, why, rec = RULE_META[rule_id]
        issues.append(
            {
                "crawl_id": crawl_id,
                "rule_id": rule_id,
                "severity": sev,
                "category": cat,
                "url": url,
                "detail": detail,
                "why_it_matters": why,
                "recommendation": rec,
            }
        )

    title_map: dict[str, list[str]] = defaultdict(list)
    desc_map: dict[str, list[str]] = defaultdict(list)
    h1_map: dict[str, list[str]] = defaultdict(list)
    md5_map: dict[str, list[str]] = defaultdict(list)
    hreflang_out: dict[str, set[str]] = defaultdict(set)
    status_by_url: dict[str, int] = {p["normalized_url"]: p["status_code"] for p in pages}

    for p in pages:
        u = p["normalized_url"]
        sc = p["status_code"]

        if p["error_text"] and sc == 0:
            add("fetch_error", u, p["error_text"][:220])
            continue

        if u.startswith("http://"):
            add("insecure_http", u, "Served over unencrypted HTTP.")

        if p["has_redirect_loop"]:
            add("redirect_loop", u, f"Redirect loop after {p['redirect_hops']} hops.")
        elif p["redirect_hops"] >= 2:
            add("redirect_chain", u, f"{p['redirect_hops']} redirect hops to {p['final_url']}.")
        elif sc in (302, 303, 307):
            add("redirect_temp", u, f"HTTP {sc} temporary redirect to {p['final_url']}.")

        if sc >= 500:
            add("http_5xx", u, f"HTTP {sc} server error.")
            continue
        if 400 <= sc < 500:
            add("http_4xx", u, f"HTTP {sc} client error.")
            continue

        if p["response_time_ms"] > 1200:
            add("slow_response", u, f"TTFB/fetch took {p['response_time_ms']} ms.")

        is_html = "text/html" in (p["content_type"] or "").lower()
        if not is_html or sc != 200:
            continue

        # Indexability vs sitemap conflict
        if not p["indexable"] and p["in_sitemap"]:
            add("noindex_in_sitemap", u, f"In sitemap but non-indexable ({p['indexability_reason']}).")

        # Title rules
        if not p["title"]:
            add("missing_title", u, "No <title> element found.")
        else:
            if p["indexable"]:
                title_map[p["title"].strip().lower()].append(u)
            if p["title_px"] > 600 or p["title_len"] > 65:
                add("title_too_long", u, f"{p['title_len']} chars (~{p['title_px']}px).")
            elif p["title_len"] < 25:
                add("title_too_short", u, f"Only {p['title_len']} chars.")

        # Meta description
        if not p["meta_desc"]:
            add("missing_meta_desc", u, "No meta description tag found.")
        else:
            if p["indexable"]:
                desc_map[p["meta_desc"].strip().lower()].append(u)
            if p["meta_desc_px"] > 960 or p["meta_desc_len"] > 165:
                add("meta_desc_too_long", u, f"{p['meta_desc_len']} chars (~{p['meta_desc_px']}px).")

        # Headings
        if p["h1_count"] == 0:
            add("missing_h1", u, "Page has no H1 heading.")
        elif p["h1_count"] > 1:
            add("multiple_h1", u, f"Found {p['h1_count']} H1 headings.")
        elif p["h1_first"] and p["indexable"]:
            h1_map[p["h1_first"].strip().lower()].append(u)

        if p["heading_skip"]:
            add("heading_skip", u, "Heading level skipped (e.g. H1 → H3 or H2 → H4).")

        # Canonicals
        if p["canonical_status"] == "missing" and p["indexable"]:
            add("missing_canonical", u, "No canonical link tag declared.")
        elif p["canonical_status"] == "multiple":
            add("multiple_canonicals", u, "Multiple canonical tags detected.")
        elif p["canonical_status"] == "cross_domain":
            add("canonical_cross_domain", u, f"Canonical points off-domain to {p['canonical']}.")

        # Images
        if p["img_missing_alt"] > 0:
            add(
                "images_missing_alt",
                u,
                f"{p['img_missing_alt']} of {p['img_total']} image(s) missing alt text.",
            )

        # Content & duplicates
        if p["indexable"] and p["word_count"] < 200:
            add("thin_content", u, f"Only {p['word_count']} body words detected.")

        if p["indexable"] and p["md5_hash"] and p["word_count"] >= 40:
            md5_map[p["md5_hash"]].append(u)

        # Internal graph rules
        if p["is_orphan"]:
            add("orphan_page", u, "0 internal inlinks detected from crawled pages.")
        if p["depth"] > 4:
            add("deep_crawl_depth", u, f"Requires {p['depth']} clicks from start URL.")

        # Structured data errors
        schema_errors = json.loads(p["schema_errors_json"] or "[]")
        if schema_errors:
            add("invalid_schema", u, "; ".join(schema_errors[:2]))

        # Hreflang reciprocity graph collection
        hfs = json.loads(p["hreflang_json"] or "[]")
        for hf in hfs:
            tgt = (hf.get("href") or "").split("#", 1)[0]
            if tgt:
                hreflang_out[u].add(tgt)

    # Duplicates rollups (titles, descriptions, H1s, exact MD5)
    for t_val, urls in title_map.items():
        if len(urls) > 1:
            for u in urls:
                add("duplicate_title", u, f"Shared with {len(urls) - 1} other page(s).")
    for _d_val, urls in desc_map.items():
        if len(urls) > 1:
            for u in urls:
                add("duplicate_meta_desc", u, f"Shared with {len(urls) - 1} other page(s).")
    for _h_val, urls in h1_map.items():
        if len(urls) > 1:
            for u in urls:
                add("duplicate_h1", u, f"Shared with {len(urls) - 1} other page(s).")
    for _md5, urls in md5_map.items():
        if len(urls) > 1:
            for u in urls:
                add("exact_duplicate_content", u, f"Identical content to {len(urls) - 1} other URL(s).")

    # Near-duplicate detection via SimHash (capped to indexable HTML pages)
    sim_candidates = [
        (p["normalized_url"], p["simhash"], p["md5_hash"])
        for p in pages
        if p["indexable"] and p["simhash"] and p["word_count"] >= 80
    ][:600]
    flagged_near: set[str] = set()
    for i in range(len(sim_candidates)):
        u1, h1, m1 = sim_candidates[i]
        for j in range(i + 1, len(sim_candidates)):
            u2, h2, m2 = sim_candidates[j]
            if m1 and m1 == m2:
                continue  # already exact duplicate
            dist = hamming_hex(h1, h2)
            if dist <= 6:
                if u1 not in flagged_near:
                    add("near_duplicate_content", u1, f"Similar to {u2} (Hamming {dist}/64).")
                    flagged_near.add(u1)
                if u2 not in flagged_near:
                    add("near_duplicate_content", u2, f"Similar to {u1} (Hamming {dist}/64).")
                    flagged_near.add(u2)

    # Hreflang reciprocity check (only for crawled target URLs)
    for src, targets in hreflang_out.items():
        for tgt in targets:
            if tgt == src or tgt not in status_by_url:
                continue
            if src not in hreflang_out.get(tgt, set()):
                add("hreflang_no_return", src, f"Missing return hreflang from {tgt}.")

    # Pages linking to broken internal URLs
    broken_sources: dict[str, set[str]] = defaultdict(set)
    for lnk in links:
        if lnk["is_internal"]:
            tgt_status = status_by_url.get(lnk["target_url"])
            if tgt_status is not None and tgt_status >= 400:
                broken_sources[lnk["source_url"]].add(f"{lnk['target_url']} ({tgt_status})")
    for src, bad_targets in broken_sources.items():
        sample = sorted(bad_targets)[:2]
        extra = f" +{len(bad_targets) - 2} more" if len(bad_targets) > 2 else ""
        add("broken_outbound_link", src, f"Links to {', '.join(sample)}{extra}.")

    counts = Counter(i["severity"] for i in issues)
    err_c = counts.get("error", 0)
    warn_c = counts.get("warning", 0)
    notice_c = counts.get("notice", 0)

    # Smooth exponential health score (0–100) so very broken sites still differentiate
    import math

    denom = max(1, len(pages))
    weighted_per_page = (err_c * 3.0 + warn_c * 1.1 + notice_c * 0.25) / denom
    score = round(100.0 * math.exp(-weighted_per_page / 10.0), 1)
    score = max(0.0, min(100.0, score))

    return issues, {"error": err_c, "warning": warn_c, "notice": notice_c}, score


def same_domain(url_a: str, url_b: str, follow_subdomains: bool = False) -> bool:
    ha = (urlparse(url_a).hostname or "").lower().removeprefix("www.")
    hb = (urlparse(url_b).hostname or "").lower().removeprefix("www.")
    if not ha or not hb:
        return False
    if ha == hb:
        return True
    if follow_subdomains:
        return ha.endswith("." + hb) or hb.endswith("." + ha)
    return False
