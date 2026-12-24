import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  FolderPlus,
  HardDrive,
  KeyRound,
  Settings,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { DoctorReport, NavRoute, Project } from "../types";
import { GlassCard } from "../components/GlassCard";

interface OverviewPageProps {
  doctor: DoctorReport | null;
  projects: Project[];
  activeProject: Project | null;
  onNavigate: (route: NavRoute) => void;
}

const ROADMAP = [
  { id: "M0", label: "Foundation & Shell", done: true, detail: "Engine, DB, Vault, Logo, Glass UI" },
  { id: "M1", label: "Technical Crawler", done: true, detail: "HTTP/2 spider, 30+ rules, diffs, XLSX" },
  { id: "M2", label: "JS / CWV / AI Readiness", done: false, detail: "Edge DOM diff, CrUX, AI bots, llms.txt" },
  { id: "M3", label: "Search Listening", done: false, detail: "AnswerThePublic wheel & PAA trees" },
  { id: "M4", label: "Local AI & Semantics", done: false, detail: "BGE-Small ONNX, intent, cannibalization" },
  { id: "M5", label: "CLI & Built-in MCP", done: false, detail: "Agent tools over stdio & localhost HTTP" },
  { id: "M6", label: "GSC, GA4 & Briefs", done: false, detail: "First-party clicks, decay, content briefs" },
  { id: "M7", label: "Logs & Paid Plug-ins", done: false, detail: "DuckDB bot verifier, OpenPageRank, DataForSEO" },
  { id: "M8", label: "Reports & Installer", done: false, detail: "White-label PDF & Tauri v2 .exe" },
];

