import { useEffect, useState } from "react";
import { Bell, CalendarDays, ChevronDown, LogOut, Menu, Search, X } from "lucide-react";
import {
  fetchGlobalSearch,
  fetchNotifications,
  markNotificationRead,
  type ApiNotification,
  type ApiSearchResult,
} from "@/api/dashboard";
import { fetchTerms, type ApiTerm } from "@/api/terms";
import { Badge } from "@/components/ui/Badge";
import type { AuthUser } from "@/types/auth";
import type { PageId } from "@/types/navigation";

type TopbarProps = {
  user: AuthUser;
  selectedTermId: number | null;
  onSelectTerm: (termId: number | null) => void;
  onSelectPage: (page: PageId) => void;
  onOpenMobile: () => void;
  onLogout: () => void;
};

export function Topbar({
  user,
  selectedTermId,
  onSelectTerm,
  onSelectPage,
  onOpenMobile,
  onLogout,
}: TopbarProps) {
  const [terms, setTerms] = useState<ApiTerm[]>([]);
  const [showTermMenu, setShowTermMenu] = useState(false);

  const [notifications, setNotifications] = useState<ApiNotification[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);

  const [showSearch, setShowSearch] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<ApiSearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchTerms()
      .then((list) => {
        if (cancelled) return;
        setTerms(list);
      })
      .catch(() => {
        if (!cancelled) setTerms([]);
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
  }, [selectedTermId]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setShowSearch((prev) => !prev);
        setShowTermMenu(false);
        setShowNotifs(false);
      } else if (e.key === "Escape") {
        setShowSearch(false);
        setShowTermMenu(false);
        setShowNotifs(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (!showSearch) return;
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      setSearchResults([]);
      return;
    }
    let cancelled = false;
    setSearching(true);
    const timer = window.setTimeout(() => {
      fetchGlobalSearch(trimmed)
        .then((res) => {
          if (!cancelled) setSearchResults(res.results);
        })
        .catch(() => {
          if (!cancelled) setSearchResults([]);
        })
        .finally(() => {
          if (!cancelled) setSearching(false);
        });
    }, 180);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [searchQuery, showSearch, selectedTermId]);

  const currentTerm =
    terms.find((t) => t.id === selectedTermId) ??
    terms.find((t) => t.is_active) ??
    terms[0] ??
    null;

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
    <>
      <header className="topbar">
        <button
          type="button"
          className="menu-btn"
          onClick={onOpenMobile}
          aria-label="Open navigation"
        >
          <Menu size={20} />
        </button>

        <div style={{ position: "relative" }}>
          <button
            type="button"
            className="term-context"
            aria-expanded={showTermMenu}
            aria-label="Switch academic term"
            onClick={() => {
              setShowTermMenu((prev) => !prev);
              setShowNotifs(false);
            }}
            style={{ cursor: "pointer", background: "transparent", border: "none" }}
          >
            <span>{currentTerm?.is_active ? "Active term" : "Selected term"}</span>
            <strong>
              {currentTerm
                ? `${currentTerm.label} · ${currentTerm.semester}`
                : "Loading term…"}
            </strong>
            <ChevronDown size={14} />
          </button>

          {showTermMenu && (
            <div
              className="card"
              style={{
                position: "absolute",
                top: "44px",
                left: 0,
                width: "320px",
                zIndex: 50,
                padding: "12px",
                boxShadow: "0 12px 32px rgba(15, 23, 42, 0.16)",
              }}
            >
              <div className="card-head" style={{ marginBottom: "8px" }}>
                <strong>Switch term context</strong>
                <button
                  type="button"
                  className="link"
                  onClick={() => setShowTermMenu(false)}
                >
                  Close
                </button>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                {terms.map((t) => {
                  const isSelected = currentTerm?.id === t.id;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => {
                        onSelectTerm(t.id);
                        setShowTermMenu(false);
                      }}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: "8px",
                        textAlign: "left",
                        padding: "8px 10px",
                        borderRadius: "8px",
                        border: isSelected
                          ? "1px solid var(--brand, #2563eb)"
                          : "1px solid var(--border, #e2e8f0)",
                        background: isSelected
                          ? "rgba(37, 99, 235, 0.08)"
                          : "transparent",
                        cursor: "pointer",
                      }}
                    >
                      <span style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                        <CalendarDays size={15} />
                        <span>
                          <strong style={{ display: "block", fontSize: "13px" }}>
                            {t.label}
                          </strong>
                          <small style={{ display: "block", opacity: 0.78 }}>
                            {t.semester}
                          </small>
                        </span>
                      </span>
                      {t.is_active ? (
                        <Badge tone="success">Active</Badge>
                      ) : t.is_archived ? (
                        <Badge tone="neutral">Archived</Badge>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <div className="top-actions" style={{ position: "relative" }}>
          <button
            type="button"
            className="icon-btn"
            aria-label="Global search (Ctrl+K)"
            title="Search courses, faculty, rooms, sections (Ctrl+K)"
            onClick={() => {
              setShowSearch(true);
              setShowTermMenu(false);
              setShowNotifs(false);
            }}
          >
            <Search size={18} />
          </button>
          <button
            type="button"
            className={unreadCount > 0 ? "icon-btn bell" : "icon-btn"}
            aria-label="Notifications"
            onClick={() => {
              setShowNotifs((prev) => !prev);
              setShowTermMenu(false);
            }}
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

      {showSearch && (
        <div className="modal-backdrop" onMouseDown={() => setShowSearch(false)}>
          <div
            className="modal"
            style={{ maxWidth: "560px" }}
            onMouseDown={(e) => e.stopPropagation()}
          >
            <div className="card-head" style={{ marginBottom: "10px" }}>
              <div>
                <h2>Global search</h2>
                <p>
                  Searching encrypted PostgreSQL records for{" "}
                  {currentTerm ? `${currentTerm.label} · ${currentTerm.semester}` : "active term"}
                </p>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setShowSearch(false)}
                aria-label="Close search"
              >
                <X size={18} />
              </button>
            </div>
            <div className="search" style={{ marginBottom: "12px" }}>
              <Search size={16} />
              <input
                autoFocus
                placeholder="Search courses, programs, sections, faculty, rooms, or terms..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <div style={{ maxHeight: "340px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "6px" }}>
              {searching ? (
                <small>Searching…</small>
              ) : searchQuery.trim().length === 0 ? (
                <small>Type a keyword (e.g., room, course, faculty name, section, or term).</small>
              ) : searchResults.length === 0 ? (
                <small>No matching records found for "{searchQuery}".</small>
              ) : (
                searchResults.map((item) => (
                  <button
                    key={`${item.kind}-${item.id}`}
                    type="button"
                    onClick={() => {
                      onSelectPage(item.page);
                      setShowSearch(false);
                      setSearchQuery("");
                    }}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: "12px",
                      textAlign: "left",
                      padding: "10px 12px",
                      borderRadius: "8px",
                      border: "1px solid var(--border, #e2e8f0)",
                      background: "transparent",
                      cursor: "pointer",
                    }}
                  >
                    <span>
                      <strong style={{ display: "block", fontSize: "13px" }}>
                        {item.title}
                      </strong>
                      <small style={{ display: "block", opacity: 0.78 }}>
                        {item.subtitle}
                      </small>
                    </span>
                    <Badge tone="blue">{item.kind}</Badge>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
