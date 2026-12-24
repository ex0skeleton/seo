import type {
  AppNotification,
  CrawlDiffResponse,
  CrawlIssueSummary,
  CrawlRecord,
  CrawlUrlRow,
  CustomExtractor,
  DoctorReport,
  EngineEvent,
  JobItem,
  ModelsStatus,
  Project,
  UrlDetailResponse,
  VaultStatus,
} from "../types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      // keep fallback detail
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<{ status: string; version: string }>("/api/health"),
  doctor: () => request<DoctorReport>("/api/doctor"),
  listProjects: () => request<{ projects: Project[] }>("/api/projects"),
  createProject: (body: { name: string; domain: string; notes?: string }) =>
    request<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateProject: (
    id: string,
    body: { name?: string; domain?: string; notes?: string }
  ) =>
    request<Project>(`/api/projects/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteProject: (id: string) =>
    request<{ deleted: boolean; id: string }>(
      `/api/projects/${encodeURIComponent(id)}`,
      { method: "DELETE" }
    ),
  getSettings: () => request<{ settings: Record<string, string> }>("/api/settings"),
  updateSettings: (values: Record<string, string>) =>
    request<{ settings: Record<string, string> }>("/api/settings", {
      method: "PUT",
      body: JSON.stringify({ values }),
    }),
  getVault: () => request<VaultStatus>("/api/vault"),
  saveSecret: (providerId: string, value: string) =>
    request<VaultStatus>(`/api/vault/${encodeURIComponent(providerId)}`, {
      method: "PUT",
      body: JSON.stringify({ value }),
    }),
  deleteSecret: (providerId: string) =>
    request<VaultStatus>(`/api/vault/${encodeURIComponent(providerId)}`, {
      method: "DELETE",
    }),
  getModels: () => request<ModelsStatus>("/api/models"),
  getJobs: () => request<{ jobs: JobItem[] }>("/api/jobs"),
  getNotifications: () =>
    request<{ notifications: AppNotification[]; unread_count: number }>(
      "/api/notifications"
    ),
  markAllNotificationsRead: () =>
    request<{ ok: boolean }>("/api/notifications/read-all", { method: "POST" }),
  // M1 Crawler
  listCrawls: (projectId: string) =>
    request<{ crawls: CrawlRecord[] }>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls`
    ),
  startCrawl: (
    projectId: string,
    body: {
      start_url: string;
      mode: "spider" | "sitemap" | "list";
      url_list?: string[];
      max_urls: number;
      concurrency: number;
      respect_robots: boolean;
      follow_subdomains: boolean;
    }
  ) =>
    request<CrawlRecord>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls`,
      { method: "POST", body: JSON.stringify(body) }
    ),
  cancelCrawl: (projectId: string, crawlId: string) =>
    request<{ cancelled: boolean }>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls/${encodeURIComponent(crawlId)}/cancel`,
      { method: "POST" }
    ),
  deleteCrawl: (projectId: string, crawlId: string) =>
    request<{ deleted: boolean }>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls/${encodeURIComponent(crawlId)}`,
      { method: "DELETE" }
    ),
  getCrawlIssues: (projectId: string, crawlId: string) =>
    request<{ issues: CrawlIssueSummary[] }>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls/${encodeURIComponent(crawlId)}/issues`
    ),
  getCrawlUrls: (
    projectId: string,
    crawlId: string,
    params: {
      search?: string;
      status_group?: string;
      indexable?: string;
      rule_id?: string;
      orphan_only?: boolean;
      sort_by?: string;
      sort_dir?: string;
      limit?: number;
      offset?: number;
    }
  ) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status_group) qs.set("status_group", params.status_group);
    if (params.indexable) qs.set("indexable", params.indexable);
    if (params.rule_id) qs.set("rule_id", params.rule_id);
    if (params.orphan_only) qs.set("orphan_only", "true");
    if (params.sort_by) qs.set("sort_by", params.sort_by);
    if (params.sort_dir) qs.set("sort_dir", params.sort_dir);
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.offset !== undefined) qs.set("offset", String(params.offset));
    return request<{ total: number; limit: number; offset: number; items: CrawlUrlRow[] }>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls/${encodeURIComponent(crawlId)}/urls?${qs.toString()}`
    );
  },
  getUrlDetail: (projectId: string, crawlId: string, url: string) =>
    request<UrlDetailResponse>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls/${encodeURIComponent(crawlId)}/url-detail?url=${encodeURIComponent(url)}`
    ),
  diffCrawls: (projectId: string, baseId: string, compareId: string) =>
    request<CrawlDiffResponse>(
      `/api/projects/${encodeURIComponent(projectId)}/crawls-diff?base_id=${encodeURIComponent(baseId)}&compare_id=${encodeURIComponent(compareId)}`
    ),
  exportCrawlUrl: (projectId: string, crawlId: string, fmt: "csv" | "json" | "xlsx") =>
    `/api/projects/${encodeURIComponent(projectId)}/crawls/${encodeURIComponent(crawlId)}/export?fmt=${fmt}`,
  listExtractors: (projectId: string) =>
    request<{ extractors: CustomExtractor[] }>(
      `/api/projects/${encodeURIComponent(projectId)}/extractors`
    ),
  createExtractor: (
    projectId: string,
    body: { name: string; kind: "css" | "regex"; expression: string; attribute?: string }
  ) =>
    request<CustomExtractor>(
      `/api/projects/${encodeURIComponent(projectId)}/extractors`,
      { method: "POST", body: JSON.stringify(body) }
    ),
  deleteExtractor: (projectId: string, extractorId: string) =>
    request<{ deleted: boolean }>(
      `/api/projects/${encodeURIComponent(projectId)}/extractors/${encodeURIComponent(extractorId)}`,
      { method: "DELETE" }
    ),
};

export function subscribeEvents(
  onEvent: (event: EngineEvent) => void,
  onStatus: (connected: boolean) => void
): () => void {
  const source = new EventSource("/api/events");

  source.onopen = () => onStatus(true);
  source.onerror = () => onStatus(false);
  source.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data) as EngineEvent;
      onEvent(parsed);
    } catch {
      // ignore malformed keepalive payloads
    }
  };

  return () => source.close();
}
