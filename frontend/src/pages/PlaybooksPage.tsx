import { useState } from "react";
import { History, Pencil, Play, Plus, Power, ShieldCheck, Trash2, Workflow, X } from "lucide-react";
import { toast } from "sonner";
import {
  useCreatePlaybook,
  useDeletePlaybook,
  usePlaybookRuns,
  usePlaybooks,
  useSimulatePlaybook,
  useUpdatePlaybook,
} from "@/hooks/useIntelligence";
import type { Playbook } from "@/types";

const TRIGGER_TYPES = [
  "intent_threshold",
  "competitor_hijack",
  "counter_signal",
  "buying_stage",
  "keyword_match",
  "composite",
] as const;

type TriggerType = (typeof TRIGGER_TYPES)[number];

interface PlaybookFormState {
  name: string;
  description: string;
  trigger_type: TriggerType;
  action_sequence_json: string;
  max_runs_per_day: number;
  require_human_approval: boolean;
  enabled: boolean;
}

function defaultFormState(p?: Playbook): PlaybookFormState {
  return {
    name: p?.name ?? "",
    description: p?.description ?? "",
    trigger_type: (p?.trigger_type ?? "intent_threshold") as TriggerType,
    action_sequence_json: JSON.stringify(p?.action_sequence ?? [{ type: "comment", goal: "" }], null, 2),
    max_runs_per_day: p?.max_runs_per_day ?? 50,
    require_human_approval: p?.require_human_approval ?? true,
    enabled: p?.enabled ?? true,
  };
}

