import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileCode2,
  GitCompareArrows,
  Info,
  Play,
  Plus,
  Search,
  Square,
  Trash2,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "../lib/api";
import type {
  CrawlDiffResponse,
  CrawlIssueSummary,
  CrawlRecord,
  CrawlUrlRow,
  CustomExtractor,
  NavRoute,
  Project,
  UrlDetailResponse,
} from "../types";
import { GlassCard } from "../components/GlassCard";
import { ConfirmModal } from "../components/ConfirmModal";

interface CrawlProgressPayload {
  crawl_id?: string;
  project_id?: string;
  status?: string;
  stage?: string;
  progress?: number;
  urls_crawled?: number;
  urls_discovered?: number;
  urls_failed?: number;
  urls_per_sec?: number;
  elapsed_sec?: number;
  current_url?: string;
  health_score?: number;
  error?: string;
}

interface CrawlerPageProps {
  project: Project | null;
  liveProgress: CrawlProgressPayload | null;
  onNavigate: (route: NavRoute) => void;
}

type TabId = "issues" | "urls" | "diff" | "export";

const RULE_LABELS: Record<string, string> = {
  http_5xx: "5xx Server Errors",
  http_4xx: "4xx Client Errors",
  redirect_loop: "Redirect Loops",
  redirect_chain: "Redirect Chains (2+ Hops)",
  redirect_temp: "Temporary Redirects (302/307)",
  fetch_error: "Fetch / TLS / Timeout Errors",
  missing_title: "Missing Title Tag",
  duplicate_title: "Duplicate Title Tags",
  title_too_long: "Title Too Long (>65 chars / 600px)",
  title_too_short: "Title Too Short (<25 chars)",
  missing_meta_desc: "Missing Meta Description",
  duplicate_meta_desc: "Duplicate Meta Descriptions",
  meta_desc_too_long: "Meta Description Too Long",
  missing_h1: "Missing H1 Heading",
  multiple_h1: "Multiple H1 Headings",
  duplicate_h1: "Duplicate H1 Headings",
  heading_skip: "Skipped Heading Hierarchy",
  missing_canonical: "Missing Canonical Tag",
  canonical_cross_domain: "Cross-Domain Canonical",
  multiple_canonicals: "Multiple Canonical Tags",
  noindex_in_sitemap: "Noindex URL in XML Sitemap",
  images_missing_alt: "Images Missing Alt Text",
  thin_content: "Thin Content (<200 words)",
  exact_duplicate_content: "Exact Duplicate Content (MD5)",
  near_duplicate_content: "Near-Duplicate Content (SimHash)",
  orphan_page: "Orphan Pages (0 Inlinks)",
  deep_crawl_depth: "Deep Crawl Depth (>4 Clicks)",
  invalid_schema: "Invalid JSON-LD Schema",
  hreflang_no_return: "Hreflang Missing Return Tag",
  insecure_http: "Insecure HTTP Page",
  slow_response: "Slow Response (>1,200 ms)",
  broken_outbound_link: "Links to Broken Internal URL",
};

function labelForRule(ruleId: string): string {
  return RULE_LABELS[ruleId] ?? ruleId.replace(/_/g, " ");
}

function statusPillClass(code: number): string {
  if (code >= 200 && code < 300) return "bg-emerald-400/15 text-emerald-300 border-emerald-400/20";
  if (code >= 300 && code < 400) return "bg-sky-400/15 text-sky-300 border-sky-400/20";
  if (code >= 400 && code < 500) return "bg-amber-400/15 text-amber-300 border-amber-400/25";
  return "bg-rose-400/15 text-rose-300 border-rose-400/25";
}

function severityPillClass(sev: string): string {
  if (sev === "error") return "bg-rose-400/15 text-rose-300 border-rose-400/25";
  if (sev === "warning") return "bg-amber-400/15 text-amber-300 border-amber-400/25";
  return "bg-sky-400/15 text-sky-300 border-sky-400/20";
}

function SeverityIcon({ sev }: { sev: string }) {
  if (sev === "error") return <AlertCircle className="h-3.5 w-3.5 text-rose-300" />;
  if (sev === "warning") return <AlertTriangle className="h-3.5 w-3.5 text-amber-300" />;
  return <Info className="h-3.5 w-3.5 text-sky-300" />;
}

