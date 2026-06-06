import { useState } from "react";
import { Brain, Network, Plus, Search, Share2, Users, X } from "lucide-react";
import { toast } from "sonner";
import {
  useCreateProspectMemory,
  useNetworkOverview,
  useProspectMemory,
} from "@/hooks/useIntelligence";

function StatTile({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: number | string;
  icon: typeof Network;
}) {
  return (
    <div className="ember-card flex items-center gap-3 p-4">
      <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--primary)]/10 text-[var(--primary)]">
        <Icon size={18} />
      </div>
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-[var(--text-muted)]">{label}</p>
        <p className="font-mono-num text-xl font-semibold text-[var(--text-primary)]">{value}</p>
      </div>
    </div>
  );
}

function MemoryDrawer({
  prospectId,
  prospectHandle,
  onClose,
}: {
  prospectId: string;
  prospectHandle: string;
  onClose: () => void;
}) {
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState<string | undefined>(undefined);
  const [newMemory, setNewMemory] = useState("");
  const [memoryType, setMemoryType] = useState("context");

  const { data, isLoading, isError } = useProspectMemory(prospectId, submittedQuery);
  const createMemory = useCreateProspectMemory();

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittedQuery(query.trim() || undefined);
  };

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newMemory.trim()) return;
    createMemory.mutate(
      {
        prospectId,
        payload: { content: newMemory.trim(), memory_type: memoryType },
      },
      {
        onSuccess: () => {
          toast.success("Memory saved");
          setNewMemory("");
        },
        onError: () => toast.error("Failed to save memory"),
      },
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative ml-auto h-full w-full max-w-xl overflow-y-auto bg-[var(--card)] p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Brain size={20} className="text-[var(--primary)]" />
            <h2 className="text-lg font-semibold text-[var(--text-primary)]">
              Memory · @{prospectHandle}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg)]"
          >
            <X size={18} />
          </button>
        </div>

        {data && !data.mem0_configured && (
          <div className="mt-4 rounded-lg border border-[var(--warning)]/30 bg-[var(--warning)]/10 p-3 text-xs text-[var(--text-secondary)]">
            Mem0 not configured. Showing local-only memory; remote semantic search disabled.
          </div>
        )}

        <form onSubmit={handleSearch} className="mt-5 flex gap-2">
          <div className="relative flex-1">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search memory (budget, decision-maker, objections...)"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] py-2 pl-9 pr-3 text-sm text-[var(--text-primary)]"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-[var(--primary)] px-3 py-2 text-sm font-semibold text-white"
          >
            Search
          </button>
        </form>
        {data?.query_used && (
          <p className="mt-1 text-xs text-[var(--text-muted)]">Searched: "{data.query_used}"</p>
        )}

        <section className="mt-6">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">
            Local memory ({data?.items.length ?? 0})
          </h3>
          {isLoading && <div className="mt-3 h-20 animate-pulse rounded-lg bg-[var(--panel)]" />}
          {isError && (
            <div className="mt-3 rounded-lg border border-[var(--danger)]/30 bg-[var(--danger)]/10 p-3 text-sm text-[var(--danger)]">
              Could not load memory.
            </div>
          )}
          <div className="mt-3 space-y-2">
            {(data?.items ?? []).map((item) => (
              <div key={item.id} className="rounded-lg border border-[var(--border)] p-3">
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-[var(--primary)]/10 px-2 py-0.5 text-xs font-semibold text-[var(--primary)]">
                    {item.memory_type}
                  </span>
                  <span className="text-xs text-[var(--text-muted)]">
                    {new Date(item.created_at).toLocaleDateString()}
                  </span>
                </div>
                <p className="mt-2 text-sm text-[var(--text-primary)]">{item.content}</p>
                {item.mem0_id && (
                  <p className="mt-1 text-[10px] font-mono text-[var(--text-muted)]">mem0: {item.mem0_id}</p>
                )}
              </div>
            ))}
            {!isLoading && (data?.items ?? []).length === 0 && (
              <p className="rounded-lg bg-[var(--panel)] p-4 text-sm text-[var(--text-secondary)]">
                No memory yet. Add one below.
              </p>
            )}
          </div>
        </section>

        {(data?.remote_items?.length ?? 0) > 0 && (
          <section className="mt-6">
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">
              Mem0 semantic results ({data?.remote_items.length})
            </h3>
            <div className="mt-3 space-y-2">
              {data!.remote_items.map((item, idx) => {
                const memory = (item as Record<string, unknown>).memory as string | undefined;
                const score = (item as Record<string, unknown>).score as number | undefined;
                return (
                  <div key={idx} className="rounded-lg border border-[var(--border)] bg-[var(--panel)] p-3">
                    {score !== undefined && (
                      <p className="text-[10px] font-mono text-[var(--text-muted)]">
                        relevance: {score.toFixed(3)}
                      </p>
                    )}
                    <p className="text-sm text-[var(--text-primary)]">{memory ?? JSON.stringify(item)}</p>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        <section className="mt-6">
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">Add memory</h3>
          <form onSubmit={handleAdd} className="mt-3 space-y-3">
            <select
              value={memoryType}
              onChange={(e) => setMemoryType(e.target.value)}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              <option value="context">Context</option>
              <option value="objection">Objection</option>
              <option value="interest">Interest</option>
              <option value="meeting_note">Meeting note</option>
            </select>
            <textarea
              value={newMemory}
              onChange={(e) => setNewMemory(e.target.value)}
              rows={3}
              placeholder="What's worth remembering about this prospect?"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={createMemory.isPending || !newMemory.trim()}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              <Plus size={14} /> {createMemory.isPending ? "Saving..." : "Save memory"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}

export default function NetworkPage() {
  const { data, isLoading, isError } = useNetworkOverview();
  const [memoryProspect, setMemoryProspect] = useState<{ id: string; handle: string } | null>(null);

  const liveWarmPaths = data?.live_warm_paths ?? [];
  const showLive = data?.neo4j_configured && liveWarmPaths.length > 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="heat-gradient flex h-10 w-10 items-center justify-center rounded-lg text-[var(--ink)]">
          <Network size={20} />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">Prospect Network</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Warm-intro pathfinding, prospect graph, and long-term memory.
          </p>
        </div>
      </div>

      {data?.coming_soon && (
        <div className="coming-soon rounded-xl p-5">
          <p className="text-sm font-semibold text-[var(--text-primary)]">Warm intro paths are Coming Soon</p>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">{data.coming_soon}</p>
        </div>
      )}
      {isError && (
        <div className="ember-card border-[var(--danger)]/40 p-6 text-sm text-[var(--danger)]">
          Could not load prospect network data. Check the API connection and try again.
        </div>
      )}

      {data?.graph_stats && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile label="Prospects" value={data.graph_stats.prospects.toLocaleString()} icon={Users} />
          <StatTile label="Co-activity edges" value={data.graph_stats.edges.toLocaleString()} icon={Share2} />
          <StatTile label="Customer anchors" value={data.graph_stats.customers.toLocaleString()} icon={Network} />
          <StatTile
            label="Source"
            value={data.neo4j_configured ? "Neo4j (live)" : "Postgres (cached)"}
            icon={Brain}
          />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[0.8fr_1.2fr]">
        <section className="ember-card p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-[var(--text-primary)]">Prospects</h2>
            <span className="text-xs text-[var(--text-muted)]">{data?.prospects.length ?? 0} shown</span>
          </div>
          <div className="mt-4 space-y-3">
            {isLoading && <div className="h-32 animate-pulse rounded-lg bg-[var(--panel)]" />}
            {(data?.prospects ?? []).map((prospect) => (
              <div
                key={prospect.id}
                className="flex items-start justify-between gap-3 rounded-lg border border-[var(--border)] p-3"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-[var(--text-primary)]">@{prospect.author_handle}</p>
                  <p className="truncate text-sm text-[var(--text-secondary)]">
                    {[prospect.role_title, prospect.company, prospect.platform].filter(Boolean).join(" · ")}
                  </p>
                </div>
                <button
                  onClick={() =>
                    setMemoryProspect({ id: prospect.id, handle: prospect.author_handle })
                  }
                  className="shrink-0 rounded-md border border-[var(--border)] px-2 py-1 text-xs text-[var(--text-secondary)] hover:bg-[var(--panel)]"
                >
                  <Brain size={12} className="mr-1 inline" /> Memory
                </button>
              </div>
            ))}
            {!isLoading && !isError && (data?.prospects ?? []).length === 0 && (
              <div className="rounded-lg bg-[var(--panel)] p-6 text-sm text-[var(--text-secondary)]">
                No prospects yet. Run demo seeding or ingestion to populate the network.
              </div>
            )}
          </div>
        </section>

        <section className="ember-card p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Share2 size={18} className="text-[var(--primary)]" />
              <h2 className="font-semibold text-[var(--text-primary)]">Warm Paths</h2>
            </div>
            <span className="rounded-full bg-[var(--primary)]/10 px-2 py-0.5 text-xs font-semibold text-[var(--primary)]">
              {showLive ? "Neo4j live" : "Postgres cache"}
            </span>
          </div>

          {showLive ? (
            <div className="mt-4 space-y-3">
              {liveWarmPaths.map((path, idx) => (
                <div
                  key={`${path.prospect_id ?? idx}-${path.bridge_id ?? idx}`}
                  className="rounded-lg border border-[var(--border)] p-4"
                >
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-[var(--text-primary)]">
                      @{path.target_handle ?? "?"} → @{path.bridge_handle ?? "?"}
                    </span>
                    <span className="font-mono-num rounded-full bg-[var(--primary)]/10 px-2 py-0.5 text-xs text-[var(--primary)]">
                      {path.strength_score.toFixed(2)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-[var(--text-muted)]">via {path.source}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="mt-4 space-y-3">
              {(data?.warm_paths ?? []).map((path) => (
                <div key={path.id} className="rounded-lg border border-[var(--border)] p-4">
                  <div className="flex justify-between text-sm">
                    <span className="text-[var(--text-primary)]">Path length {path.path_length}</span>
                    <span className="font-mono-num text-[var(--primary)]">{path.strength_score.toFixed(1)}</span>
                  </div>
                  <p className="mt-2 text-xs text-[var(--text-secondary)]">
                    {path.path_nodes.length} nodes · {path.path_edges.length} relationships
                  </p>
                </div>
              ))}
              {!isLoading && (data?.warm_paths ?? []).length === 0 && (
                <div className="rounded-lg bg-[var(--panel)] p-8 text-sm text-[var(--text-secondary)]">
                  No cached warm paths yet. Add Neo4j credentials and run enrichment to compute paths.
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {memoryProspect && (
        <MemoryDrawer
          prospectId={memoryProspect.id}
          prospectHandle={memoryProspect.handle}
          onClose={() => setMemoryProspect(null)}
        />
      )}
    </div>
  );
}
