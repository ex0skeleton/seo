import {
  Activity,
  Bot,
  ChevronLeft,
  ChevronRight,
  FileText,
  FolderKanban,
  Globe,
  LayoutDashboard,
  Link2,
  Plug,
  Radar,
  Search,
  Settings,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import type { NavRoute } from "../types";
import { BrandLogo } from "./BrandLogo";

interface NavItem {
  id: NavRoute;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

const PRIMARY_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "projects", label: "Projects", icon: FolderKanban },
];

const SUITE_ITEMS: NavItem[] = [
  { id: "crawler", label: "Site Crawler", icon: Globe },
  { id: "ai-readiness", label: "AI Readiness", icon: Bot, badge: "M2" },
  { id: "keywords", label: "Search Listening", icon: Search, badge: "M3" },
  { id: "content", label: "Content & Briefs", icon: Sparkles, badge: "M4" },
  { id: "ranks", label: "Rank Monitor", icon: TrendingUp, badge: "M6" },
  { id: "backlinks", label: "Backlinks & Gaps", icon: Link2, badge: "M7" },
  { id: "logs", label: "Log Analyser", icon: Activity, badge: "M7" },
];

const SYSTEM_ITEMS: NavItem[] = [
  { id: "mcp", label: "CLI & MCP", icon: Plug, badge: "M5" },
  { id: "reports", label: "Reports", icon: FileText, badge: "M8" },
  { id: "settings", label: "Settings", icon: Settings },
];

interface SidebarProps {
  active: NavRoute;
  onSelect: (route: NavRoute) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  projectCount: number;
}

export function Sidebar({
  active,
  onSelect,
  collapsed,
  onToggleCollapse,
  projectCount,
}: SidebarProps) {
  const renderGroup = (title: string, items: NavItem[]) => (
    <div className="space-y-1">
      {!collapsed && (
        <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-zinc-500">
          {title}
        </div>
      )}
      {items.map((item) => {
        const Icon = item.icon;
        const isActive = active === item.id;
        const dynamicBadge =
          item.id === "projects" && projectCount > 0 ? String(projectCount) : item.badge;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelect(item.id)}
            title={collapsed ? item.label : undefined}
            className={`group flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-[13px] font-medium transition-all cursor-pointer ${
              isActive
                ? "bg-white text-[#111114] shadow-[0_6px_18px_rgba(255,255,255,0.14)]"
                : "text-zinc-300 hover:bg-white/[0.06] hover:text-white"
            } ${collapsed ? "justify-center px-0" : ""}`}
          >
            <Icon
              className={`h-4 w-4 shrink-0 ${
                isActive ? "text-[#111114]" : "text-zinc-400 group-hover:text-white"
              }`}
            />
            {!collapsed && (
              <>
                <span className="truncate">{item.label}</span>
                {dynamicBadge && (
                  <span
                    className={`ml-auto rounded-md px-1.5 py-0.5 text-[10px] font-mono tabular-nums ${
                      isActive
                        ? "bg-black/10 text-[#111114]"
                        : item.id === "projects"
                          ? "bg-white/10 text-white"
                          : "bg-white/[0.05] text-zinc-500"
                    }`}
                  >
                    {dynamicBadge}
                  </span>
                )}
              </>
            )}
          </button>
        );
      })}
    </div>
  );

  return (
    <aside
      className={`glass flex h-full shrink-0 flex-col rounded-2xl p-3 transition-[width] duration-200 ${
        collapsed ? "w-[68px]" : "w-[238px]"
      }`}
    >
      <div className={`flex items-center pb-4 pt-1 ${collapsed ? "justify-center" : "justify-between px-1"}`}>
        <BrandLogo collapsed={collapsed} />
        {!collapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Collapse sidebar"
            className="flex h-7 w-7 items-center justify-center rounded-lg text-zinc-400 hover:bg-white/[0.08] hover:text-white cursor-pointer"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
        )}
      </div>

      {collapsed && (
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label="Expand sidebar"
          className="mb-3 flex h-7 w-full items-center justify-center rounded-lg text-zinc-400 hover:bg-white/[0.08] hover:text-white cursor-pointer"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      )}

      <nav className="flex-1 space-y-5 overflow-y-auto pr-0.5">
        {renderGroup("Workspace", PRIMARY_ITEMS)}
        {renderGroup("SEO Suite", SUITE_ITEMS)}
        {renderGroup("System", SYSTEM_ITEMS)}
      </nav>

      {!collapsed && (
        <div className="glass-subtle mt-3 rounded-xl px-3 py-2.5">
          <div className="flex items-center gap-2 text-[11px] font-medium text-zinc-200">
            <Radar className="h-3.5 w-3.5 text-[#ff6a00]" />
            <span>M1 Live · Crawler Ready</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-zinc-500">
            Local-first engine · DuckDB audit store. Next up: M2 AI Readiness.
          </p>
        </div>
      )}
    </aside>
  );
}
