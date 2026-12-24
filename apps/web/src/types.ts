export type NavRoute =
  | "overview"
  | "projects"
  | "crawler"
  | "ai-readiness"
  | "keywords"
  | "content"
  | "ranks"
  | "backlinks"
  | "logs"
  | "mcp"
  | "reports"
  | "settings";

export interface Project {
  id: string;
  name: string;
  domain: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface DoctorCheck {
  id: string;
  label: string;
  status: "ok" | "warn" | "info" | "error";
  detail: string;
}

export interface DoctorWarning {
  level: "warn" | "info" | "error";
  title: string;
  message: string;
}

export interface DriveInfo {
  path: string;
  total_gb: number;
  used_gb: number;
  free_gb: number;
}

export interface DoctorReport {
  version: string;
  os: string;
  cpu_cores: number;
  cpu_threads: number;
  ram_total_gb: number;
  ram_available_gb: number;
  data_dir: string;
  db_path: string;
  drives: DriveInfo[];
  runtimes: {
    python: string;
    node: string | null;
    git: string | null;
    ollama: string | null;
  };
  browser: {
    found: boolean;
    name: string | null;
    path: string | null;
  };
  checks: DoctorCheck[];
  warnings: DoctorWarning[];
  configured_keys: number;
  installed_models: number;
}

export interface ProviderStatus {
  id: string;
  label: string;
  category: string;
  env_hint: string;
  free_tier: boolean;
  description: string;
  configured: boolean;
  masked_preview: string | null;
}

export interface VaultStatus {
  vault_backend: string;
  providers: ProviderStatus[];
}

export interface AIModelSpec {
  id: string;
  name: string;
  hf_repo: string;
  task: string;
  tier: string;
  runtime: string;
  approx_size_mb: number;
  ram_budget_mb: number;
  languages: string;
  default_selected: boolean;
  description: string;
  milestone: string;
  installed: boolean;
  size_bytes: number;
  local_path: string | null;
}

export interface ModelsStatus {
  models_dir: string;
  models: AIModelSpec[];
}

export interface AppNotification {
  id: string;
  level: "success" | "info" | "warn" | "error";
  title: string;
  message: string;
  read: boolean;
  meta: Record<string, unknown>;
  created_at: string;
}

export interface JobItem {
  id: string;
  project_id: string | null;
  kind: string;
  title: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  stage: string;
  message: string;
  error: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface EngineEvent {
  type: string;
  data: Record<string, unknown>;
  ts?: string;
}

export interface CrawlRecord {
  id: string;
  project_id: string;
  start_url: string;
  mode: "spider" | "sitemap" | "list";
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  max_urls: number;
  concurrency: number;
  respect_robots: boolean;
  follow_subdomains: boolean;
  user_agent: string;
  urls_discovered: number;
  urls_crawled: number;
  urls_failed: number;
  error_count: number;
  warning_count: number;
  notice_count: number;
  health_score: number;
  duration_sec: number;
  summary: {
    indexable_count?: number;
    non_indexable_count?: number;
    orphan_count?: number;
    redirect_count?: number;
    sitemap_urls_found?: number;
    links_collected?: number;
  };
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface CrawlIssueSummary {
  rule_id: string;
  severity: "error" | "warning" | "notice";
  category: string;
  count: number;
  why_it_matters: string;
  recommendation: string;
  sample_detail: string;
}

export interface CrawlUrlRow {
  crawl_id: string;
  url: string;
  normalized_url: string;
  final_url: string;
  status_code: number;
  redirect_hops: number;
  has_redirect_loop: boolean;
  content_type: string;
  response_time_ms: number;
  byte_size: number;
  title: string;
  title_len: number;
  title_px: number;
  meta_desc: string;
  meta_desc_len: number;
  h1_first: string;
  h1_count: number;
  word_count: number;
  canonical: string;
  canonical_status: string;
  meta_robots: string;
  x_robots_tag: string;
  indexable: boolean;
  indexability_reason: string;
  img_total: number;
  img_missing_alt: number;
  internal_outlinks: number;
  external_outlinks: number;
  inlinks_count: number;
  internal_pagerank: number;
  depth: number;
  in_sitemap: boolean;
  is_orphan: boolean;
  md5_hash: string;
  simhash: string;
  error_text: string;
}

export interface UrlDetailResponse {
  page: CrawlUrlRow & {
    redirect_chain: { url: string; status: number; location: string }[];
    hreflang: { lang: string; href: string }[];
    schema_types: string[];
    schema_errors: string[];
    custom: Record<string, string>;
  };
  inlinks: { source_url: string; anchor_text: string; is_nofollow: boolean }[];
  outlinks: { target_url: string; anchor_text: string; is_internal: boolean; is_nofollow: boolean }[];
  issues: {
    rule_id: string;
    severity: "error" | "warning" | "notice";
    category: string;
    detail: string;
    why_it_matters: string;
    recommendation: string;
  }[];
}

export interface CrawlDiffResponse {
  base_crawl_id: string;
  compare_crawl_id: string;
  added_count: number;
  removed_count: number;
  status_changes_count: number;
  title_changes_count: number;
  indexability_changes_count: number;
  new_issues_count: number;
  fixed_issues_count: number;
  added_urls: string[];
  removed_urls: string[];
  status_changes: { url: string; from: number; to: number }[];
  title_changes: { url: string; from: string; to: string }[];
  indexability_changes: { url: string; from: boolean; to: boolean }[];
  new_issues: { rule_id: string; url: string; severity: string }[];
  fixed_issues: { rule_id: string; url: string; severity: string }[];
}

export interface CustomExtractor {
  id: string;
  project_id: string;
  name: string;
  kind: "css" | "regex";
  expression: string;
  attribute: string;
  created_at: string;
}
