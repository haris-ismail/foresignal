import { Link, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Activity,
  Inbox,
  BarChart3,
  Plug,
  Users,
  CreditCard,
  Settings,
  LogOut,
  ChevronLeft,
  X,
  BrainCircuit,
  Workflow,
  Network,
} from "lucide-react";
import { cn, getInitials } from "@/lib/utils";
import { ROUTES } from "@/lib/constants";
import { useAuthStore } from "@/stores/authStore";
import { useAuth } from "@/hooks/useAuth";

interface NavItem {
  label: string;
  href: string;
  icon: React.ReactNode;
  badge?: number;
}

const navItems: NavItem[] = [
  { label: "Dashboard", href: ROUTES.dashboard, icon: <LayoutDashboard size={20} /> },
  { label: "Signals", href: ROUTES.signals, icon: <Activity size={20} /> },
  { label: "Intelligence", href: ROUTES.intelligence, icon: <BrainCircuit size={20} /> },
  { label: "Playbooks", href: ROUTES.playbooks, icon: <Workflow size={20} /> },
  { label: "Network", href: ROUTES.network, icon: <Network size={20} /> },
  { label: "Engagement Queue", href: ROUTES.engagement, icon: <Inbox size={20} />, badge: 0 },
  { label: "Analytics", href: ROUTES.analytics, icon: <BarChart3 size={20} /> },
  { label: "Integrations", href: ROUTES.integrations, icon: <Plug size={20} /> },
  { label: "Team", href: ROUTES.team, icon: <Users size={20} /> },
  { label: "Billing", href: ROUTES.billing, icon: <CreditCard size={20} /> },
  { label: "Settings", href: ROUTES.settings, icon: <Settings size={20} /> },
];

interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onToggleCollapse: () => void;
  onCloseMobile: () => void;
}

export function Sidebar({
  collapsed,
  mobileOpen,
  onToggleCollapse,
  onCloseMobile,
}: SidebarProps) {
  const location = useLocation();
  const user = useAuthStore((s) => s.user);
  const org = useAuthStore((s) => s.org);
  const { logout } = useAuth();

  return (
    <aside
      className={cn(
        "fixed inset-y-0 left-0 z-50 flex flex-col bg-[var(--sidebar)] text-white transition-all duration-300 lg:static",
        collapsed ? "w-[68px]" : "w-64",
        mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
      )}
    >
      {/* Logo */}
      <div className="flex h-16 items-center justify-between px-4">
        {!collapsed && (
          <Link to="/" className="flex items-center gap-2">
            <div className="heat-gradient flex h-8 w-8 items-center justify-center rounded-lg text-sm font-bold text-[var(--ink)]">
              S
            </div>
            <span className="text-lg font-semibold tracking-tight">
              Foresignal
            </span>
          </Link>
        )}
        {collapsed && (
          <Link
            to="/"
            className="heat-gradient mx-auto flex h-8 w-8 items-center justify-center rounded-lg text-sm font-bold text-[var(--ink)]"
          >
            S
          </Link>
        )}
        <button
          onClick={onToggleCollapse}
          className="hidden rounded-md p-1 text-[var(--sidebar-muted)] hover:bg-[var(--sidebar-hover)] hover:text-white lg:block"
        >
          <ChevronLeft
            size={18}
            className={cn("transition-transform", collapsed && "rotate-180")}
          />
        </button>
        <button
          onClick={onCloseMobile}
          className="rounded-md p-1 text-[var(--sidebar-muted)] hover:bg-[var(--sidebar-hover)] hover:text-white lg:hidden"
        >
          <X size={20} />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 px-3 py-4">
        {navItems.map((item) => {
          const isActive =
            item.href === "/"
              ? location.pathname === "/"
              : location.pathname.startsWith(item.href);

          return (
            <Link
              key={item.href}
              to={item.href}
              onClick={onCloseMobile}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-[var(--primary)] text-white shadow-[0_10px_25px_rgba(255,91,46,0.26)]"
                  : "text-[var(--sidebar-muted)] hover:bg-[var(--sidebar-hover)] hover:text-white"
              )}
            >
              {item.icon}
              {!collapsed && (
                <span className="flex-1">{item.label}</span>
              )}
              {!collapsed && item.badge !== undefined && item.badge > 0 && (
                  <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-[var(--primary)] px-1.5 text-xs font-semibold text-white">
                  {item.badge > 99 ? "99+" : item.badge}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* User section */}
      <div className="border-t border-white/10 p-3">
        <div
          className={cn(
            "flex items-center gap-3 rounded-lg px-3 py-2",
            collapsed && "justify-center px-0"
          )}
        >
          <div className="heat-gradient flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold text-[var(--ink)]">
            {user?.display_name || user?.full_name ? getInitials(user.display_name || user.full_name!) : "U"}
          </div>
          {!collapsed && (
            <div className="flex-1 overflow-hidden">
              <p className="truncate text-sm font-medium text-white">
                {user?.display_name || user?.full_name || "User"}
              </p>
              <div className="flex items-center gap-2">
                <p className="truncate text-xs text-[var(--sidebar-muted)]">
                  {org?.name || "Organization"}
                </p>
                {org?.plan && (
                  <span className="inline-flex items-center rounded-full bg-white/10 px-1.5 py-0.5 text-[10px] font-medium uppercase text-[var(--sidebar-muted)]">
                    {org.plan}
                  </span>
                )}
              </div>
            </div>
          )}
          {!collapsed && (
            <button
              onClick={logout}
              className="rounded-md p-1.5 text-[var(--sidebar-muted)] hover:bg-[var(--sidebar-hover)] hover:text-white"
              title="Sign out"
            >
              <LogOut size={16} />
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
