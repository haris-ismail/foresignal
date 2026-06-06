import { useState, useCallback } from "react";
import { toast } from "sonner";
import {
  Puzzle,
  Check,
  X,
  RefreshCw,
  Link2,
  Unlink,
  Eye,
  EyeOff,
  Settings2,
  Clock,
  Linkedin,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { formatDateTime } from "@/lib/utils";
import {
  useCRMStatus,
  useConnectSalesforce,
  useConnectHubSpot,
  useDisconnectSalesforce,
  useDisconnectHubSpot,
  useCRMSync,
} from "@/hooks/useCRM";
import { useIntegrationStatuses } from "@/hooks/useIntelligence";

// ── Status Badge ────────────────────────────────────────────

function ConnectionBadge({ connected }: { connected: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold",
        connected
          ? "bg-emerald-500/10 text-emerald-600"
          : "bg-red-500/10 text-red-500"
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          connected ? "bg-emerald-500" : "bg-red-400"
        )}
      />
      {connected ? "Connected" : "Not Connected"}
    </span>
  );
}

// ── Salesforce Card ─────────────────────────────────────────

function SalesforceCard() {
  const { data: status } = useCRMStatus();
  const connectMutation = useConnectSalesforce();
  const disconnectMutation = useDisconnectSalesforce();
  const syncMutation = useCRMSync();

  const [showForm, setShowForm] = useState(false);
  const [accessToken, setAccessToken] = useState("");
  const [instanceUrl, setInstanceUrl] = useState("");

  const sfStatus = status?.salesforce;
  const isConnected = sfStatus?.connected ?? false;

  const handleConnect = useCallback(() => {
    if (!accessToken.trim() || !instanceUrl.trim()) return;
    connectMutation.mutate(
      { access_token: accessToken, instance_url: instanceUrl },
      {
        onSuccess: () => {
          setShowForm(false);
          setAccessToken("");
          setInstanceUrl("");
        },
      }
    );
  }, [accessToken, instanceUrl, connectMutation]);

  const handleDisconnect = useCallback(() => {
    disconnectMutation.mutate();
  }, [disconnectMutation]);

  const handleSync = useCallback(() => {
    syncMutation.mutate({ crm_platform: "salesforce" });
  }, [syncMutation]);

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-sm">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#00A1E0]/10">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
              <path
                d="M12.5 3.5c-1.3 0-2.5.6-3.3 1.5-.7-.4-1.5-.7-2.4-.7C4.6 4.3 3 5.9 3 7.9c0 .3 0 .6.1.9C1.8 9.5 1 10.8 1 12.3c0 2.1 1.6 3.8 3.6 3.8h.3c.5 1.5 1.9 2.6 3.6 2.6.7 0 1.4-.2 2-.6.7.9 1.8 1.4 3 1.4 1.8 0 3.3-1.2 3.8-2.8h.2c2 0 3.5-1.6 3.5-3.6 0-1.1-.5-2.1-1.3-2.7.1-.4.2-.8.2-1.2 0-2.3-1.8-4.2-4-4.2-.5 0-.9.1-1.4.3-.7-1.1-1.9-1.8-3-1.8z"
                fill="#00A1E0"
              />
            </svg>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">
              Salesforce
            </h3>
            <p className="text-xs text-[var(--text-muted)]">
              CRM lead & opportunity sync
            </p>
          </div>
        </div>
        <ConnectionBadge connected={isConnected} />
      </div>

      {/* Connected state */}
      {isConnected && (
        <div className="mt-4 space-y-3">
          {sfStatus?.instance_url && (
            <p className="text-xs text-[var(--text-muted)]">
              Instance:{" "}
              <span className="font-medium text-[var(--text-secondary)]">
                {sfStatus.instance_url}
              </span>
            </p>
          )}
          {sfStatus?.connected_at && (
            <div className="flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
              <Clock size={12} />
              Connected {formatDateTime(sfStatus.connected_at)}
            </div>
          )}
          {status?.last_sync_at && (
            <div className="flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
              <RefreshCw size={12} />
              Last synced {formatDateTime(status.last_sync_at)}
            </div>
          )}
          <div className="flex items-center gap-2 pt-1">
            <button
              onClick={handleSync}
              disabled={syncMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
            >
              <RefreshCw
                size={12}
                className={cn(syncMutation.isPending && "animate-spin")}
              />
              {syncMutation.isPending ? "Syncing..." : "Sync Now"}
            </button>
            <button
              onClick={handleDisconnect}
              disabled={disconnectMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 transition-colors hover:bg-red-50 disabled:opacity-50"
            >
              <Unlink size={12} />
              Disconnect
            </button>
          </div>
        </div>
      )}

      {/* Not connected state */}
      {!isConnected && !showForm && (
        <div className="mt-4">
          <button
            onClick={() => setShowForm(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)]"
          >
            <Link2 size={12} />
            Connect
          </button>
        </div>
      )}

      {/* Connect form */}
      {!isConnected && showForm && (
        <div className="mt-4 space-y-3">
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-[var(--text-secondary)]">
              Access Token
            </label>
            <input
              type="password"
              value={accessToken}
              onChange={(e) => setAccessToken(e.target.value)}
              placeholder="Enter Salesforce access token"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--primary)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]"
            />
          </div>
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-[var(--text-secondary)]">
              Instance URL
            </label>
            <input
              type="url"
              value={instanceUrl}
              onChange={(e) => setInstanceUrl(e.target.value)}
              placeholder="https://your-org.my.salesforce.com"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--primary)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]"
            />
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleConnect}
              disabled={
                connectMutation.isPending ||
                !accessToken.trim() ||
                !instanceUrl.trim()
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
            >
              <Check size={12} />
              {connectMutation.isPending ? "Connecting..." : "Connect"}
            </button>
            <button
              onClick={() => {
                setShowForm(false);
                setAccessToken("");
                setInstanceUrl("");
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)]"
            >
              <X size={12} />
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── HubSpot Card ────────────────────────────────────────────

function HubSpotCard() {
  const { data: status } = useCRMStatus();
  const connectMutation = useConnectHubSpot();
  const disconnectMutation = useDisconnectHubSpot();
  const syncMutation = useCRMSync();

  const [showForm, setShowForm] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);

  const hsStatus = status?.hubspot;
  const isConnected = hsStatus?.connected ?? false;

  const handleConnect = useCallback(() => {
    if (!apiKey.trim()) return;
    connectMutation.mutate(
      { api_key: apiKey },
      {
        onSuccess: () => {
          setShowForm(false);
          setApiKey("");
        },
      }
    );
  }, [apiKey, connectMutation]);

  const handleDisconnect = useCallback(() => {
    disconnectMutation.mutate();
  }, [disconnectMutation]);

  const handleSync = useCallback(() => {
    syncMutation.mutate({ crm_platform: "hubspot" });
  }, [syncMutation]);

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-sm">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#FF7A59]/10">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
              <path
                d="M17.5 8.2V5.8c.6-.3 1-1 1-1.7 0-1.1-.9-2-2-2s-2 .9-2 2c0 .7.4 1.4 1 1.7v2.4c-1.1.2-2 .7-2.8 1.5l-6.4-5C6.4 4.4 6.5 4.1 6.5 3.8c0-1.2-1-2.2-2.2-2.2S2 2.6 2 3.8s1 2.2 2.2 2.2c.3 0 .6-.1.8-.2l6.3 4.9c-.5.8-.8 1.7-.8 2.8 0 2.9 2.3 5.2 5.2 5.2.6 0 1.2-.1 1.8-.3l2 2c-.1.2-.2.4-.2.7 0 .8.7 1.5 1.5 1.5s1.5-.7 1.5-1.5-.7-1.5-1.5-1.5c-.3 0-.5.1-.7.2l-2-2c.7-.9 1.1-2 1.1-3.2 0-2.6-1.9-4.7-4.2-5.2zm-1 8.4c-1.8 0-3.2-1.4-3.2-3.2s1.4-3.2 3.2-3.2 3.2 1.4 3.2 3.2-1.4 3.2-3.2 3.2z"
                fill="#FF7A59"
              />
            </svg>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">
              HubSpot
            </h3>
            <p className="text-xs text-[var(--text-muted)]">
              Contact & deal management
            </p>
          </div>
        </div>
        <ConnectionBadge connected={isConnected} />
      </div>

      {/* Connected state */}
      {isConnected && (
        <div className="mt-4 space-y-3">
          {hsStatus?.connected_at && (
            <div className="flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
              <Clock size={12} />
              Connected {formatDateTime(hsStatus.connected_at)}
            </div>
          )}
          {status?.last_sync_at && (
            <div className="flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
              <RefreshCw size={12} />
              Last synced {formatDateTime(status.last_sync_at)}
            </div>
          )}
          <div className="flex items-center gap-2 pt-1">
            <button
              onClick={handleSync}
              disabled={syncMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
            >
              <RefreshCw
                size={12}
                className={cn(syncMutation.isPending && "animate-spin")}
              />
              {syncMutation.isPending ? "Syncing..." : "Sync Now"}
            </button>
            <button
              onClick={handleDisconnect}
              disabled={disconnectMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 transition-colors hover:bg-red-50 disabled:opacity-50"
            >
              <Unlink size={12} />
              Disconnect
            </button>
          </div>
        </div>
      )}

      {/* Not connected state */}
      {!isConnected && !showForm && (
        <div className="mt-4">
          <button
            onClick={() => setShowForm(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)]"
          >
            <Link2 size={12} />
            Connect
          </button>
        </div>
      )}

      {/* Connect form */}
      {!isConnected && showForm && (
        <div className="mt-4 space-y-3">
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-[var(--text-secondary)]">
              API Key
            </label>
            <div className="relative">
              <input
                type={showKey ? "text" : "password"}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="Enter HubSpot private app API key"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 pr-9 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--primary)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]"
              />
              <button
                type="button"
                onClick={() => setShowKey(!showKey)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--text-muted)] hover:text-[var(--text-secondary)]"
              >
                {showKey ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleConnect}
              disabled={connectMutation.isPending || !apiKey.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
            >
              <Check size={12} />
              {connectMutation.isPending ? "Connecting..." : "Connect"}
            </button>
            <button
              onClick={() => {
                setShowForm(false);
                setApiKey("");
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)]"
            >
              <X size={12} />
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Reddit Card ─────────────────────────────────────────────

function RedditCard() {
  // In a full implementation, these would come from org.icp_config or a dedicated config
  const configuredSubreddits = ["SaaS", "startups", "webdev", "DevOps"];
  const configuredKeywords = [
    "looking for",
    "recommend",
    "alternative to",
    "need help with",
  ];

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-sm">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#FF4500]/10">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" fill="#FF4500" />
              <circle cx="9" cy="11" r="1.5" fill="white" />
              <circle cx="15" cy="11" r="1.5" fill="white" />
              <path
                d="M8.5 14.5c0 0 1.5 2 3.5 2s3.5-2 3.5-2"
                stroke="white"
                strokeWidth="1.2"
                strokeLinecap="round"
              />
              <circle cx="18" cy="5" r="1.5" fill="#FF4500" stroke="#FF4500" />
              <path
                d="M14.5 3.5L18 5"
                stroke="#FF4500"
                strokeWidth="1.2"
                strokeLinecap="round"
              />
            </svg>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">
              Reddit
            </h3>
            <p className="text-xs text-[var(--text-muted)]">
              Social signal capture
            </p>
          </div>
        </div>
        <ConnectionBadge connected={true} />
      </div>

      {/* Subreddits */}
      <div className="mt-4 space-y-2.5">
        <div>
          <p className="mb-1.5 text-xs font-medium text-[var(--text-secondary)]">
            Subreddits
          </p>
          <div className="flex flex-wrap gap-1.5">
            {configuredSubreddits.map((sub) => (
              <span
                key={sub}
                className="inline-flex items-center rounded-md bg-[#FF4500]/10 px-2 py-0.5 text-xs font-medium text-[#FF4500]"
              >
                r/{sub}
              </span>
            ))}
          </div>
        </div>

        {/* Keywords */}
        <div>
          <p className="mb-1.5 text-xs font-medium text-[var(--text-secondary)]">
            Keywords
          </p>
          <div className="flex flex-wrap gap-1.5">
            {configuredKeywords.map((kw) => (
              <span
                key={kw}
                className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-[var(--text-secondary)]"
              >
                {kw}
              </span>
            ))}
          </div>
        </div>

        <button
          onClick={() =>
            toast.info("Update Reddit targeting from Settings > ICP Configuration.")
          }
          className="mt-1 inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)]"
        >
          <Settings2 size={12} />
          Edit Configuration
        </button>
      </div>
    </div>
  );
}

// ── LinkedIn Card ───────────────────────────────────────────

function LinkedInCard() {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-sm">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#0A66C2]/10">
            <Linkedin size={24} className="text-[#0A66C2]" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-[var(--text-primary)]">
              LinkedIn
            </h3>
            <p className="text-xs text-[var(--text-muted)]">
              Professional network signals
            </p>
          </div>
        </div>
        <span className="inline-flex items-center rounded-full bg-amber-500/10 px-2.5 py-1 text-xs font-semibold text-amber-600">
          Coming Soon
        </span>
      </div>

      <div className="mt-4">
        <p className="text-xs leading-relaxed text-[var(--text-muted)]">
          LinkedIn signal capture via browser extension is on our roadmap.
          Automatically detect buying signals from LinkedIn activity, profile
          changes, and company updates to enrich your sales intelligence
          pipeline.
        </p>
        <button
          onClick={() =>
            toast.error(
              "LinkedIn capture requires the browser extension and OAuth credentials before it can be activated."
            )
          }
          className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-xs font-medium text-amber-700 transition-colors hover:bg-amber-100"
        >
          <Link2 size={12} />
          Request Access
        </button>
      </div>
    </div>
  );
}

// ── Main Page ───────────────────────────────────────────────

export default function IntegrationsPage() {
  const { data: status, isLoading: statusLoading, isError: statusError } = useIntegrationStatuses();

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex items-center gap-3">
        <div className="heat-gradient flex h-10 w-10 items-center justify-center rounded-lg text-[var(--ink)]">
          <Puzzle size={20} />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Integrations
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Connect your tools to unify sales intelligence
          </p>
        </div>
      </div>

      <div className="ember-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-[var(--text-primary)]">AI Capability Matrix</h2>
            <p className="text-sm text-[var(--text-secondary)]">
              Credential-gated features stay wired and become active when env keys are supplied.
            </p>
          </div>
          {status?.summary && (
            <span className="rounded-full bg-[var(--primary)]/10 px-3 py-1 text-xs font-semibold text-[var(--primary)]">
              {status.summary.configured_count}/{status.summary.total_count} configured
            </span>
          )}
        </div>
        {statusLoading && <div className="mt-5 ember-card h-32 animate-pulse" />}
        {statusError && (
          <div className="mt-5 rounded-lg border border-[var(--danger)]/40 bg-[var(--danger)]/5 p-4 text-sm text-[var(--danger)]">
            Could not load integration status. Check the API connection and try again.
          </div>
        )}
        <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {(status?.integrations ?? []).map((item) => (
            <div
              key={item.key}
              className={cn(
                "rounded-lg border p-4",
                item.configured
                  ? "border-[var(--success)]/30 bg-[var(--success)]/5"
                  : "coming-soon"
              )}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">{item.name}</h3>
                  <p className="mt-1 text-xs leading-5 text-[var(--text-secondary)]">{item.description}</p>
                </div>
                <span className={cn(
                  "shrink-0 rounded-full px-2 py-1 text-[10px] font-semibold uppercase",
                  item.configured ? "bg-[var(--success)] text-white" : "bg-[var(--accent)]/25 text-[var(--warning)]"
                )}>
                  {item.configured ? "Active" : "Soon"}
                </span>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {item.required_env.map((envKey) => (
                  <span key={envKey} className="rounded bg-[var(--panel)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-secondary)]">
                    {envKey}
                  </span>
                ))}
              </div>
              {!item.configured && item.coming_soon_message && (
                <p className="mt-3 text-xs leading-5 text-[var(--text-muted)]">{item.coming_soon_message}</p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* CRM section */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[var(--text-muted)]">
          CRM Integrations
        </h2>
        <div className="grid gap-4 lg:grid-cols-2">
          <SalesforceCard />
          <HubSpotCard />
        </div>
      </div>

      {/* Signal sources section */}
      <div>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[var(--text-muted)]">
          Signal Sources
        </h2>
        <div className="grid gap-4 lg:grid-cols-2">
          <RedditCard />
          <LinkedInCard />
        </div>
      </div>
    </div>
  );
}
