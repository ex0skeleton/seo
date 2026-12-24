import { useEffect, useRef, useState } from "react";
import {
  Bell,
  CheckCheck,
  ChevronDown,
  FolderOpen,
  Plus,
  Search,
  Wifi,
  WifiOff,
} from "lucide-react";
import type { AppNotification, NavRoute, Project } from "../types";

interface TopbarProps {
  connected: boolean;
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (id: string) => void;
  onNavigate: (route: NavRoute) => void;
  onOpenCommand: () => void;
  notifications: AppNotification[];
  unreadCount: number;
  onMarkAllRead: () => void;
}

export function Topbar({
  connected,
  projects,
  activeProject,
  onSelectProject,
  onNavigate,
  onOpenCommand,
  notifications,
  unreadCount,
  onMarkAllRead,
}: TopbarProps) {
  const [projOpen, setProjOpen] = useState(false);
  const [bellOpen, setBellOpen] = useState(false);
  const projRef = useRef<HTMLDivElement>(null);
  const bellRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (projRef.current && !projRef.current.contains(e.target as Node)) {
        setProjOpen(false);
      }
      if (bellRef.current && !bellRef.current.contains(e.target as Node)) {
        setBellOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const levelDot: Record<string, string> = {
    success: "bg-emerald-400",
    error: "bg-rose-400",
    warn: "bg-amber-400",
    info: "bg-sky-400",
  };

  return (
    <header className="glass flex h-[58px] shrink-0 items-center justify-between gap-3 rounded-2xl px-4">
      <div className="flex items-center gap-2.5 min-w-0">
        {/* Project switcher */}
        <div className="relative" ref={projRef}>
          <button
            type="button"
            onClick={() => setProjOpen((v) => !v)}
            className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-[13px] font-medium text-white hover:bg-white/[0.08] cursor-pointer"
          >
            <FolderOpen className="h-3.5 w-3.5 text-zinc-400" />
            <span className="max-w-[180px] truncate">
              {activeProject ? activeProject.name : "No project selected"}
            </span>
            {activeProject && (
              <span className="hidden font-mono text-[11px] text-zinc-500 sm:inline">
                {activeProject.domain}
              </span>
            )}
            <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
          </button>

          {projOpen && (
            <div className="glass-strong absolute left-0 top-[calc(100%+8px)] z-40 w-[260px] rounded-xl p-1.5">
              <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-zinc-500">
                Projects
              </div>
              {projects.length === 0 ? (
                <div className="px-2.5 py-2 text-[12px] text-zinc-400">
                  No projects created yet.
                </div>
              ) : (
                <div className="max-h-56 overflow-y-auto space-y-0.5">
                  {projects.map((p) => (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => {
                        onSelectProject(p.id);
                        setProjOpen(false);
                      }}
                      className={`flex w-full flex-col items-start rounded-lg px-2.5 py-1.5 text-left transition cursor-pointer ${
                        activeProject?.id === p.id
                          ? "bg-white text-[#111114]"
                          : "text-zinc-200 hover:bg-white/[0.07]"
                      }`}
                    >
                      <span className="text-[12.5px] font-medium truncate w-full">
                        {p.name}
                      </span>
                      <span
                        className={`font-mono text-[11px] truncate w-full ${
                          activeProject?.id === p.id ? "text-zinc-600" : "text-zinc-500"
                        }`}
                      >
                        {p.domain}
                      </span>
                    </button>
                  ))}
                </div>
              )}
              <div className="mt-1 border-t border-white/10 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setProjOpen(false);
                    onNavigate("projects");
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-[12px] font-medium text-zinc-200 hover:bg-white/[0.08] cursor-pointer"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Manage / Create project</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Center Command trigger */}
      <button
        type="button"
        onClick={onOpenCommand}
        className="hidden md:flex items-center gap-2.5 rounded-xl border border-white/10 bg-black/25 px-3.5 py-1.5 text-[12.5px] text-zinc-400 hover:border-white/20 hover:text-zinc-200 transition w-[280px] cursor-pointer"
      >
        <Search className="h-3.5 w-3.5" />
        <span className="flex-1 text-left">Jump to page or action…</span>
        <kbd className="inline-flex items-center rounded-md border border-white/10 bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-zinc-300">
          Ctrl K
        </kbd>
      </button>

      {/* Right status & bell */}
      <div className="flex items-center gap-2">
        <div
          className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
            connected
              ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-300"
              : "border-rose-400/25 bg-rose-400/10 text-rose-300"
          }`}
          title={
            connected
              ? "Live SSE connection to local SEOWiz engine"
              : "Disconnected from local SEOWiz engine (127.0.0.1:8787)"
          }
        >
          {connected ? (
            <Wifi className="h-3 w-3" />
          ) : (
            <WifiOff className="h-3 w-3" />
          )}
          <span className="hidden sm:inline">
            {connected ? "Engine Online" : "Offline"}
          </span>
        </div>

        <div className="relative" ref={bellRef}>
          <button
            type="button"
            onClick={() => setBellOpen((v) => !v)}
            aria-label="Notifications"
            className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.04] text-zinc-300 hover:bg-white/[0.08] hover:text-white cursor-pointer"
          >
            <Bell className="h-4 w-4" />
            {unreadCount > 0 && (
              <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#ff6a00] px-1 text-[9px] font-bold text-white tabular-nums">
                {unreadCount > 9 ? "9+" : unreadCount}
              </span>
            )}
          </button>

          {bellOpen && (
            <div className="glass-strong absolute right-0 top-[calc(100%+8px)] z-40 w-[330px] rounded-2xl p-3">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-[12.5px] font-semibold text-white">
                  Activity & Alerts
                </span>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={onMarkAllRead}
                    className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] text-zinc-300 hover:bg-white/[0.08] hover:text-white cursor-pointer"
                  >
                    <CheckCheck className="h-3.5 w-3.5" />
                    Mark all read
                  </button>
                )}
              </div>
              {notifications.length === 0 ? (
                <p className="py-6 text-center text-[12px] text-zinc-500">
                  No notifications yet. Events from crawls, models, and settings appear here.
                </p>
              ) : (
                <div className="max-h-72 space-y-1.5 overflow-y-auto pr-0.5">
                  {notifications.map((n) => (
                    <div
                      key={n.id}
                      className={`rounded-xl border px-3 py-2 ${
                        n.read
                          ? "border-white/[0.05] bg-white/[0.02]"
                          : "border-white/15 bg-white/[0.06]"
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            levelDot[n.level] ?? "bg-zinc-400"
                          }`}
                        />
                        <span className="text-[12px] font-medium text-white">
                          {n.title}
                        </span>
                      </div>
                      <p className="mt-1 text-[11.5px] leading-relaxed text-zinc-400">
                        {n.message}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
