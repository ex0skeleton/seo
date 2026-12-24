import { useCallback, useEffect, useState } from "react";
import { Toaster, toast } from "sonner";
import { api, subscribeEvents } from "./lib/api";
import type {
  AppNotification,
  DoctorReport,
  ModelsStatus,
  NavRoute,
  Project,
  VaultStatus,
} from "./types";
import { Sidebar } from "./components/Sidebar";
import { Topbar } from "./components/Topbar";
import { CommandPalette } from "./components/CommandPalette";
import { OverviewPage } from "./pages/OverviewPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { CrawlerPage } from "./pages/CrawlerPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ModulePreviewPage } from "./pages/ModulePreviewPage";

export default function App() {
  const [route, setRoute] = useState<NavRoute>("overview");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [connected, setConnected] = useState(false);

  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(() =>
    localStorage.getItem("seowiz.activeProjectId")
  );
  const [doctor, setDoctor] = useState<DoctorReport | null>(null);
  const [settings, setSettings] = useState<Record<string, string>>({});
  const [vault, setVault] = useState<VaultStatus | null>(null);
  const [models, setModels] = useState<ModelsStatus | null>(null);
  const [notifications, setNotifications] = useState<AppNotification[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [crawlProgress, setCrawlProgress] = useState<Record<string, unknown> | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [projRes, docRes, setRes, vaultRes, modRes, notifRes] =
        await Promise.all([
          api.listProjects(),
          api.doctor(),
          api.getSettings(),
          api.getVault(),
          api.getModels(),
          api.getNotifications(),
        ]);
      setProjects(projRes.projects);
      setDoctor(docRes);
      setSettings(setRes.settings);
      setVault(vaultRes);
      setModels(modRes);
      setNotifications(notifRes.notifications);
      setUnreadCount(notifRes.unread_count);

      setActiveProjectId((curr) => {
        if (curr && projRes.projects.some((p) => p.id === curr)) return curr;
        return projRes.projects[0]?.id ?? null;
      });
    } catch {
      // Topbar displays Offline badge; avoid noisy toast spam on boot
    }
  }, []);

  useEffect(() => {
    refreshAll();
    const unsub = subscribeEvents(
      (event) => {
        if (event.type === "projects.changed") {
          refreshAll();
        } else if (event.type === "crawl.progress") {
          setCrawlProgress(event.data);
        } else if (event.type === "notification.created") {
          api.getNotifications().then((res) => {
            setNotifications(res.notifications);
            setUnreadCount(res.unread_count);
          });
        }
      },
      (isConnected) => {
        setConnected(isConnected);
      }
    );
    return unsub;
  }, [refreshAll]);

  useEffect(() => {
    if (activeProjectId) {
      localStorage.setItem("seowiz.activeProjectId", activeProjectId);
    } else {
      localStorage.removeItem("seowiz.activeProjectId");
    }
  }, [activeProjectId]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleMarkAllRead = async () => {
    try {
      await api.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
      setUnreadCount(0);
    } catch {
      toast.error("Could not update notifications.");
    }
  };

  const activeProject =
    projects.find((p) => p.id === activeProjectId) ?? null;

  return (
    <div className="seowiz-canvas flex h-screen w-screen overflow-hidden p-3 gap-3">
      <Toaster
        position="bottom-right"
        theme="dark"
        toastOptions={{
          style: {
            background: "rgba(24, 24, 29, 0.9)",
            backdropFilter: "blur(16px)",
            border: "1px solid rgba(255,255,255,0.12)",
            color: "#f4f4f6",
          },
        }}
      />

      <Sidebar
        active={route}
        onSelect={setRoute}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((v) => !v)}
        projectCount={projects.length}
      />

      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <Topbar
          connected={connected}
          projects={projects}
          activeProject={activeProject}
          onSelectProject={setActiveProjectId}
          onNavigate={setRoute}
          onOpenCommand={() => setCommandOpen(true)}
          notifications={notifications}
          unreadCount={unreadCount}
          onMarkAllRead={handleMarkAllRead}
        />

        <main className="flex-1 overflow-y-auto pr-1 pb-4">
          {route === "overview" && (
            <OverviewPage
              doctor={doctor}
              projects={projects}
              activeProject={activeProject}
              onNavigate={setRoute}
            />
          )}
          {route === "projects" && (
            <ProjectsPage
              projects={projects}
              activeProjectId={activeProjectId}
              onSelectProject={setActiveProjectId}
              onRefresh={refreshAll}
            />
          )}
          {route === "crawler" && (
            <CrawlerPage
              project={activeProject}
              liveProgress={crawlProgress}
              onNavigate={setRoute}
            />
          )}
          {route === "settings" && (
            <SettingsPage
              settings={settings}
              doctor={doctor}
              vault={vault}
              models={models}
              onRefreshAll={refreshAll}
            />
          )}
          {route !== "overview" &&
            route !== "projects" &&
            route !== "crawler" &&
            route !== "settings" && <ModulePreviewPage route={route} />}
        </main>
      </div>

      <CommandPalette
        open={commandOpen}
        onClose={() => setCommandOpen(false)}
        onSelect={setRoute}
      />
    </div>
  );
}
