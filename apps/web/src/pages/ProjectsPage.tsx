import { useState } from "react";
import { Check, FolderKanban, Globe, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "../lib/api";
import type { Project } from "../types";
import { GlassCard } from "../components/GlassCard";
import { ConfirmModal } from "../components/ConfirmModal";

interface ProjectsPageProps {
  projects: Project[];
  activeProjectId: string | null;
  onSelectProject: (id: string) => void;
  onRefresh: () => Promise<void>;
}

export function ProjectsPage({
  projects,
  activeProjectId,
  onSelectProject,
  onRefresh,
}: ProjectsPageProps) {
  const [name, setName] = useState("");
  const [domain, setDomain] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !domain.trim()) {
      toast.error("Please enter both a project name and a domain.");
      return;
    }
    setSaving(true);
    try {
      const created = await api.createProject({ name, domain, notes });
      setName("");
      setDomain("");
      setNotes("");
      await onRefresh();
      onSelectProject(created.id);
      toast.success(`Project "${created.name}" created`, {
        description: `Ready to audit ${created.domain}.`,
      });
    } catch (err) {
      toast.error("Could not create project", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      setSaving(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteProject(deleteTarget.id);
      toast.success(`Deleted "${deleteTarget.name}"`, {
        description: "Local project metadata and analytics DB were cleaned up.",
      });
      setDeleteTarget(null);
      await onRefresh();
    } catch (err) {
      toast.error("Delete failed", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold tracking-tight text-white">
          Projects
        </h1>
        <p className="mt-1 text-[13px] text-zinc-400">
          Each website gets its own isolated DuckDB analytics database inside{" "}
          <code className="font-mono text-[12px] text-zinc-300">
            D:\SEOWizData\analytics
          </code>
          .
        </p>
      </div>

      {/* Create Form */}
      <GlassCard className="p-5">
        <h2 className="text-[13.5px] font-semibold text-white">Add Website</h2>
        <form
          onSubmit={handleCreate}
          className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-12"
        >
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Project name (e.g. Build Best)"
            className="glass-input rounded-xl px-3.5 py-2 text-[13px] md:col-span-4"
          />
          <input
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            placeholder="Domain (e.g. example.com)"
            className="glass-input rounded-xl px-3.5 py-2 font-mono text-[13px] md:col-span-4"
          />
          <input
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Optional notes"
            className="glass-input rounded-xl px-3.5 py-2 text-[13px] md:col-span-2"
          />
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-4 py-2 text-[13px] font-semibold text-[#111114] transition hover:bg-zinc-200 disabled:opacity-50 md:col-span-2 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            {saving ? "Adding…" : "Add Project"}
          </button>
        </form>
      </GlassCard>

      {/* Project List */}
      {projects.length === 0 ? (
        <GlassCard className="flex flex-col items-center justify-center px-6 py-14 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-white/[0.05] text-zinc-300">
            <FolderKanban className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-[15px] font-semibold text-white">
            No projects yet
          </h3>
          <p className="mt-1 max-w-md text-[13px] text-zinc-400">
            Add your first website above to prepare your workspace for crawling,
            AI-readiness checks, keyword research, and Search Console sync.
          </p>
        </GlassCard>
      ) : (
        <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => {
            const isActive = p.id === activeProjectId;
            return (
              <GlassCard
                key={p.id}
                className={`p-4 transition ${
                  isActive ? "border-white/30 bg-white/[0.06]" : ""
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="truncate text-[14.5px] font-semibold text-white">
                      {p.name}
                    </h3>
                    <div className="mt-1 flex items-center gap-1.5 font-mono text-[12px] text-zinc-400">
                      <Globe className="h-3.5 w-3.5 shrink-0 text-[#ff6a00]" />
                      <span className="truncate">{p.domain}</span>
                    </div>
                  </div>
                  {isActive && (
                    <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-white px-2.5 py-0.5 text-[10.5px] font-semibold text-[#111114]">
                      <Check className="h-3 w-3" /> Active
                    </span>
                  )}
                </div>

                {p.notes && (
                  <p className="mt-2.5 line-clamp-2 text-[12px] text-zinc-400">
                    {p.notes}
                  </p>
                )}

                <div className="mt-4 flex items-center justify-between border-t border-white/[0.07] pt-3">
                  <button
                    type="button"
                    onClick={() => {
                      onSelectProject(p.id);
                      toast.info(`Switched active project to ${p.name}`);
                    }}
                    className="rounded-lg bg-white/[0.07] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-white/[0.14] cursor-pointer"
                  >
                    {isActive ? "Selected" : "Set Active"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(p)}
                    aria-label={`Delete ${p.name}`}
                    className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[12px] text-zinc-400 hover:bg-rose-500/15 hover:text-rose-300 cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </div>
              </GlassCard>
            );
          })}
        </div>
      )}

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete project?"
        message={
          deleteTarget
            ? `This removes "${deleteTarget.name}" (${deleteTarget.domain}) and deletes its local analytics database from D:\\SEOWizData. This cannot be undone.`
            : ""
        }
        confirmLabel="Delete Project"
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