function PlaybookFormModal({
  initial,
  onClose,
}: {
  initial?: Playbook;
  onClose: () => void;
}) {
  const [form, setForm] = useState<PlaybookFormState>(() => defaultFormState(initial));
  const createMutation = useCreatePlaybook();
  const updateMutation = useUpdatePlaybook();
  const isEdit = Boolean(initial);
  const pending = createMutation.isPending || updateMutation.isPending;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    let action_sequence: Array<Record<string, unknown>>;
    try {
      const parsed = JSON.parse(form.action_sequence_json);
      if (!Array.isArray(parsed)) throw new Error("must be a JSON array");
      action_sequence = parsed;
    } catch (err) {
      toast.error(`Invalid action_sequence JSON: ${(err as Error).message}`);
      return;
    }

    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
      trigger_type: form.trigger_type,
      action_sequence,
      max_runs_per_day: form.max_runs_per_day,
      require_human_approval: form.require_human_approval,
      enabled: form.enabled,
    };
    if (!payload.name) {
      toast.error("Name is required");
      return;
    }

    if (isEdit && initial) {
      updateMutation.mutate(
        { id: initial.id, payload },
        {
          onSuccess: () => {
            toast.success("Playbook updated");
            onClose();
          },
          onError: () => toast.error("Failed to update playbook"),
        },
      );
    } else {
      createMutation.mutate(payload, {
        onSuccess: () => {
          toast.success("Playbook created");
          onClose();
        },
        onError: () => toast.error("Failed to create playbook"),
      });
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative z-10 max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-xl bg-[var(--card)] p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">
            {isEdit ? "Edit playbook" : "New playbook"}
          </h2>
          <button onClick={onClose} className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg)]">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4 text-sm">
          <div>
            <label className="mb-1 block font-medium text-[var(--text-secondary)]">Name</label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
              required
            />
          </div>

          <div>
            <label className="mb-1 block font-medium text-[var(--text-secondary)]">Description</label>
            <textarea
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              rows={2}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-medium text-[var(--text-secondary)]">Trigger</label>
              <select
                value={form.trigger_type}
                onChange={(e) => setForm({ ...form, trigger_type: e.target.value as TriggerType })}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
              >
                {TRIGGER_TYPES.map((t) => (
                  <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-medium text-[var(--text-secondary)]">Max runs / day</label>
              <input
                type="number"
                min={1}
                max={10000}
                value={form.max_runs_per_day}
                onChange={(e) => setForm({ ...form, max_runs_per_day: Number(e.target.value) })}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block font-medium text-[var(--text-secondary)]">
              Action sequence (JSON array)
            </label>
            <textarea
              value={form.action_sequence_json}
              onChange={(e) => setForm({ ...form, action_sequence_json: e.target.value })}
              rows={6}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-mono text-xs"
            />
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Example: <code>[{`{"type":"comment","goal":"acknowledge","requires_citation":true}`}]</code>
            </p>
          </div>

          <div className="flex items-center gap-4">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.require_human_approval}
                onChange={(e) => setForm({ ...form, require_human_approval: e.target.checked })}
              />
              <span>Require human approval</span>
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.enabled}
                onChange={(e) => setForm({ ...form, enabled: e.target.checked })}
              />
              <span>Enabled</span>
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-[var(--border)] px-3 py-2 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={pending}
              className="rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              {pending ? "Saving..." : isEdit ? "Save changes" : "Create playbook"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function PlaybookCard({
  playbook,
  onEdit,
  onShowRuns,
}: {
  playbook: Playbook;
  onEdit: () => void;
  onShowRuns: () => void;
}) {
  const simulate = useSimulatePlaybook();
  const updateMutation = useUpdatePlaybook();
  const deleteMutation = useDeletePlaybook();

  const handleToggle = () => {
    updateMutation.mutate(
      { id: playbook.id, payload: { enabled: !playbook.enabled } },
      {
        onSuccess: () => toast.success(playbook.enabled ? "Disabled" : "Enabled"),
        onError: () => toast.error("Toggle failed"),
      },
    );
  };

  const handleDelete = () => {
    if (!window.confirm(`Delete playbook "${playbook.name}"?`)) return;
    deleteMutation.mutate(playbook.id, {
      onSuccess: () => toast.success("Playbook deleted"),
      onError: () => toast.error("Delete failed"),
    });
  };

  const badgeStyle = playbook.enabled
    ? "bg-[var(--success)]/10 text-[var(--success)]"
    : "bg-[var(--text-muted)]/10 text-[var(--text-muted)]";

  return (
    <div className="ember-card flex flex-col p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="font-semibold text-[var(--text-primary)]">{playbook.name}</h2>
          <p className="mt-2 text-sm leading-6 text-[var(--text-secondary)]">{playbook.description}</p>
        </div>
        <span className={`rounded-full px-2 py-1 text-xs font-semibold ${badgeStyle}`}>
          {playbook.enabled ? "Live" : "Paused"}
        </span>
      </div>

      <div className="mt-4 rounded-lg bg-[var(--panel)] p-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">Trigger</p>
        <p className="mt-1 text-sm text-[var(--text-primary)]">{playbook.trigger_type.replace(/_/g, " ")}</p>
      </div>

      <div className="mt-4 space-y-2">
        {playbook.action_sequence.map((step, index) => (
          <div key={index} className="flex items-center gap-2 text-sm text-[var(--text-secondary)]">
            <ShieldCheck size={14} className="text-[var(--primary)]" />
            <span>{String(step.type ?? "action").replace(/_/g, " ")}</span>
          </div>
        ))}
      </div>

      <div className="mt-auto pt-5">
        <span className="font-mono-num block text-xs text-[var(--text-muted)]">
          {playbook.stats.total_runs} runs · {playbook.max_runs_per_day}/day cap
        </span>
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            onClick={() => simulate.mutate(playbook.id)}
            disabled={simulate.isPending}
            className="inline-flex items-center gap-1 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
          >
            <Play size={12} /> Simulate
          </button>
          <button
            onClick={handleToggle}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-semibold text-[var(--text-secondary)] disabled:opacity-60"
          >
            <Power size={12} /> {playbook.enabled ? "Pause" : "Enable"}
          </button>
          <button
            onClick={onEdit}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-semibold text-[var(--text-secondary)]"
          >
            <Pencil size={12} /> Edit
          </button>
          <button
            onClick={onShowRuns}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-semibold text-[var(--text-secondary)]"
          >
            <History size={12} /> Runs
          </button>
          <button
            onClick={handleDelete}
            disabled={deleteMutation.isPending}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--danger)]/30 px-3 py-1.5 text-xs font-semibold text-[var(--danger)] disabled:opacity-60"
          >
            <Trash2 size={12} /> Delete
          </button>
        </div>
      </div>
    </div>
  );
}

