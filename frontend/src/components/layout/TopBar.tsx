import { useState, useRef, useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Bell, Sun, Moon, Menu, User as UserIcon, Settings, LogOut } from "lucide-react";
import { cn, getInitials } from "@/lib/utils";
import { useAuthStore } from "@/stores/authStore";
import { useUiStore } from "@/stores/uiStore";
import { useAuth } from "@/hooks/useAuth";
import {
  getDemoNotifications,
  markDemoNotificationRead,
  type DemoNotification,
} from "@/lib/demoData";

const routeTitles: Record<string, string> = {
  "/": "Dashboard",
  "/signals": "Signals",
  "/intelligence": "Intelligence",
  "/playbooks": "Playbooks",
  "/network": "Prospect Network",
  "/engagement": "Engagement Queue",
  "/analytics": "Analytics",
  "/integrations": "Integrations",
  "/team": "Team",
  "/billing": "Billing",
  "/settings": "Settings",
};

interface TopBarProps {
  onMobileMenuOpen: () => void;
}

export function TopBar({ onMobileMenuOpen }: TopBarProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const theme = useUiStore((s) => s.theme);
  const setTheme = useUiStore((s) => s.setTheme);
  const { logout } = useAuth();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notifications, setNotifications] = useState<DemoNotification[]>(() =>
    getDemoNotifications()
  );
  const dropdownRef = useRef<HTMLDivElement>(null);
  const notificationsRef = useRef<HTMLDivElement>(null);

  const pageTitle = routeTitles[location.pathname] || "Foresignal";

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node)
      ) {
        setDropdownOpen(false);
      }
      if (
        notificationsRef.current &&
        !notificationsRef.current.contains(event.target as Node)
      ) {
        setNotificationsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const toggleDarkMode = () => {
    setTheme(theme === "dark" ? "light" : "dark");
  };

  const unreadCount = notifications.filter((item) => !item.read).length;

  const handleNotificationClick = (notification: DemoNotification) => {
    markDemoNotificationRead(notification.id);
    setNotifications(getDemoNotifications());
    setNotificationsOpen(false);
    navigate(notification.href);
  };

  return (
    <header className="flex h-16 shrink-0 items-center gap-4 border-b border-[var(--border)] bg-[var(--card)]/95 px-4 backdrop-blur lg:px-6">
      <button
        onClick={onMobileMenuOpen}
        className="rounded-md p-2 text-[var(--text-secondary)] hover:bg-[var(--panel)] lg:hidden"
      >
        <Menu size={20} />
      </button>

      <h1 className="text-lg font-semibold text-[var(--text-primary)]">
        {pageTitle}
      </h1>

      <div className="flex-1" />

      {/* Notification bell */}
      <div className="relative" ref={notificationsRef}>
        <button
          onClick={() => setNotificationsOpen((prev) => !prev)}
          className="relative rounded-md p-2 text-[var(--text-secondary)] hover:bg-[var(--panel)]"
          title="Notifications"
        >
          <Bell size={20} />
          {unreadCount > 0 && (
            <span className="absolute right-1 top-1 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-semibold text-white">
              {unreadCount}
            </span>
          )}
        </button>

        {notificationsOpen && (
          <div className="absolute right-0 top-full z-20 mt-2 w-80 overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-lg">
            <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3">
              <div>
                <p className="text-sm font-semibold text-[var(--text-primary)]">
                  Notifications
                </p>
                <p className="text-xs text-[var(--text-secondary)]">
                  Demo activity for this workspace
                </p>
              </div>
              <button
                onClick={() => {
                  notifications.forEach((item) => markDemoNotificationRead(item.id));
                  setNotifications(getDemoNotifications());
                }}
                className="text-xs font-medium text-[var(--primary)] hover:underline"
              >
                Mark all read
              </button>
            </div>
            <div className="max-h-96 overflow-y-auto">
              {notifications.map((notification) => (
                <button
                  key={notification.id}
                  onClick={() => handleNotificationClick(notification)}
                  className={cn(
                    "flex w-full flex-col items-start gap-1 border-b border-[var(--border)] px-4 py-3 text-left last:border-b-0 hover:bg-[var(--panel)]",
                    !notification.read && "bg-[var(--primary)]/5"
                  )}
                >
                  <div className="flex w-full items-center justify-between gap-3">
                    <span className="text-sm font-medium text-[var(--text-primary)]">
                      {notification.title}
                    </span>
                    {!notification.read && (
                      <span className="h-2 w-2 rounded-full bg-[var(--primary)]" />
                    )}
                  </div>
                  <span className="text-xs text-[var(--text-secondary)]">
                    {notification.message}
                  </span>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {new Date(notification.created_at).toLocaleString("en-US", {
                      month: "short",
                      day: "numeric",
                      hour: "numeric",
                      minute: "2-digit",
                    })}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Dark/Light mode toggle */}
      <button
        onClick={toggleDarkMode}
        className="rounded-md p-2 text-[var(--text-secondary)] hover:bg-[var(--panel)]"
        title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
      >
        {theme === "dark" ? <Sun size={20} /> : <Moon size={20} />}
      </button>

      {/* User dropdown */}
      <div className="relative" ref={dropdownRef}>
        <button
          onClick={() => setDropdownOpen((prev) => !prev)}
          className="flex items-center gap-2 rounded-md p-1.5 hover:bg-[var(--panel)]"
        >
          <div className="heat-gradient flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold text-[var(--ink)]">
            {user?.display_name || user?.full_name ? getInitials(user.display_name || user.full_name!) : "U"}
          </div>
        </button>

        {dropdownOpen && (
          <div className="absolute right-0 top-full mt-2 w-56 rounded-lg border border-[var(--border)] bg-[var(--card)] py-1 shadow-lg">
            <div className="border-b border-[var(--border)] px-4 py-3">
              <p className="text-sm font-medium text-[var(--text-primary)]">
                {user?.display_name || user?.full_name || "User"}
              </p>
              <p className="text-xs text-[var(--text-secondary)]">
                {user?.email || ""}
              </p>
            </div>
            <button
              onClick={() => {
                setDropdownOpen(false);
                navigate("/settings");
              }}
              className={cn(
                "flex w-full items-center gap-3 px-4 py-2 text-sm text-[var(--text-secondary)]",
                "hover:bg-[var(--panel)] hover:text-[var(--text-primary)]"
              )}
            >
              <UserIcon size={16} />
              Profile
            </button>
            <button
              onClick={() => {
                setDropdownOpen(false);
                navigate("/settings");
              }}
              className={cn(
                "flex w-full items-center gap-3 px-4 py-2 text-sm text-[var(--text-secondary)]",
                "hover:bg-[var(--panel)] hover:text-[var(--text-primary)]"
              )}
            >
              <Settings size={16} />
              Settings
            </button>
            <div className="border-t border-[var(--border)]">
              <button
                onClick={() => {
                  setDropdownOpen(false);
                  logout();
                }}
                className={cn(
                  "flex w-full items-center gap-3 px-4 py-2 text-sm text-[var(--danger)]",
                  "hover:bg-[var(--danger)]/10"
                )}
              >
                <LogOut size={16} />
                Sign out
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
  );
}