export function OverviewPage({
  doctor,
  projects,
  activeProject,
  onNavigate,
}: OverviewPageProps) {
  const dataDrive = doctor?.drives.find((d) =>
    d.path.toUpperCase().startsWith("D")
  );

  return (
    <div className="space-y-5">
      {/* Hero Banner */}
      <GlassCard className="relative overflow-hidden p-6">
        <div className="pointer-events-none absolute -right-12 -top-12 h-56 w-56 rounded-full bg-[#ff6a00]/10 blur-3xl" />
        <div className="flex flex-col gap-6 md:flex-row md:items-center md:justify-between">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-3 py-1 text-[11px] font-medium text-zinc-200">
              <Sparkles className="h-3 w-3 text-[#ff6a00]" />
              <span>SEOWiz v{doctor?.version ?? "0.1.0"} · Milestone M1 Live</span>
            </div>
            <h1 className="text-[24px] font-semibold tracking-tight text-white">
              {activeProject
                ? `Workspace ready for ${activeProject.name}`
                : "Welcome to SEOWiz"}
            </h1>
            <p className="text-[13.5px] leading-relaxed text-zinc-400">
              Your local-first, privacy-respecting SEO intelligence suite. All state,
              analytics databases, and quantized English AI models live safely on{" "}
              <code className="rounded bg-white/[0.07] px-1.5 py-0.5 font-mono text-[12px] text-zinc-200">
                {doctor?.data_dir ?? "D:\\SEOWizData"}
              </code>
              .
            </p>
            <div className="flex flex-wrap gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => onNavigate("projects")}
                className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-[13px] font-semibold text-[#111114] shadow-lg transition hover:bg-zinc-200 cursor-pointer"
              >
                <FolderPlus className="h-4 w-4" />
                {projects.length === 0 ? "Create your first project" : "Manage projects"}
              </button>
              <button
                type="button"
                onClick={() => onNavigate("settings")}
                className="inline-flex items-center gap-2 rounded-xl border border-white/12 bg-white/[0.05] px-4 py-2 text-[13px] font-medium text-zinc-200 transition hover:bg-white/[0.1] hover:text-white cursor-pointer"
              >
                <Settings className="h-4 w-4" />
                System Doctor & API Keys
              </button>
            </div>
          </div>

          <div className="hidden lg:flex h-28 w-28 shrink-0 flex-col items-center justify-center rounded-2xl border border-white/10 bg-white/[0.03] p-3 gap-1">
            <img
              src="/brand/seowiz-mark-dark.png"
              alt="SEOWiz logo"
              className="h-16 w-16 object-contain"
              draggable={false}
            />
            <div className="text-[12px] font-semibold tracking-tight text-white">
              SEO<span className="text-[#ff6a00]">Wiz</span>
            </div>
          </div>
        </div>
      </GlassCard>

      {/* Live Hardware / Engine Stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <GlassCard className="p-4">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-[12px] font-medium">Projects</span>
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div className="mt-2 text-[26px] font-semibold tracking-tight text-white tabular-nums">
            {projects.length}
          </div>
          <p className="mt-1 text-[11.5px] text-zinc-500">
            {activeProject ? `Active: ${activeProject.domain}` : "No domain selected yet"}
          </p>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-[12px] font-medium">System Memory</span>
            <Cpu className="h-4 w-4" />
          </div>
          <div className="mt-2 text-[26px] font-semibold tracking-tight text-white tabular-nums">
            {doctor ? `${doctor.ram_available_gb} GB` : "—"}
          </div>
          <p className="mt-1 text-[11.5px] text-zinc-500">
            {doctor
              ? `free of ${doctor.ram_total_gb} GB · ${doctor.cpu_threads} threads`
              : "Connecting to engine…"}
          </p>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-[12px] font-medium">Data Drive (D:)</span>
            <HardDrive className="h-4 w-4" />
          </div>
          <div className="mt-2 text-[26px] font-semibold tracking-tight text-white tabular-nums">
            {dataDrive ? `${dataDrive.free_gb} GB` : "—"}
          </div>
          <p className="mt-1 text-[11.5px] text-zinc-500">
            {dataDrive ? `free of ${dataDrive.total_gb} GB` : "Scanning storage…"}
          </p>
        </GlassCard>

        <GlassCard className="p-4">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-[12px] font-medium">Vault Keys / AI Models</span>
            <KeyRound className="h-4 w-4" />
          </div>
          <div className="mt-2 text-[26px] font-semibold tracking-tight text-white tabular-nums">
            {doctor ? `${doctor.configured_keys} / ${doctor.installed_models}` : "—"}
          </div>
          <p className="mt-1 text-[11.5px] text-zinc-500">
            Optional API keys · local INT8 models
          </p>
        </GlassCard>
      </div>

      {/* Warnings / Suggestions from Doctor */}
      {doctor && doctor.warnings.length > 0 && (
        <GlassCard className="p-5">
          <h2 className="text-[13.5px] font-semibold text-white">
            Engine Recommendations
          </h2>
          <div className="mt-3 grid grid-cols-1 gap-2.5 md:grid-cols-2">
            {doctor.warnings.map((w, i) => (
              <div
                key={i}
                className={`rounded-xl border p-3 ${
                  w.level === "warn"
                    ? "border-amber-400/20 bg-amber-400/[0.06]"
                    : "border-sky-400/20 bg-sky-400/[0.05]"
                }`}
              >
                <div
                  className={`text-[12.5px] font-semibold ${
                    w.level === "warn" ? "text-amber-300" : "text-sky-300"
                  }`}
                >
                  {w.title}
                </div>
                <p className="mt-1 text-[12px] leading-relaxed text-zinc-300">
                  {w.message}
                </p>
              </div>
            ))}
          </div>
        </GlassCard>
      )}

      {/* Build Roadmap Status */}
      <GlassCard className="p-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-[14px] font-semibold text-white">
              SEOWiz Build Roadmap (M0 → M8)
            </h2>
            <p className="mt-0.5 text-[12px] text-zinc-400">
              Clean vertical milestones — zero fake data, every module ships tested.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("crawler")}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-1.5 text-[12px] font-semibold text-[#111114] hover:bg-zinc-200 cursor-pointer"
          >
            Open M1 Crawler
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {ROADMAP.map((m) => (
            <div
              key={m.id}
              className={`rounded-xl border p-3 transition ${
                m.done
                  ? "border-emerald-400/25 bg-emerald-400/[0.06]"
                  : "border-white/[0.07] bg-white/[0.025]"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold text-zinc-300">
                  {m.id}
                </span>
                {m.done ? (
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Live
                  </span>
                ) : (
                  <span className="text-[10.5px] text-zinc-500">Planned</span>
                )}
              </div>
              <div className="mt-1.5 text-[13px] font-medium text-white">
                {m.label}
              </div>
              <div className="mt-0.5 text-[11.5px] text-zinc-400">{m.detail}</div>
            </div>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}
