import { useEffect, useState } from "react";
import { Bell, ChevronDown, LogOut, Menu, Search } from "lucide-react";
import { fetchTerms } from "@/api/terms";
import type { AuthUser } from "@/types/auth";

type TopbarProps = {
  user: AuthUser;
  onOpenMobile: () => void;
  onLogout: () => void;
};

export function Topbar({ user, onOpenMobile, onLogout }: TopbarProps) {
  const [activeTermLabel, setActiveTermLabel] = useState(
    "AY 2026–2027 · 1st Semester",
  );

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
        // Keep default display label if request fails.
      });
    return () => {
      cancelled = true;
    };
  }, []);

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
      <div className="top-actions">
        <button type="button" className="icon-btn" aria-label="Search">
          <Search size={18} />
        </button>
        <button
          type="button"
          className="icon-btn bell"
          aria-label="Notifications"
        >
          <Bell size={18} />
          <i />
        </button>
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
