import {
  Activity,
  Bot,
  FileText,
  Globe,
  Link2,
  Plug,
  Search,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import type { NavRoute } from "../types";
import { GlassCard } from "../components/GlassCard";

interface Spec {
  milestone: string;
  title: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
  highlights: string[];
  freeLabel: string;
}

const SPECS: Partial<Record<NavRoute, Spec>> = {
  crawler: {
    milestone: "M1",
    title: "Technical SEO Site Crawler",
    subtitle: "Screaming Frog–style async HTTP/2 spider with actionable audit rules and crawl diffs.",
    icon: Globe,
    highlights: [
      "Recursive crawl, sitemap mode, URL list mode & polite auto-throttling",
      "Status codes, redirect chains/loops, canonicals, robots, hreflang reciprocity",
      "Missing/duplicate titles, H1–H6, meta descriptions, image alt & JSON-LD schema",
      "Orphan detection, internal PageRank, MD5/SimHash duplicates & CSV/XLSX export",
    ],
    freeLabel: "100% Free & Local",
  },
  "ai-readiness": {
    milestone: "M2",
    title: "AI Search, JS Rendering & GEO Readiness",
    subtitle: "Inspect how Googlebot and AI crawlers actually see your site.",
    icon: Bot,
    highlights: [
      "Optional Playwright JS rendering reusing system Edge/Chrome (zero duplicate browser)",
      "Raw HTML vs. rendered DOM diffing to catch client-side SEO blind spots",
      "AI Bot robots.txt matrix (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot)",
      "llms.txt validator/generator + real-user CrUX & PageSpeed field metrics",
    ],
    freeLabel: "Free (CrUX/PSI optional key)",
  },
  keywords: {
    milestone: "M3",
    title: "Search Listening & Question Explorer",
    subtitle: "AnswerThePublic-style autocomplete wheels & AlsoAsked question trees.",
    icon: Search,
    highlights: [
      "Live autocomplete matrix across Google, Bing, YouTube, Amazon & TikTok",
      "Questions, prepositions, comparisons & alphabetical modifiers",
      "Interactive radial Search Wheel + categorized tables + CSV export",
      "New-suggestion diff alerts & optional DataForSEO volume/CPC enrichment",
    ],
    freeLabel: "Core Free · Volume via API",
  },
  content: {
    milestone: "M4",
    title: "Content Intelligence & Local AI",
    subtitle: "Offline English-first ONNX INT8 models for semantic clustering & briefs.",
    icon: Sparkles,
    highlights: [
      "BGE Small EN v1.5 (33 MB) semantic cannibalization & outlier detection",
      "Vector-matched internal link suggestions across crawled pages",
      "DeBERTa zero-shot search intent tagging & RoBERTa sentiment scoring",
      "Optional lazy-loaded Qwen 2.5 GGUF or Cloud BYOK brief generation",
    ],
    freeLabel: "100% Offline Tier 1 AI",
  },
  mcp: {
    milestone: "M5",
    title: "Built-in CLI & MCP Server",
    subtitle: "Connect Antigravity, Claude Desktop, Cursor, or terminal scripts to SEOWiz.",
    icon: Plug,
    highlights: [
      "Full Typer CLI (`seowiz crawl`, `audit`, `keywords`, `logs`, `ai-check`)",
      "Built-in FastMCP server over stdio and localhost HTTP (:8787/mcp)",
      "One-click config snippet generator + bearer token + read-only guardrails",
    ],
    freeLabel: "100% Built-in",
  },
  ranks: {
    milestone: "M6",
    title: "Rank Monitor & GSC/GA4 Insights",
    subtitle: "Blend verified first-party Search Console clicks with optional SERP tracking.",
    icon: TrendingUp,
    highlights: [
      "Google Search Console & GA4 OAuth stored in Windows Credential Manager",
      "Real CTR, impressions & content-decay alerts overlaid on crawled URLs",
      "Optional daily multi-country/mobile rank tracking via DataForSEO/Serper",
    ],
    freeLabel: "GSC/GA4 Free · Daily SERP API",
  },
  backlinks: {
    milestone: "M7",
    title: "Backlinks & Competitor Gaps",
    subtitle: "Free authority checks plus pluggable live backlink intelligence.",
    icon: Link2,
    highlights: [
      "OpenPageRank free authority scoring & competitor sitemap comparison",
      "Pluggable DataForSEO Backlinks API for referring domains, anchors & link gaps",
      "Aggressive SQLite caching so paid API lookups are never billed twice",
    ],
    freeLabel: "Free Authority · Live API Optional",
  },
  logs: {
    milestone: "M7",
    title: "Server Log File Analyser",
    subtitle: "Fast DuckDB streaming parser for Nginx, Apache, and Cloudflare logs.",
    icon: Activity,
    highlights: [
      "Reverse-DNS & ASN verification of genuine vs. spoofed Googlebot & AI bots",
      "Crawl-budget waste, hit-to-index ratios & bot-seen status codes",
      "Macro groupings for All Search Bots vs. All AI Crawlers",
    ],
    freeLabel: "100% Free & Local",
  },
  reports: {
    milestone: "M8",
    title: "White-Label Reports & Installer",
    subtitle: "Executive audit exports using the light-mode SEOWiz logo variant.",
    icon: FileText,
    highlights: [
      "Branded HTML & PDF audit reports with orange+black light logo",
      "Scheduled local audits with toast/alert notifications",
      "Tauri v2 Windows .exe installer + optional Docker team-server config",
    ],
    freeLabel: "100% Built-in",
  },
};

export function ModulePreviewPage({ route }: { route: NavRoute }) {
  const spec = SPECS[route];
  if (!spec) return null;
  const Icon = spec.icon;

  return (
    <div className="space-y-5">
      <GlassCard className="p-6 max-w-3xl">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.06] text-white">
            <Icon className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-[#ff6a00]/15 px-2 py-0.5 font-mono text-[10.5px] font-semibold text-[#ff8f40]">
                Milestone {spec.milestone}
              </span>
              <span className="rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10.5px] font-medium text-zinc-300">
                {spec.freeLabel}
              </span>
            </div>
            <h1 className="mt-1 text-[21px] font-semibold tracking-tight text-white">
              {spec.title}
            </h1>
          </div>
        </div>

        <p className="mt-4 text-[13.5px] leading-relaxed text-zinc-400">
          {spec.subtitle}
        </p>

        <div className="mt-5 rounded-xl border border-white/[0.08] bg-black/20 p-4">
          <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-zinc-400">
            Planned Capabilities
          </div>
          <ul className="mt-3 space-y-2.5">
            {spec.highlights.map((h) => (
              <li
                key={h}
                className="flex items-start gap-2.5 text-[13px] text-zinc-200"
              >
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#ff6a00]" />
                <span>{h}</span>
              </li>
            ))}
          </ul>
        </div>

        <p className="mt-4 text-[12px] text-zinc-500">
          This module is scheduled cleanly in our M0 → M8 roadmap and intentionally
          displays zero mock or fabricated data.
        </p>
      </GlassCard>
    </div>
  );
}
