import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Search } from "lucide-react";
import type { NavRoute } from "../types";

interface CommandItem {
  id: NavRoute;
  label: string;
  hint: string;
}

const ITEMS: CommandItem[] = [
  { id: "overview", label: "Overview", hint: "Workspace & system health" },
  { id: "projects", label: "Projects", hint: "Create, edit, or switch websites" },
  { id: "crawler", label: "Site Crawler", hint: "M1 · Screaming Frog–style auditor" },
  { id: "ai-readiness", label: "AI Readiness & GEO", hint: "M2 · AI bots, llms.txt, JS diff" },
  { id: "keywords", label: "Search Listening", hint: "M3 · AnswerThePublic & PAA wheel" },
  { id: "content", label: "Content & Briefs", hint: "M4 · Local embeddings & intent" },
  { id: "ranks", label: "Rank Monitor", hint: "M6 · GSC & SERP positions" },
  { id: "backlinks", label: "Backlinks & Gaps", hint: "M7 · OpenPageRank & DataForSEO" },
  { id: "logs", label: "Log Analyser", hint: "M7 · DuckDB bot verification" },
  { id: "mcp", label: "CLI & MCP Server", hint: "M5 · Connect AI agents to SEOWiz" },
  { id: "reports", label: "Reports", hint: "M8 · White-label PDF exports" },
  { id: "settings", label: "Settings", hint: "Storage, AI models, API keys, Doctor" },
];

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  onSelect: (route: NavRoute) => void;
}

export function CommandPalette({ open, onClose, onSelect }: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return ITEMS;
    return ITEMS.filter(
      (item) =>
        item.label.toLowerCase().includes(q) ||
        item.hint.toLowerCase().includes(q)
    );
  }, [query]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/55 pt-[14vh] px-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="glass-strong w-full max-w-[540px] overflow-hidden rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 border-b border-white/10 px-4 py-3">
          <Search className="h-4 w-4 text-zinc-400" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a module or command..."
            className="w-full bg-transparent text-[14px] text-white placeholder:text-zinc-500 focus:outline-none"
          />
          <kbd className="rounded-md border border-white/10 bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
            ESC
          </kbd>
        </div>
        <div className="max-h-[320px] overflow-y-auto p-2 space-y-0.5">
          {filtered.length === 0 ? (
            <div className="px-3 py-6 text-center text-[13px] text-zinc-500">
              No matching views for "{query}".
            </div>
          ) : (
            filtered.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelect(item.id);
                  onClose();
                }}
                className="flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left transition hover:bg-white/[0.08] cursor-pointer"
              >
                <div>
                  <div className="text-[13px] font-medium text-white">
                    {item.label}
                  </div>
                  <div className="text-[11.5px] text-zinc-400">{item.hint}</div>
                </div>
                <ArrowRight className="h-3.5 w-3.5 text-zinc-500" />
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
