import { useState } from "react";
import {
  CheckCircle2,
  Cpu,
  KeyRound,
  RefreshCw,
  Save,
  Shield,
  Sliders,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "../lib/api";
import type {
  DoctorReport,
  ModelsStatus,
  VaultStatus,
} from "../types";
import { GlassCard } from "../components/GlassCard";
import { ConfirmModal } from "../components/ConfirmModal";

type SettingsTab = "general" | "models" | "vault" | "doctor";

interface SettingsPageProps {
  settings: Record<string, string>;
  doctor: DoctorReport | null;
  vault: VaultStatus | null;
  models: ModelsStatus | null;
  onRefreshAll: () => Promise<void>;
}

export function SettingsPage({
  settings,
  doctor,
  vault,
  models,
  onRefreshAll,
}: SettingsPageProps) {
  const [tab, setTab] = useState<SettingsTab>("general");
  const [draft, setDraft] = useState<Record<string, string>>(settings);
  const [savingSettings, setSavingSettings] = useState(false);
  const [keyInputs, setKeyInputs] = useState<Record<string, string>>({});
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [deleteKeyId, setDeleteKeyId] = useState<string | null>(null);
  const [refreshingDoctor, setRefreshingDoctor] = useState(false);

  const handleSaveSettings = async () => {
    setSavingSettings(true);
    try {
      await api.updateSettings(draft);
      await onRefreshAll();
      toast.success("Settings saved", {
        description: "Engine preferences persisted to local SQLite.",
      });
    } catch (err) {
      toast.error("Failed to save settings", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      setSavingSettings(false);
    }
  };

  const handleSaveKey = async (providerId: string) => {
    const val = (keyInputs[providerId] ?? "").trim();
    if (!val) {
      toast.error("Enter an API key before saving.");
      return;
    }
    setSavingKey(providerId);
    try {
      await api.saveSecret(providerId, val);
      setKeyInputs((prev) => ({ ...prev, [providerId]: "" }));
      await onRefreshAll();
      toast.success("API key encrypted in OS Vault", {
        description: `Stored '${providerId}' via Windows Credential Manager.`,
      });
    } catch (err) {
      toast.error("Could not store key", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    } finally {
      setSavingKey(null);
    }
  };

  const confirmDeleteKey = async () => {
    if (!deleteKeyId) return;
    try {
      await api.deleteSecret(deleteKeyId);
      setDeleteKeyId(null);
      await onRefreshAll();
      toast.info("API key removed from OS Credential Vault.");
    } catch (err) {
      toast.error("Could not remove key", {
        description: err instanceof Error ? err.message : "Unknown error",
      });
    }
  };

  const handleRunDoctor = async () => {
    setRefreshingDoctor(true);
    try {
      await onRefreshAll();
      toast.success("System Doctor refreshed");
    } finally {
      setRefreshingDoctor(false);
    }
  };

  const tabs: { id: SettingsTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: "general", label: "General & Storage", icon: Sliders },
    { id: "models", label: "AI Models (Local)", icon: Cpu },
    { id: "vault", label: "API Keys (Vault)", icon: KeyRound },
    { id: "doctor", label: "System Doctor", icon: Shield },
  ];

  const badgeStyle: Record<string, string> = {
    ok: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300",
    warn: "border-amber-400/25 bg-amber-400/10 text-amber-300",
    info: "border-sky-400/25 bg-sky-400/10 text-sky-300",
    error: "border-rose-400/25 bg-rose-400/10 text-rose-300",
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold tracking-tight text-white">
          Settings
        </h1>
        <p className="mt-1 text-[13px] text-zinc-400">
          Manage local storage, English-first Hugging Face ONNX models, encrypted
          API keys, and PC diagnostics.
        </p>
      </div>

      {/* Tab Bar */}
      <div className="glass inline-flex flex-wrap gap-1 rounded-2xl p-1.5">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-[12.5px] font-medium transition cursor-pointer ${
                active
                  ? "bg-white text-[#111114]"
                  : "text-zinc-300 hover:bg-white/[0.06] hover:text-white"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* General & Storage */}
      {tab === "general" && (
        <GlassCard className="p-5 space-y-4 max-w-3xl">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="space-y-1.5">
              <span className="text-[12px] font-medium text-zinc-300">
                Data Directory
              </span>
              <input
                value={draft.data_dir ?? "D:\\SEOWizData"}
                readOnly
                className="glass-input w-full rounded-xl px-3.5 py-2 font-mono text-[12.5px] text-zinc-400"
              />
            </label>

            <label className="space-y-1.5">
              <span className="text-[12px] font-medium text-zinc-300">
                Default Embedding Model
              </span>
              <select
                value={draft.default_embedding_model ?? "bge-small-en-v1.5"}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, default_embedding_model: e.target.value }))
                }
                className="glass-input w-full rounded-xl px-3.5 py-2 text-[13px]"
              >
                <option value="bge-small-en-v1.5">BGE Small EN v1.5 (33 MB · Default)</option>
                <option value="multilingual-e5-small">Multilingual E5 Small (118 MB · Optional)</option>
              </select>
            </label>

            <label className="space-y-1.5">
              <span className="text-[12px] font-medium text-zinc-300">
                Crawler Concurrency
              </span>
              <input
                type="number"
                min={1}
                max={32}
                value={draft.crawler_default_concurrency ?? "6"}
                onChange={(e) =>
                  setDraft((p) => ({
                    ...p,
                    crawler_default_concurrency: e.target.value,
                  }))
                }
                className="glass-input w-full rounded-xl px-3.5 py-2 font-mono text-[13px] tabular-nums"
              />
            </label>

            <label className="space-y-1.5">
              <span className="text-[12px] font-medium text-zinc-300">
                API Cache TTL (days)
              </span>
              <input
                type="number"
                min={1}
                max={90}
                value={draft.cache_ttl_days ?? "14"}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, cache_ttl_days: e.target.value }))
                }
                className="glass-input w-full rounded-xl px-3.5 py-2 font-mono text-[13px] tabular-nums"
              />
            </label>

            <label className="space-y-1.5 sm:col-span-2">
              <span className="text-[12px] font-medium text-zinc-300">
                Default Crawler User-Agent
              </span>
              <input
                value={draft.crawler_user_agent ?? ""}
                onChange={(e) =>
                  setDraft((p) => ({ ...p, crawler_user_agent: e.target.value }))
                }
                className="glass-input w-full rounded-xl px-3.5 py-2 font-mono text-[12.5px]"
              />
            </label>
          </div>

          <div className="flex justify-end pt-2 border-t border-white/[0.07]">
            <button
              type="button"
              onClick={handleSaveSettings}
              disabled={savingSettings}
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-[13px] font-semibold text-[#111114] hover:bg-zinc-200 disabled:opacity-50 cursor-pointer"
            >
              <Save className="h-4 w-4" />
              {savingSettings ? "Saving…" : "Save Changes"}
            </button>
          </div>
        </GlassCard>
      )}

      {/* Local AI Models Registry */}
      {tab === "models" && (
        <div className="space-y-4">
          <GlassCard variant="subtle" className="p-4 text-[12.5px] text-zinc-300">
            Models download on demand into{" "}
            <code className="font-mono text-white">
              {models?.models_dir ?? "D:\\SEOWizData\\models"}
            </code>{" "}
            starting in <strong>M4</strong>. English-only{" "}
            <strong className="text-white">BGE Small EN v1.5 (33 MB)</strong> is
            selected by default to stay ultra-light on RAM and CPU.
          </GlassCard>
          <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
            {models?.models.map((m) => (
              <GlassCard key={m.id} className="p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-[14px] font-semibold text-white">
                          {m.name}
                        </h3>
                        {m.default_selected && (
                          <span className="rounded-md bg-[#ff6a00]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#ff8f40]">
                            Default
                          </span>
                        )}
                      </div>
                      <div className="mt-0.5 font-mono text-[11px] text-zinc-500">
                        {m.hf_repo}
                      </div>
                    </div>
                    <span className="shrink-0 rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono text-[10.5px] text-zinc-300">
                      {m.milestone}
                    </span>
                  </div>
                  <p className="mt-2.5 text-[12px] leading-relaxed text-zinc-400">
                    {m.description}
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.07] pt-3 text-[11.5px]">
                  <div className="flex flex-wrap gap-2 font-mono text-zinc-400 tabular-nums">
                    <span>{m.task}</span>
                    <span>·</span>
                    <span>~{m.approx_size_mb} MB</span>
                    <span>·</span>
                    <span>RAM ~{m.ram_budget_mb} MB</span>
                  </div>
                  <span
                    className={`shrink-0 whitespace-nowrap rounded-lg px-2.5 py-1 text-[11px] font-medium ${
                      m.installed
                        ? "bg-emerald-400/15 text-emerald-300"
                        : "bg-white/[0.06] text-zinc-400"
                    }`}
                  >
                    {m.installed ? "Installed" : "Downloads in M4"}
                  </span>
                </div>
              </GlassCard>
            ))}
          </div>
        </div>
      )}

      {/* OS Credential Vault */}
      {tab === "vault" && (
        <div className="space-y-4">
          <GlassCard variant="subtle" className="p-4 flex items-center justify-between gap-3">
            <div className="text-[12.5px] text-zinc-300">
              Secrets are encrypted directly in your OS Credential Manager — never
              written to plaintext JSON or SQLite. Backend:{" "}
              <code className="font-mono text-zinc-200">
                {vault?.vault_backend ?? "loading…"}
              </code>
            </div>
          </GlassCard>

          <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
            {vault?.providers.map((p) => (
              <GlassCard key={p.id} className="p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-[13.5px] font-semibold text-white">
                        {p.label}
                      </h3>
                      {p.free_tier && (
                        <span className="rounded-md bg-emerald-400/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
                          Free Tier
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 text-[11px] text-zinc-500">
                      {p.category}
                    </div>
                  </div>
                  {p.configured && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-400/15 px-2.5 py-0.5 text-[10.5px] font-medium text-emerald-300">
                      <CheckCircle2 className="h-3 w-3" /> Configured
                    </span>
                  )}
                </div>
                <p className="text-[12px] text-zinc-400">{p.description}</p>
                {p.masked_preview && (
                  <div className="font-mono text-[11.5px] text-zinc-300">
                    Saved: {p.masked_preview}
                  </div>
                )}
                <div className="flex gap-2">
                  <input
                    type="password"
                    value={keyInputs[p.id] ?? ""}
                    onChange={(e) =>
                      setKeyInputs((prev) => ({ ...prev, [p.id]: e.target.value }))
                    }
                    placeholder={p.configured ? "Replace saved key…" : p.env_hint}
                    className="glass-input flex-1 rounded-xl px-3 py-1.5 font-mono text-[12px]"
                  />
                  <button
                    type="button"
                    onClick={() => handleSaveKey(p.id)}
                    disabled={savingKey === p.id}
                    className="rounded-xl bg-white px-3.5 py-1.5 text-[12px] font-semibold text-[#111114] hover:bg-zinc-200 disabled:opacity-50 cursor-pointer"
                  >
                    {savingKey === p.id ? "…" : "Save"}
                  </button>
                  {p.configured && (
                    <button
                      type="button"
                      onClick={() => setDeleteKeyId(p.id)}
                      aria-label={`Remove ${p.label}`}
                      className="flex h-8.5 w-9 items-center justify-center rounded-xl border border-white/10 text-zinc-400 hover:bg-rose-500/15 hover:text-rose-300 cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
              </GlassCard>
            ))}
          </div>
        </div>
      )}

      {/* System Doctor */}
      {tab === "doctor" && (
        <GlassCard className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-[14.5px] font-semibold text-white">
                System Doctor Diagnostics
              </h2>
              <p className="mt-0.5 text-[12px] text-zinc-400">
                {doctor ? `${doctor.os} · ${doctor.cpu_cores}C/${doctor.cpu_threads}T · ${doctor.ram_total_gb} GB RAM` : "Loading…"}
              </p>
            </div>
            <button
              type="button"
              onClick={handleRunDoctor}
              disabled={refreshingDoctor}
              className="inline-flex items-center gap-2 rounded-xl border border-white/12 bg-white/[0.05] px-3.5 py-2 text-[12.5px] font-medium text-white hover:bg-white/[0.1] cursor-pointer"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshingDoctor ? "animate-spin" : ""}`}
              />
              Re-check
            </button>
          </div>

          <div className="divide-y divide-white/[0.06] rounded-xl border border-white/[0.08] bg-black/20">
            {doctor?.checks.map((c) => (
              <div
                key={c.id}
                className="flex flex-col gap-1.5 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-center gap-3">
                  <span
                    className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                      badgeStyle[c.status] ?? badgeStyle.info
                    }`}
                  >
                    {c.status}
                  </span>
                  <span className="text-[13px] font-medium text-white">
                    {c.label}
                  </span>
                </div>
                <span className="font-mono text-[12px] text-zinc-400">
                  {c.detail}
                </span>
              </div>
            ))}
          </div>
        </GlassCard>
      )}

      <ConfirmModal
        open={Boolean(deleteKeyId)}
        title="Remove API key?"
        message={`This deletes '${deleteKeyId}' from your Windows Credential Manager vault.`}
        confirmLabel="Remove Key"
        onConfirm={confirmDeleteKey}
        onCancel={() => setDeleteKeyId(null)}
      />
    </div>
  );
}