function RunsDrawer({ playbookId, onClose }: { playbookId: string; onClose: () => void }) {
  const { data, isLoading } = usePlaybookRuns(50);
  const runs = (data ?? []).filter((r) => r.playbook_id === playbookId);

  return (
    <div className="fixed inset-0 z-50 flex">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative ml-auto h-full w-full max-w-lg overflow-y-auto bg-[var(--card)] p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">Recent runs</h2>
          <button onClick={onClose} className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg)]">
            <X size={18} />
          </button>
        </div>
        {isLoading && <div className="mt-4 h-32 animate-pulse rounded-lg bg-[var(--panel)]" />}
        <div className="mt-4 space-y-3">
          {runs.length === 0 && !isLoading && (
            <p className="rounded-lg bg-[var(--panel)] p-4 text-sm text-[var(--text-secondary)]">
              No runs recorded for this playbook yet.
            </p>
          )}
          {runs.map((run) => (
            <div key={run.id} className="rounded-lg border border-[var(--border)] p-3">
              <div className="flex items-center justify-between text-sm">
                <span className="rounded-full bg-[var(--primary)]/10 px-2 py-0.5 text-xs font-semibold text-[var(--primary)]">
                  {run.state}
                </span>
                <span className="text-xs text-[var(--text-muted)]">
                  {run.started_at ? new Date(run.started_at).toLocaleString() : "?"}
                </span>
              </div>
              <p className="mt-2 text-xs text-[var(--text-muted)]">
                step {run.current_step} · {run.execution_log.length} actions
              </p>
              <pre className="mt-2 max-h-32 overflow-auto rounded bg-[var(--panel)] p-2 text-[10px] text-[var(--text-secondary)]">
                {JSON.stringify(run.execution_log, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function PlaybooksPage() {
  const { data = [], isLoading, isError } = usePlaybooks();
  const [editingPlaybook, setEditingPlaybook] = useState<Playbook | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [runsForPlaybook, setRunsForPlaybook] = useState<string | null>(null);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="heat-gradient flex h-10 w-10 items-center justify-center rounded-lg text-[var(--ink)]">
            <Workflow size={20} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-[var(--text-primary)]">Agent Playbooks</h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Trigger-condition-action workflows with reputation and citation guardrails.
            </p>
          </div>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-3 py-2 text-sm font-semibold text-white"
        >
          <Plus size={14} /> New playbook
        </button>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {isLoading && Array.from({ length: 3 }).map((_, i) => <div key={i} className="ember-card h-56 animate-pulse" />)}
        {isError && (
          <div className="ember-card border-[var(--danger)]/40 p-6 text-sm text-[var(--danger)] lg:col-span-3">
            Could not load playbooks. Check the API connection and try again.
          </div>
        )}
        {!isLoading && !isError && data.length === 0 && (
          <div className="ember-card p-8 text-sm text-[var(--text-secondary)] lg:col-span-3">
            No playbooks yet. Click "New playbook" to author one.
          </div>
        )}
        {data.map((playbook) => (
          <PlaybookCard
            key={playbook.id}
            playbook={playbook}
            onEdit={() => setEditingPlaybook(playbook)}
            onShowRuns={() => setRunsForPlaybook(playbook.id)}
          />
        ))}
      </div>

      {showCreate && <PlaybookFormModal onClose={() => setShowCreate(false)} />}
      {editingPlaybook && (
        <PlaybookFormModal initial={editingPlaybook} onClose={() => setEditingPlaybook(null)} />
      )}
      {runsForPlaybook && (
        <RunsDrawer playbookId={runsForPlaybook} onClose={() => setRunsForPlaybook(null)} />
      )}
    </div>
  );
}
