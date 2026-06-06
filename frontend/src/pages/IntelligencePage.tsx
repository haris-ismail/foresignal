import { BrainCircuit, ExternalLink, Flame, ShieldAlert, Target } from "lucide-react";
import {
  useIntelligenceHeatmap,
  useIntelligenceOverview,
  useSignalReceipts,
} from "@/hooks/useIntelligence";
import type { IntelligenceSignalCard } from "@/types";

function Stat({ label, value, icon: Icon }: { label: string; value: number; icon: typeof Flame }) {
  return (
    <div className="ember-card p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-[var(--text-secondary)]">{label}</span>
        <Icon size={18} className="text-[var(--primary)]" />
      </div>
      <div className="font-mono-num mt-3 text-3xl font-semibold text-[var(--text-primary)]">
        {value.toLocaleString()}
      </div>
    </div>
  );
}

function SignalRow({ signal }: { signal: IntelligenceSignalCard }) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full bg-[var(--panel)] px-2 py-1 text-xs font-semibold capitalize text-[var(--text-secondary)]">
          {signal.platform}
        </span>
        <span className="rounded-full bg-[var(--primary)]/10 px-2 py-1 text-xs font-semibold text-[var(--primary)]">
          {signal.buying_stage_v2.replace(/_/g, " ")}
        </span>
        {signal.counter_signal_type && (
          <span className="rounded-full bg-[var(--danger)]/10 px-2 py-1 text-xs font-semibold text-[var(--danger)]">
            counter-signal
          </span>
        )}
        {signal.hijack_opportunity !== "none" && (
          <span className="rounded-full bg-[var(--accent)]/20 px-2 py-1 text-xs font-semibold text-[var(--warning)]">
            hijack
          </span>
        )}
      </div>
      <p className="mt-3 text-sm leading-6 text-[var(--text-primary)]">{signal.content}</p>
      {signal.suggested_citation && (
        <p className="mt-3 border-l-2 border-[var(--primary)] pl-3 text-xs text-[var(--text-secondary)]">
          Receipt: "{signal.suggested_citation}"
        </p>
      )}
      <div className="mt-3 flex items-center justify-between text-xs text-[var(--text-muted)]">
        <span>@{signal.author_handle}{signal.company ? ` · ${signal.company}` : ""}</span>
        <a href={signal.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[var(--primary)]">
          Source <ExternalLink size={12} />
        </a>
      </div>
    </div>
  );
}

export default function IntelligencePage() {
  const { data, isLoading, isError } = useIntelligenceOverview();
  const { data: receipts = [] } = useSignalReceipts(20);
  const { data: heatmap = [] } = useIntelligenceHeatmap();
  const summary = data?.summary;
  // Prefer the dedicated /receipts endpoint (up to 20 items, ranked) over the
  // 8-item subset embedded in /overview. Fall back if /receipts is empty.
  const feed: IntelligenceSignalCard[] =
    receipts.length > 0 ? receipts : data?.pre_visit_feed ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="heat-gradient flex h-10 w-10 items-center justify-center rounded-lg text-[var(--ink)]">
          <BrainCircuit size={20} />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-[var(--text-primary)]">Community Intent Intelligence</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Explainable pre-visit intent, counter-signals, and competitor openings.
          </p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Stat label="Signals analyzed" value={summary?.signals_analyzed ?? 0} icon={BrainCircuit} />
        <Stat label="Pre-visit prospects" value={summary?.pre_visit_count ?? 0} icon={Flame} />
        <Stat label="Counter-signals" value={summary?.counter_signal_count ?? 0} icon={ShieldAlert} />
        <Stat label="Hijack openings" value={summary?.hijack_opportunity_count ?? 0} icon={Target} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr]">
        <section className="space-y-3">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">Pre-Visit Feed</h2>
          {isError && (
            <div className="ember-card border-[var(--danger)]/40 p-6 text-sm text-[var(--danger)]">
              Could not load intelligence data. Check the API connection and try again.
            </div>
          )}
          {isLoading && <div className="ember-card h-40 animate-pulse" />}
          {feed.map((signal) => (
            <SignalRow key={signal.signal_id} signal={signal} />
          ))}
          {!isLoading && feed.length === 0 && (
            <div className="ember-card p-8 text-sm text-[var(--text-secondary)]">
              No pre-visit signals yet. Run ingestion to populate the feed.
            </div>
          )}
        </section>

        <section className="space-y-4">
          <div className="ember-card p-5">
            <h2 className="font-semibold text-[var(--text-primary)]">Buying Stage Mix</h2>
            <div className="mt-4 space-y-3">
              {(data?.buying_stage_breakdown ?? []).map((item) => (
                <div key={item.stage}>
                  <div className="mb-1 flex justify-between text-xs text-[var(--text-secondary)]">
                    <span>{item.stage.replace(/_/g, " ")}</span>
                    <span>{item.count}</span>
                  </div>
                  <div className="h-2 rounded-full bg-[var(--panel)]">
                    <div className="h-2 rounded-full bg-[var(--primary)]" style={{ width: `${Math.min(100, item.count * 12)}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div className="ember-card p-5">
            <h2 className="font-semibold text-[var(--text-primary)]">Competitor Mentions</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              {(data?.competitor_mentions ?? []).map((item) => (
                <span key={item.name} className="rounded-full bg-[var(--accent)]/20 px-3 py-1 text-xs font-semibold text-[var(--warning)]">
                  {item.name} · {item.count}
                </span>
              ))}
              {(data?.competitor_mentions ?? []).length === 0 && (
                <span className="text-xs text-[var(--text-muted)]">No competitors mentioned yet.</span>
              )}
            </div>
          </div>
          {heatmap.length > 0 && (
            <div className="ember-card p-5">
              <h2 className="font-semibold text-[var(--text-primary)]">Platform Heatmap</h2>
              <div className="mt-4 space-y-2">
                {heatmap.map((row) => {
                  const total = row.hot + row.warm + row.cool || 1;
                  const hotPct = (row.hot / total) * 100;
                  const warmPct = (row.warm / total) * 100;
                  const coolPct = (row.cool / total) * 100;
                  return (
                    <div key={row.platform}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className="font-semibold text-[var(--text-primary)] capitalize">{row.platform}</span>
                        <span className="font-mono text-[var(--text-muted)]">
                          {row.hot} hot · {row.warm} warm · {row.cool} cool
                        </span>
                      </div>
                      <div className="flex h-2 overflow-hidden rounded-full bg-[var(--panel)]">
                        {hotPct > 0 && <div className="bg-[var(--danger)]" style={{ width: `${hotPct}%` }} />}
                        {warmPct > 0 && <div className="bg-[var(--warning)]" style={{ width: `${warmPct}%` }} />}
                        {coolPct > 0 && <div className="bg-[var(--primary)]/40" style={{ width: `${coolPct}%` }} />}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