export function CrawlerPage({
  project,
  liveProgress,
  onNavigate,
}: CrawlerPageProps) {
  const [crawls, setCrawls] = useState<CrawlRecord[]>([]);
  const [selectedCrawlId, setSelectedCrawlId] = useState<string | null>(null);
  const [tab, setTab] = useState<TabId>("issues");

  // Crawl form state
  const [mode, setMode] = useState<"spider" | "sitemap" | "list">("spider");
  const [startUrl, setStartUrl] = useState("");
  const [urlListText, setUrlListText] = useState("");
  const [maxUrls, setMaxUrls] = useState(200);
  const [concurrency, setConcurrency] = useState(6);
  const [respectRobots, setRespectRobots] = useState(true);
  const [followSubdomains, setFollowSubdomains] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [starting, setStarting] = useState(false);

  // Extractors state
  const [extractors, setExtractors] = useState<CustomExtractor[]>([]);
  const [extName, setExtName] = useState("");
  const [extKind, setExtKind] = useState<"css" | "regex">("css");
  const [extExpr, setExtExpr] = useState("");
  const [extAttr, setExtAttr] = useState("");

  // Crawl results state
  const [issues, setIssues] = useState<CrawlIssueSummary[]>([]);
  const [urlRows, setUrlRows] = useState<CrawlUrlRow[]>([]);
  const [urlTotal, setUrlTotal] = useState(0);
  const [urlSearch, setUrlSearch] = useState("");
  const [statusGroup, setStatusGroup] = useState("all");
  const [indexableFilter, setIndexableFilter] = useState("all");
  const [ruleFilter, setRuleFilter] = useState("");
  const [orphanOnly, setOrphanOnly] = useState(false);
  const [sortBy, setSortBy] = useState("inlinks_count");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [pageIdx, setPageIdx] = useState(0);
  const pageSize = 40;

  // URL Inspector drawer
  const [inspectDetail, setInspectDetail] = useState<UrlDetailResponse | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Diff state
  const [diffBaseId, setDiffBaseId] = useState("");
  const [diffCompareId, setDiffCompareId] = useState("");
  const [diffData, setDiffData] = useState<CrawlDiffResponse | null>(null);
  const [loadingDiff, setLoadingDiff] = useState(false);

  // Delete confirm
  const [deleteCrawlTarget, setDeleteCrawlTarget] = useState<CrawlRecord | null>(null);

  useEffect(() => {
    if (project) {
      setStartUrl(`https://${project.domain}`);
    }
  }, [project?.id, project?.domain]);

  const loadCrawls = useCallback(async () => {
    if (!project) return;
    try {
      const [cRes, eRes] = await Promise.all([
        api.listCrawls(project.id),
        api.listExtractors(project.id),
      ]);
      setCrawls(cRes.crawls);
      setExtractors(eRes.extractors);
      setSelectedCrawlId((curr) => {
        if (curr && cRes.crawls.some((c) => c.id === curr)) return curr;
        return cRes.crawls[0]?.id ?? null;
      });
      if (cRes.crawls.length >= 2) {
        setDiffCompareId((v) => v || cRes.crawls[0].id);
        setDiffBaseId((v) => v || cRes.crawls[1].id);
      }
    } catch {
      // handled cleanly by topbar offline state
    }
  }, [project]);

  useEffect(() => {
    loadCrawls();
  }, [loadCrawls]);

  // Refresh crawls when SSE signals a crawl finished or failed
  useEffect(() => {
    if (!liveProgress || !project) return;
    if (liveProgress.project_id !== project.id) return;
    if (
      liveProgress.status === "completed" ||
      liveProgress.status === "cancelled" ||
      liveProgress.status === "failed"
    ) {
      loadCrawls();
      if (liveProgress.crawl_id) setSelectedCrawlId(liveProgress.crawl_id);
    }
  }, [liveProgress?.status, liveProgress?.crawl_id, project, loadCrawls]);

  const loadIssuesAndUrls = useCallback(async () => {
    if (!project || !selectedCrawlId) return;
    try {
      const [iRes, uRes] = await Promise.all([
        api.getCrawlIssues(project.id, selectedCrawlId),
        api.getCrawlUrls(project.id, selectedCrawlId, {
          search: urlSearch,
          status_group: statusGroup,
          indexable: indexableFilter,
          rule_id: ruleFilter,
          orphan_only: orphanOnly,
          sort_by: sortBy,
          sort_dir: sortDir,
          limit: pageSize,
          offset: pageIdx * pageSize,
        }),
      ]);
      setIssues(iRes.issues);
      setUrlRows(uRes.items);
      setUrlTotal(uRes.total);
    } catch {
      // ignore during transitional running state
    }
  }, [
    project,
    selectedCrawlId,
    urlSearch,
    statusGroup,
    indexableFilter,
    ruleFilter,
    orphanOnly,
    sortBy,
    sortDir,
    pageIdx,
  ]);

  useEffect(() => {
    loadIssuesAndUrls();
  }, [loadIssuesAndUrls]);

  const activeCrawl = useMemo(
    () => crawls.find((c) => c.id === selectedCrawlId) ?? null,
    [crawls, selectedCrawlId]
  );

  const runningProgress =
    liveProgress &&
    project &&
    liveProgress.project_id === project.id &&
    liveProgress.status === "running"
      ? liveProgress
      : null;

  const handleStartCrawl = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!project) return;
    const trimmed = startUrl.trim();
    if (!trimmed) {
      toast.error("Enter a start URL to crawl.");
      return;
    }
    const list =
      mode === "list"
        ? urlListText
            .split(/\r?\n/)
            .map((s) => s.trim())
            .filter(Boolean)
        : [];
    if (mode === "list" && list.length === 0) {
      toast.error("Paste at least one URL for List mode.");
      return;
    }

    setStarting(true);
    try {
      const created = await api.startCrawl(project.id, {
        start_url: trimmed,
        mode,
        url_list: list,
        max_urls: Number(maxUrls) || 200,
        concurrency: Number(concurrency) || 6,
        respect_robots: respectRobots,
        follow_subdomains: followSubdomains,
      });
      setSelectedCrawlId(created.id);
      toast.info("Crawl started", {
        description: `Auditing ${created.start_url} (max ${created.max_urls} URLs).`,
      });
      await loadCrawls();
    } catch (err) {
      toast.error("Could not start crawl", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      setStarting(false);
    }
  };

  const handleCancelCrawl = async (crawlId: string) => {
    if (!project) return;
    try {
      await api.cancelCrawl(project.id, crawlId);
      toast.info("Stopping crawl after current batch…");
    } catch {
      toast.error("Could not cancel crawl.");
    }
  };

  const handleDeleteCrawl = async () => {
    if (!project || !deleteCrawlTarget) return;
    try {
      await api.deleteCrawl(project.id, deleteCrawlTarget.id);
      toast.success("Crawl snapshot deleted.");
      setDeleteCrawlTarget(null);
      setInspectDetail(null);
      await loadCrawls();
    } catch (err) {
      toast.error("Delete failed", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    }
  };

  const handleInspectUrl = async (url: string) => {
    if (!project || !selectedCrawlId) return;
    setLoadingDetail(true);
    try {
      const detail = await api.getUrlDetail(project.id, selectedCrawlId, url);
      setInspectDetail(detail);
    } catch {
      toast.error("Could not load URL details.");
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleAddExtractor = async () => {
    if (!project || !extName.trim() || !extExpr.trim()) {
      toast.error("Provide a name and CSS selector or regex.");
      return;
    }
    try {
      await api.createExtractor(project.id, {
        name: extName,
        kind: extKind,
        expression: extExpr,
        attribute: extAttr,
      });
      setExtName("");
      setExtExpr("");
      setExtAttr("");
      toast.success("Custom extractor added", {
        description: "It will run automatically on your next crawl.",
      });
      await loadCrawls();
    } catch (err) {
      toast.error("Could not add extractor", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    }
  };

  const handleRunDiff = async () => {
    if (!project || !diffBaseId || !diffCompareId || diffBaseId === diffCompareId) {
      toast.error("Choose two different crawl snapshots to compare.");
      return;
    }
    setLoadingDiff(true);
    try {
      const res = await api.diffCrawls(project.id, diffBaseId, diffCompareId);
      setDiffData(res);
    } catch (err) {
      toast.error("Diff failed", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      setLoadingDiff(false);
    }
  };

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortDir("desc");
    }
    setPageIdx(0);
  };

  if (!project) {
    return (
      <GlassCard className="p-8 text-center max-w-xl">
        <h1 className="text-[19px] font-semibold text-white">
          Select or create a project first
        </h1>
        <p className="mt-2 text-[13px] text-zinc-400">
          Each website stores its crawl history and DuckDB link graph inside its own
          isolated project workspace.
        </p>
        <button
          type="button"
          onClick={() => onNavigate("projects")}
          className="mt-5 rounded-xl bg-white px-4 py-2 text-[13px] font-semibold text-[#111114] hover:bg-zinc-200 cursor-pointer"
        >
          Go to Projects
        </button>
      </GlassCard>
    );
  }

  const totalPages = Math.max(1, Math.ceil(urlTotal / pageSize));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-white">
            Site Crawler
          </h1>
          <p className="mt-0.5 text-[13px] text-zinc-400">
            Async HTTP/2 technical auditor · 30+ SEO rules · DuckDB link graph &amp; PageRank for{" "}
            <span className="font-mono text-zinc-200">{project.domain}</span>
          </p>
        </div>

        {crawls.length > 0 && (
          <div className="flex items-center gap-2">
            <select
              value={selectedCrawlId ?? ""}
              onChange={(e) => {
                setSelectedCrawlId(e.target.value);
                setRuleFilter("");
                setPageIdx(0);
              }}
              className="glass-input rounded-xl px-3 py-1.5 font-mono text-[12px]"
            >
              {crawls.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.created_at.slice(0, 16).replace("T", " ")} · {c.urls_crawled} URLs · Score {c.health_score}
                </option>
              ))}
            </select>
            {activeCrawl && (
              <button
                type="button"
                onClick={() => setDeleteCrawlTarget(activeCrawl)}
                title="Delete selected crawl"
                className="flex h-8.5 w-8.5 items-center justify-center rounded-xl border border-white/10 bg-white/[0.04] text-zinc-400 hover:bg-rose-500/15 hover:text-rose-300 cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        )}
      </div>

      {/* Crawl Launch Card */}
      <GlassCard className="p-4">
        <form onSubmit={handleStartCrawl} className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            {(["spider", "sitemap", "list"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`rounded-lg px-3 py-1 text-[12px] font-medium capitalize transition cursor-pointer ${
                  mode === m
                    ? "bg-white text-[#111114]"
                    : "bg-white/[0.05] text-zinc-300 hover:bg-white/[0.1]"
                }`}
              >
                {m === "list" ? "URL List" : m}
              </button>
            ))}
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className="ml-auto inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-2.5 py-1 text-[11.5px] text-zinc-300 hover:bg-white/[0.06] cursor-pointer"
            >
              <FileCode2 className="h-3.5 w-3.5" />
              {showAdvanced ? "Hide Options & Extractors" : "Options & Custom Extractors"}
              {extractors.length > 0 && (
                <span className="rounded bg-[#ff6a00]/20 px-1 text-[10px] text-[#ff8f40]">
                  {extractors.length}
                </span>
              )}
            </button>
          </div>

          <div className="grid grid-cols-1 gap-2.5 md:grid-cols-12">
            <input
              value={startUrl}
              onChange={(e) => setStartUrl(e.target.value)}
              placeholder="https://example.com"
              className="glass-input rounded-xl px-3.5 py-2 font-mono text-[13px] md:col-span-6"
            />
            <label className="flex items-center gap-2 rounded-xl border border-white/10 bg-black/25 px-3 py-1.5 text-[12px] text-zinc-400 md:col-span-2">
              <span className="shrink-0">Max</span>
              <input
                type="number"
                min={1}
                max={25000}
                value={maxUrls}
                onChange={(e) => setMaxUrls(Number(e.target.value))}
                className="w-full bg-transparent text-right font-mono text-white focus:outline-none tabular-nums"
              />
            </label>
            <label className="flex items-center gap-2 rounded-xl border border-white/10 bg-black/25 px-3 py-1.5 text-[12px] text-zinc-400 md:col-span-2">
              <span className="shrink-0">Threads</span>
              <input
                type="number"
                min={1}
                max={32}
                value={concurrency}
                onChange={(e) => setConcurrency(Number(e.target.value))}
                className="w-full bg-transparent text-right font-mono text-white focus:outline-none tabular-nums"
              />
            </label>
            <button
              type="submit"
              disabled={starting || Boolean(runningProgress)}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-4 py-2 text-[13px] font-semibold text-[#111114] transition hover:bg-zinc-200 disabled:opacity-50 md:col-span-2 cursor-pointer"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              {starting ? "Starting…" : "Start Crawl"}
            </button>
          </div>

          {mode === "list" && (
            <textarea
              rows={3}
              value={urlListText}
              onChange={(e) => setUrlListText(e.target.value)}
              placeholder={"https://example.com/\nhttps://example.com/about\nhttps://example.com/pricing"}
              className="glass-input w-full rounded-xl px-3.5 py-2 font-mono text-[12px]"
            />
          )}

          {showAdvanced && (
            <div className="rounded-xl border border-white/[0.08] bg-black/25 p-3.5 space-y-3">
              <div className="flex flex-wrap gap-5 text-[12.5px] text-zinc-300">
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={respectRobots}
                    onChange={(e) => setRespectRobots(e.target.checked)}
                    className="accent-white"
                  />
                  Respect <code className="font-mono text-zinc-200">robots.txt</code>
                </label>
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={followSubdomains}
                    onChange={(e) => setFollowSubdomains(e.target.checked)}
                    className="accent-white"
                  />
                  Follow subdomains
                </label>
              </div>

              <div className="border-t border-white/[0.07] pt-3">
                <div className="text-[11.5px] font-semibold text-zinc-300">
                  Custom Extractors (CSS Selector or Regex)
                </div>
                <div className="mt-2 grid grid-cols-1 gap-2 md:grid-cols-12">
                  <input
                    value={extName}
                    onChange={(e) => setExtName(e.target.value)}
                    placeholder="Name (e.g. Price)"
                    className="glass-input rounded-lg px-2.5 py-1.5 text-[12px] md:col-span-3"
                  />
                  <select
                    value={extKind}
                    onChange={(e) => setExtKind(e.target.value as "css" | "regex")}
                    className="glass-input rounded-lg px-2.5 py-1.5 text-[12px] md:col-span-2"
                  >
                    <option value="css">CSS</option>
                    <option value="regex">Regex</option>
                  </select>
                  <input
                    value={extExpr}
                    onChange={(e) => setExtExpr(e.target.value)}
                    placeholder={extKind === "css" ? ".product-price" : "price[\"']?:\\s*([0-9.]+)"}
                    className="glass-input rounded-lg px-2.5 py-1.5 font-mono text-[12px] md:col-span-4"
                  />
                  <input
                    value={extAttr}
                    onChange={(e) => setExtAttr(e.target.value)}
                    placeholder="Attr (opt)"
                    className="glass-input rounded-lg px-2.5 py-1.5 font-mono text-[12px] md:col-span-2"
                  />
                  <button
                    type="button"
                    onClick={handleAddExtractor}
                    className="inline-flex items-center justify-center rounded-lg bg-white/15 px-2.5 py-1.5 text-[12px] font-medium text-white hover:bg-white/25 md:col-span-1 cursor-pointer"
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>
                {extractors.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {extractors.map((ex) => (
                      <span
                        key={ex.id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.05] px-2.5 py-1 font-mono text-[11px] text-zinc-200"
                      >
                        <strong>{ex.name}</strong>
                        <span className="text-zinc-500">
                          ({ex.kind}: {ex.expression})
                        </span>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.deleteExtractor(project.id, ex.id);
                            loadCrawls();
                          }}
                          className="text-zinc-500 hover:text-rose-300 cursor-pointer"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </form>
      </GlassCard>

      {/* Live Crawl Progress Bar */}
      {runningProgress && (
        <GlassCard className="p-4 border-[#ff6a00]/30 bg-[#ff6a00]/[0.04]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-[13px] font-medium text-white">
              <span className="h-2 w-2 rounded-full bg-[#ff6a00] animate-pulse" />
              <span>{runningProgress.stage ?? "Crawling"}…</span>
              <span className="font-mono text-[12px] text-zinc-300 tabular-nums">
                {runningProgress.urls_crawled ?? 0} / {runningProgress.urls_discovered ?? 0} discovered ·{" "}
                {runningProgress.urls_per_sec ?? 0} req/s · {runningProgress.elapsed_sec ?? 0}s
              </span>
            </div>
            {runningProgress.crawl_id && (
              <button
                type="button"
                onClick={() => handleCancelCrawl(runningProgress.crawl_id!)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/30 bg-rose-500/15 px-3 py-1 text-[12px] font-medium text-rose-200 hover:bg-rose-500/25 cursor-pointer"
              >
                <Square className="h-3 w-3 fill-current" />
                Stop
              </button>
            )}
          </div>
          <div className="mt-2.5 h-2 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#ff6a00] to-white transition-all duration-300"
              style={{ width: `${Math.max(4, runningProgress.progress ?? 0)}%` }}
            />
          </div>
          {runningProgress.current_url && (
            <div className="mt-1.5 truncate font-mono text-[11px] text-zinc-400">
              {runningProgress.current_url}
            </div>
          )}
        </GlassCard>
      )}

      {/* Results View */}
      {activeCrawl ? (
        <>
          {/* KPI Scorecard */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <GlassCard className="p-3.5">
              <div className="text-[11px] font-medium text-zinc-400">Health Score</div>
              <div
                className={`mt-1 text-[24px] font-semibold tabular-nums ${
                  activeCrawl.health_score >= 85
                    ? "text-emerald-300"
                    : activeCrawl.health_score >= 60
                      ? "text-amber-300"
                      : "text-rose-300"
                }`}
              >
                {activeCrawl.health_score}
              </div>
              <div className="text-[10.5px] text-zinc-500">out of 100</div>
            </GlassCard>
            <GlassCard className="p-3.5">
              <div className="text-[11px] font-medium text-zinc-400">URLs Crawled</div>
              <div className="mt-1 text-[24px] font-semibold text-white tabular-nums">
                {activeCrawl.urls_crawled}
              </div>
              <div className="text-[10.5px] text-zinc-500">{activeCrawl.duration_sec}s total</div>
            </GlassCard>
            <GlassCard className="p-3.5">
              <div className="text-[11px] font-medium text-zinc-400">Indexable</div>
              <div className="mt-1 text-[24px] font-semibold text-emerald-300 tabular-nums">
                {activeCrawl.summary?.indexable_count ?? 0}
              </div>
              <div className="text-[10.5px] text-zinc-500">
                {activeCrawl.summary?.non_indexable_count ?? 0} non-indexable
              </div>
            </GlassCard>
            <GlassCard className="p-3.5">
              <div className="text-[11px] font-medium text-zinc-400">Errors</div>
              <div className="mt-1 text-[24px] font-semibold text-rose-300 tabular-nums">
                {activeCrawl.error_count}
              </div>
              <div className="text-[10.5px] text-zinc-500">fix first</div>
            </GlassCard>
            <GlassCard className="p-3.5">
              <div className="text-[11px] font-medium text-zinc-400">Warnings</div>
              <div className="mt-1 text-[24px] font-semibold text-amber-300 tabular-nums">
                {activeCrawl.warning_count}
              </div>
              <div className="text-[10.5px] text-zinc-500">high impact</div>
            </GlassCard>
            <GlassCard className="p-3.5">
              <div className="text-[11px] font-medium text-zinc-400">Orphans</div>
              <div className="mt-1 text-[24px] font-semibold text-sky-300 tabular-nums">
                {activeCrawl.summary?.orphan_count ?? 0}
              </div>
              <div className="text-[10.5px] text-zinc-500">
                {activeCrawl.summary?.redirect_count ?? 0} redirects
              </div>
            </GlassCard>
          </div>

          {/* Sub-tabs */}
          <div className="glass inline-flex flex-wrap gap-1 rounded-2xl p-1.5">
            {([
              ["issues", `Issues (${issues.reduce((s, i) => s + i.count, 0)})`],
              ["urls", `URLs (${activeCrawl.urls_crawled})`],
              ["diff", "Crawl Diff"],
              ["export", "Export"],
            ] as const).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`rounded-xl px-3.5 py-1.5 text-[12.5px] font-medium transition cursor-pointer ${
                  tab === id
                    ? "bg-white text-[#111114]"
                    : "text-zinc-300 hover:bg-white/[0.06] hover:text-white"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* ISSUES TAB */}
          {tab === "issues" && (
            <div className="space-y-2.5">
              {issues.length === 0 ? (
                <GlassCard className="p-8 text-center text-[13px] text-zinc-400">
                  No technical issues detected on this crawl snapshot.
                </GlassCard>
              ) : (
                issues.map((iss) => (
                  <GlassCard
                    key={iss.rule_id}
                    className="p-4 flex flex-col gap-2 md:flex-row md:items-center md:justify-between"
                  >
                    <div className="space-y-1 max-w-3xl">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10.5px] font-semibold uppercase ${severityPillClass(
                            iss.severity
                          )}`}
                        >
                          <SeverityIcon sev={iss.severity} />
                          {iss.severity}
                        </span>
                        <span className="text-[11px] font-medium text-zinc-500">
                          {iss.category}
                        </span>
                        <h3 className="text-[13.5px] font-semibold text-white">
                          {labelForRule(iss.rule_id)}
                        </h3>
                      </div>
                      <p className="text-[12px] text-zinc-400">
                        <strong className="text-zinc-300">Why it matters:</strong>{" "}
                        {iss.why_it_matters}
                      </p>
                      <p className="text-[12px] text-zinc-300">
                        <strong className="text-white">Fix:</strong>{" "}
                        {iss.recommendation}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setRuleFilter(iss.rule_id);
                        setPageIdx(0);
                        setTab("urls");
                      }}
                      className="shrink-0 whitespace-nowrap rounded-xl border border-white/12 bg-white/[0.06] px-3.5 py-2 font-mono text-[12px] font-semibold text-white hover:bg-white/[0.12] tabular-nums cursor-pointer"
                    >
                      {iss.count} URL{iss.count === 1 ? "" : "s"} →
                    </button>
                  </GlassCard>
                ))
              )}
            </div>
          )}

          {/* URLS TAB */}
          {tab === "urls" && (
            <GlassCard className="p-4 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative flex-1 min-w-[200px]">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
                  <input
                    value={urlSearch}
                    onChange={(e) => {
                      setUrlSearch(e.target.value);
                      setPageIdx(0);
                    }}
                    placeholder="Filter URL, title, or H1…"
                    className="glass-input w-full rounded-xl py-1.5 pl-9 pr-3 text-[12.5px]"
                  />
                </div>
                <select
                  value={statusGroup}
                  onChange={(e) => {
                    setStatusGroup(e.target.value);
                    setPageIdx(0);
                  }}
                  className="glass-input rounded-xl px-3 py-1.5 text-[12px]"
                >
                  <option value="all">All Statuses</option>
                  <option value="2xx">2xx OK</option>
                  <option value="3xx">3xx Redirect</option>
                  <option value="4xx">4xx Broken</option>
                  <option value="5xx">5xx Server</option>
                  <option value="error">Errors (0/4xx/5xx)</option>
                </select>
                <select
                  value={indexableFilter}
                  onChange={(e) => {
                    setIndexableFilter(e.target.value);
                    setPageIdx(0);
                  }}
                  className="glass-input rounded-xl px-3 py-1.5 text-[12px]"
                >
                  <option value="all">All Indexability</option>
                  <option value="yes">Indexable</option>
                  <option value="no">Non-indexable</option>
                </select>
                <label className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-black/25 px-3 py-1.5 text-[12px] text-zinc-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={orphanOnly}
                    onChange={(e) => {
                      setOrphanOnly(e.target.checked);
                      setPageIdx(0);
                    }}
                    className="accent-white"
                  />
                  Orphans
                </label>
                {ruleFilter && (
                  <button
                    type="button"
                    onClick={() => {
                      setRuleFilter("");
                      setPageIdx(0);
                    }}
                    className="inline-flex items-center gap-1 rounded-xl bg-[#ff6a00]/15 px-2.5 py-1.5 text-[11.5px] font-medium text-[#ff964d] cursor-pointer"
                  >
                    Rule: {labelForRule(ruleFilter)}
                    <X className="h-3 w-3" />
                  </button>
                )}
              </div>

              <div className="overflow-x-auto rounded-xl border border-white/[0.08]">
                <table className="w-full text-left text-[12px]">
                  <thead className="bg-black/35 text-[11px] uppercase tracking-wide text-zinc-400">
                    <tr>
                      <th className="px-3 py-2.5">
                        <button type="button" onClick={() => toggleSort("normalized_url")} className="inline-flex items-center gap-1 cursor-pointer">
                          URL <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-2.5 py-2.5">
                        <button type="button" onClick={() => toggleSort("status_code")} className="inline-flex items-center gap-1 cursor-pointer">
                          Code <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-2.5 py-2.5">Title</th>
                      <th className="px-2.5 py-2.5 text-right">
                        <button type="button" onClick={() => toggleSort("word_count")} className="inline-flex items-center gap-1 cursor-pointer">
                          Words <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-2.5 py-2.5 text-right">
                        <button type="button" onClick={() => toggleSort("depth")} className="inline-flex items-center gap-1 cursor-pointer">
                          Depth <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-2.5 py-2.5 text-right">
                        <button type="button" onClick={() => toggleSort("inlinks_count")} className="inline-flex items-center gap-1 cursor-pointer">
                          Inlinks <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-2.5 py-2.5 text-right">
                        <button type="button" onClick={() => toggleSort("internal_pagerank")} className="inline-flex items-center gap-1 cursor-pointer">
                          LinkRank <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-2.5 py-2.5 text-right">
                        <button type="button" onClick={() => toggleSort("response_time_ms")} className="inline-flex items-center gap-1 cursor-pointer">
                          ms <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.05]">
                    {urlRows.length === 0 ? (
                      <tr>
                        <td colSpan={8} className="px-4 py-10 text-center text-zinc-500">
                          No URLs match the current filters.
                        </td>
                      </tr>
                    ) : (
                      urlRows.map((row) => (
                        <tr
                          key={row.normalized_url}
                          onClick={() => handleInspectUrl(row.normalized_url)}
                          className="cursor-pointer transition hover:bg-white/[0.06]"
                        >
                          <td className="max-w-[290px] truncate px-3 py-2 font-mono text-[11.5px] text-white">
                            {row.normalized_url}
                          </td>
                          <td className="px-2.5 py-2">
                            <span
                              className={`inline-block rounded-md border px-1.5 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums ${statusPillClass(
                                row.status_code
                              )}`}
                            >
                              {row.status_code || "ERR"}
                            </span>
                          </td>
                          <td className="max-w-[240px] truncate px-2.5 py-2 text-zinc-300">
                            {row.title || <span className="text-zinc-600">—</span>}
                          </td>
                          <td className="px-2.5 py-2 text-right font-mono text-zinc-300 tabular-nums">
                            {row.word_count}
                          </td>
                          <td className="px-2.5 py-2 text-right font-mono text-zinc-400 tabular-nums">
                            {row.depth < 0 ? "—" : row.depth}
                          </td>
                          <td className="px-2.5 py-2 text-right font-mono text-zinc-300 tabular-nums">
                            {row.inlinks_count}
                          </td>
                          <td className="px-2.5 py-2 text-right font-mono text-zinc-300 tabular-nums">
                            {row.internal_pagerank.toFixed(1)}
                          </td>
                          <td className="px-2.5 py-2 text-right font-mono text-zinc-400 tabular-nums">
                            {row.response_time_ms}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              <div className="flex items-center justify-between text-[12px] text-zinc-400">
                <span className="tabular-nums">
                  Showing {urlTotal === 0 ? 0 : pageIdx * pageSize + 1}–
                  {Math.min(urlTotal, (pageIdx + 1) * pageSize)} of {urlTotal} URLs
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={pageIdx === 0}
                    onClick={() => setPageIdx((p) => Math.max(0, p - 1))}
                    className="rounded-lg border border-white/10 p-1.5 hover:bg-white/[0.08] disabled:opacity-35 cursor-pointer"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                  </button>
                  <span className="px-2 font-mono tabular-nums">
                    {pageIdx + 1} / {totalPages}
                  </span>
                  <button
                    type="button"
                    disabled={pageIdx + 1 >= totalPages}
                    onClick={() => setPageIdx((p) => Math.min(totalPages - 1, p + 1))}
                    className="rounded-lg border border-white/10 p-1.5 hover:bg-white/[0.08] disabled:opacity-35 cursor-pointer"
                  >
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            </GlassCard>
          )}

          {/* DIFF TAB */}
          {tab === "diff" && (
            <GlassCard className="p-5 space-y-4">
              {crawls.length < 2 ? (
                <div className="py-8 text-center text-[13px] text-zinc-400">
                  Run at least 2 crawls for this project to compare added/removed URLs,
                  status changes, and fixed vs. newly introduced issues.
                </div>
              ) : (
                <>
                  <div className="flex flex-wrap items-end gap-3">
                    <label className="space-y-1">
                      <span className="text-[11.5px] text-zinc-400">Base (Older)</span>
                      <select
                        value={diffBaseId}
                        onChange={(e) => setDiffBaseId(e.target.value)}
                        className="glass-input block rounded-xl px-3 py-1.5 font-mono text-[12px]"
                      >
                        {crawls.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.created_at.slice(0, 16).replace("T", " ")} ({c.urls_crawled} URLs)
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="space-y-1">
                      <span className="text-[11.5px] text-zinc-400">Compare (Newer)</span>
                      <select
                        value={diffCompareId}
                        onChange={(e) => setDiffCompareId(e.target.value)}
                        className="glass-input block rounded-xl px-3 py-1.5 font-mono text-[12px]"
                      >
                        {crawls.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.created_at.slice(0, 16).replace("T", " ")} ({c.urls_crawled} URLs)
                          </option>
                        ))}
                      </select>
                    </label>
                    <button
                      type="button"
                      onClick={handleRunDiff}
                      disabled={loadingDiff}
                      className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-[12.5px] font-semibold text-[#111114] hover:bg-zinc-200 cursor-pointer"
                    >
                      <GitCompareArrows className="h-4 w-4" />
                      {loadingDiff ? "Comparing…" : "Compare Crawls"}
                    </button>
                  </div>

                  {diffData && (
                    <div className="space-y-4">
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                        <div className="glass-subtle rounded-xl p-3">
                          <div className="text-[11px] text-zinc-400">Added URLs</div>
                          <div className="mt-1 text-[20px] font-semibold text-emerald-300 tabular-nums">
                            +{diffData.added_count}
                          </div>
                        </div>
                        <div className="glass-subtle rounded-xl p-3">
                          <div className="text-[11px] text-zinc-400">Removed URLs</div>
                          <div className="mt-1 text-[20px] font-semibold text-rose-300 tabular-nums">
                            -{diffData.removed_count}
                          </div>
                        </div>
                        <div className="glass-subtle rounded-xl p-3">
                          <div className="text-[11px] text-zinc-400">Status Changes</div>
                          <div className="mt-1 text-[20px] font-semibold text-sky-300 tabular-nums">
                            {diffData.status_changes_count}
                          </div>
                        </div>
                        <div className="glass-subtle rounded-xl p-3">
                          <div className="text-[11px] text-zinc-400">New Issues</div>
                          <div className="mt-1 text-[20px] font-semibold text-amber-300 tabular-nums">
                            {diffData.new_issues_count}
                          </div>
                        </div>
                        <div className="glass-subtle rounded-xl p-3">
                          <div className="text-[11px] text-zinc-400">Fixed Issues</div>
                          <div className="mt-1 text-[20px] font-semibold text-emerald-300 tabular-nums">
                            {diffData.fixed_issues_count}
                          </div>
                        </div>
                      </div>

                      {diffData.status_changes.length > 0 && (
                        <div>
                          <h3 className="text-[12.5px] font-semibold text-white mb-2">
                            HTTP Status Changes
                          </h3>
                          <div className="divide-y divide-white/[0.06] rounded-xl border border-white/[0.08] bg-black/20">
                            {diffData.status_changes.map((sc) => (
                              <div key={sc.url} className="flex items-center justify-between gap-2 px-3 py-2 text-[12px]">
                                <span className="truncate font-mono text-zinc-200">{sc.url}</span>
                                <span className="shrink-0 font-mono tabular-nums text-zinc-300">
                                  {sc.from} → <strong>{sc.to}</strong>
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </>
              )}
            </GlassCard>
          )}

          {/* EXPORT TAB */}
          {tab === "export" && (
            <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3">
              {([
                ["xlsx", "Excel Workbook (.xlsx)", "Multi-sheet audit: Summary, URLs, Issues, Redirects & Links."],
                ["csv", "CSV Spreadsheet (.csv)", "Flat UTF-8 table of every crawled URL and metric."],
                ["json", "Raw JSON (.json)", "Full structured crawl metadata, URLs, and issues for scripts."],
              ] as const).map(([fmt, title, desc]) => (
                <GlassCard key={fmt} className="p-5 flex flex-col justify-between gap-4">
                  <div>
                    <h3 className="text-[14px] font-semibold text-white">{title}</h3>
                    <p className="mt-1 text-[12px] text-zinc-400">{desc}</p>
                  </div>
                  <a
                    href={api.exportCrawlUrl(project.id, activeCrawl.id, fmt)}
                    download
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-3.5 py-2 text-[12.5px] font-semibold text-[#111114] hover:bg-zinc-200"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download {fmt.toUpperCase()}
                  </a>
                </GlassCard>
              ))}
            </div>
          )}
        </>
      ) : (
        <GlassCard className="p-10 text-center">
          <h3 className="text-[15px] font-semibold text-white">
            No crawls yet for {project.name}
          </h3>
          <p className="mt-1.5 text-[13px] text-zinc-400">
            Click <strong>Start Crawl</strong> above to run your first polite HTTP/2
            technical SEO audit and store results inside DuckDB on D:.
          </p>
        </GlassCard>
      )}

      {/* URL Inspector Drawer */}
      {(inspectDetail || loadingDetail) && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/55 backdrop-blur-sm"
          onClick={() => setInspectDetail(null)}
        >
          <div
            className="glass-strong h-full w-full max-w-[560px] overflow-y-auto p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            {loadingDetail && !inspectDetail ? (
              <div className="py-12 text-center text-[13px] text-zinc-400">
                Loading URL details…
              </div>
            ) : (
              inspectDetail && (
                <>
                  <div className="flex items-start justify-between gap-3 border-b border-white/10 pb-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-md border px-1.5 py-0.5 font-mono text-[10.5px] font-semibold ${statusPillClass(
                            inspectDetail.page.status_code
                          )}`}
                        >
                          {inspectDetail.page.status_code || "ERR"}
                        </span>
                        <span className="text-[11px] font-medium text-zinc-300">
                          {inspectDetail.page.indexability_reason}
                        </span>
                      </div>
                      <h2 className="mt-1.5 break-all font-mono text-[12.5px] font-semibold text-white">
                        {inspectDetail.page.normalized_url}
                      </h2>
                    </div>
                    <div className="flex items-center gap-1">
                      <a
                        href={inspectDetail.page.normalized_url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/10 hover:text-white"
                      >
                        <ExternalLink className="h-4 w-4" />
                      </a>
                      <button
                        type="button"
                        onClick={() => setInspectDetail(null)}
                        className="rounded-lg p-1.5 text-zinc-400 hover:bg-white/10 hover:text-white cursor-pointer"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  </div>

                  {/* Key metadata */}
                  <div className="grid grid-cols-2 gap-2.5 text-[12px]">
                    <div className="glass-subtle rounded-xl p-2.5">
                      <div className="text-[10.5px] text-zinc-500">Title ({inspectDetail.page.title_len} ch · ~{inspectDetail.page.title_px}px)</div>
                      <div className="mt-0.5 text-zinc-200">{inspectDetail.page.title || "Missing"}</div>
                    </div>
                    <div className="glass-subtle rounded-xl p-2.5">
                      <div className="text-[10.5px] text-zinc-500">H1 ({inspectDetail.page.h1_count})</div>
                      <div className="mt-0.5 text-zinc-200">{inspectDetail.page.h1_first || "Missing"}</div>
                    </div>
                    <div className="glass-subtle rounded-xl p-2.5 col-span-2">
                      <div className="text-[10.5px] text-zinc-500">Meta Description ({inspectDetail.page.meta_desc_len} ch)</div>
                      <div className="mt-0.5 text-zinc-200">{inspectDetail.page.meta_desc || "Missing"}</div>
                    </div>
                    <div className="glass-subtle rounded-xl p-2.5 col-span-2">
                      <div className="text-[10.5px] text-zinc-500">Canonical ({inspectDetail.page.canonical_status})</div>
                      <div className="mt-0.5 break-all font-mono text-[11px] text-zinc-200">
                        {inspectDetail.page.canonical || "None"}
                      </div>
                    </div>
                  </div>

                  {/* Issues on this URL */}
                  <div>
                    <h3 className="text-[12.5px] font-semibold text-white mb-2">
                      Issues ({inspectDetail.issues.length})
                    </h3>
                    {inspectDetail.issues.length === 0 ? (
                      <p className="text-[12px] text-emerald-300">No issues flagged on this URL.</p>
                    ) : (
                      <div className="space-y-2">
                        {inspectDetail.issues.map((i, idx) => (
                          <div key={idx} className="glass-subtle rounded-xl p-3 space-y-1">
                            <div className="flex items-center gap-2">
                              <SeverityIcon sev={i.severity} />
                              <span className="text-[12px] font-semibold text-white">
                                {labelForRule(i.rule_id)}
                              </span>
                            </div>
                            <p className="text-[11.5px] text-zinc-400">{i.detail}</p>
                            <p className="text-[11.5px] text-zinc-200">
                              <strong>Fix:</strong> {i.recommendation}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Redirect Chain */}
                  {inspectDetail.page.redirect_chain.length > 0 && (
                    <div>
                      <h3 className="text-[12.5px] font-semibold text-white mb-1.5">
                        Redirect Chain
                      </h3>
                      <div className="space-y-1 rounded-xl border border-white/[0.08] bg-black/25 p-2.5 font-mono text-[11px]">
                        {inspectDetail.page.redirect_chain.map((hop, idx) => (
                          <div key={idx} className="break-all text-zinc-300">
                            <span className="text-sky-300">{hop.status}</span> {hop.url} →{" "}
                            <span className="text-white">{hop.location}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Schema / Hreflang / Custom */}
                  {(inspectDetail.page.schema_types.length > 0 ||
                    inspectDetail.page.hreflang.length > 0 ||
                    Object.keys(inspectDetail.page.custom).length > 0) && (
                    <div className="space-y-2">
                      {inspectDetail.page.schema_types.length > 0 && (
                        <div className="glass-subtle rounded-xl p-2.5 text-[11.5px]">
                          <strong className="text-white">Schema Types:</strong>{" "}
                          <span className="font-mono text-zinc-300">
                            {inspectDetail.page.schema_types.join(", ")}
                          </span>
                        </div>
                      )}
                      {inspectDetail.page.hreflang.length > 0 && (
                        <div className="glass-subtle rounded-xl p-2.5 text-[11.5px]">
                          <strong className="text-white">Hreflang Tags:</strong>{" "}
                          <span className="font-mono text-zinc-300">
                            {inspectDetail.page.hreflang.map((h) => h.lang).join(", ")}
                          </span>
                        </div>
                      )}
                      {Object.keys(inspectDetail.page.custom).length > 0 && (
                        <div className="glass-subtle rounded-xl p-2.5 text-[11.5px] space-y-1">
                          <strong className="text-white">Custom Extractions:</strong>
                          {Object.entries(inspectDetail.page.custom).map(([k, v]) => (
                            <div key={k} className="font-mono text-zinc-300">
                              {k}: <span className="text-white">{v || "(empty)"}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Inlinks & Outlinks */}
                  <div>
                    <h3 className="text-[12.5px] font-semibold text-white mb-1.5">
                      Internal Inlinks ({inspectDetail.page.inlinks_count})
                    </h3>
                    <div className="max-h-40 overflow-y-auto space-y-1 rounded-xl border border-white/[0.08] bg-black/25 p-2 font-mono text-[11px]">
                      {inspectDetail.inlinks.length === 0 ? (
                        <div className="text-zinc-500">None recorded.</div>
                      ) : (
                        inspectDetail.inlinks.map((il, idx) => (
                          <div key={idx} className="truncate text-zinc-300">
                            {il.source_url}{" "}
                            {il.anchor_text && (
                              <span className="text-zinc-500">“{il.anchor_text}”</span>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </>
              )
            )}
          </div>
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteCrawlTarget)}
        title="Delete crawl snapshot?"
        message="This permanently removes this crawl's URLs, links, and issues from DuckDB."
        confirmLabel="Delete Crawl"
        onConfirm={handleDeleteCrawl}
        onCancel={() => setDeleteCrawlTarget(null)}
      />
    </div>
  );
}
