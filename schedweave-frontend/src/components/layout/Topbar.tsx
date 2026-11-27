import { useEffect, useState } from "react";
import { Bell, ChevronDown, LogOut, Menu, Search } from "lucide-react";
import {
  fetchNotifications,
  markNotificationRead,
  type ApiNotification,
} from "@/api/dashboard";
import { fetchTerms } from "@/api/terms";
import type { AuthUser } from "@/types/auth";

type TopbarProps = {
  user: AuthUser;
  onOpenMobile: () => void;
  onLogout: () => void;
};

export function Topbar({ user, onOpenMobile, onLogout }: TopbarProps) {
  const [activeTermLabel, setActiveTermLabel] = useState("Loading term…");
  const [notifications, setNotifications] = useState<ApiNotification[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchTerms()
      .then((terms) => {
        if (cancelled) return;
        const active = terms.find((t) => t.is_active) ?? terms[0];
        if (active) {
          setActiveTermLabel(`${active.label} · ${active.semester}`);
        }
      })
      .catch(() => {
        if (!cancelled) setActiveTermLabel("No active term");
      });

    fetchNotifications()
      .then((items) => {
        if (!cancelled) setNotifications(items);
      })
      .catch(() => {
        if (!cancelled) setNotifications([]);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const unreadCount = notifications.filter((n) => n.status !== "Read").length;

  const handleMarkRead = async (id: number) => {
    try {
      await markNotificationRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, status: "Read" } : n)),
      );
    } catch {
      // ignore transient error
    }
  };

  return (
    <header className="topbar">
      <button
        type="button"
        className="menu-btn"
        onClick={onOpenMobile}
        aria-label="Open navigation"
      >
        <Menu size={20} />
      </button>
      <div className="term-context">
        <span>Active term</span>
        <strong>{activeTermLabel}</strong>
        <ChevronDown size={14} />
      </div>
      <div className="top-actions" style={{ position: "relative" }}>
        <button type="button" className="icon-btn" aria-label="Search">
          <Search size={18} />
        </button>
        <button
          type="button"
          className={unreadCount > 0 ? "icon-btn bell" : "icon-btn"}
          aria-label="Notifications"
          onClick={() => setShowNotifs((prev) => !prev)}
        >
          <Bell size={18} />
          {unreadCount > 0 && <i />}
        </button>
        {showNotifs && (
          <div
            className="card"
            style={{
              position: "absolute",
              top: "48px",
              right: "48px",
              width: "320px",
              zIndex: 50,
              padding: "14px",
              boxShadow: "0 12px 32px rgba(15, 23, 42, 0.16)",
            }}
          >
            <div className="card-head" style={{ marginBottom: "10px" }}>
              <strong>Notifications ({unreadCount} unread)</strong>
              <button
                type="button"
                className="link"
                onClick={() => setShowNotifs(false)}
              >
                Close
              </button>
            </div>
            {notifications.length === 0 ? (
              <small>No notifications for your account.</small>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                {notifications.map((n) => (
                  <button
                    key={n.id}
                    type="button"
                    onClick={() => handleMarkRead(n.id)}
                    style={{
                      textAlign: "left",
                      padding: "8px 10px",
                      borderRadius: "8px",
                      background:
                        n.status === "Read" ? "transparent" : "rgba(37,99,235,0.06)",
                      border: "1px solid var(--border, #e2e8f0)",
                      cursor: "pointer",
                    }}
                  >
                    <strong style={{ display: "block", fontSize: "13px" }}>
                      {n.subject}
                    </strong>
                    <small style={{ display: "block", opacity: 0.78 }}>
                      {n.body}
                    </small>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        <div className="role-switch user-identity">
          <span className="avatar">{user.avatar}</span>
          <div className="user-meta">
            <strong>{user.role}</strong>
            <small>{user.email}</small>
          </div>
        </div>
        <button
          type="button"
          className="icon-btn"
          title="Sign out"
          aria-label="Sign out"
          onClick={onLogout}
        >
          <LogOut size={18} />
        </button>
      </div>
    </header>
  );
}
