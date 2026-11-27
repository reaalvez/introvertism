import { Bell, ChevronDown, LogOut, Menu, Search } from "lucide-react";
import { Select } from "@/components/ui/Select";
import { ROLE_AVATARS, ROLES } from "@/config/roles";
import type { Role } from "@/types/role";

type TopbarProps = {
  role: Role;
  onOpenMobile: () => void;
  onRoleChange: (role: Role) => void;
  onLogout: () => void;
};

export function Topbar({
  role,
  onOpenMobile,
  onRoleChange,
  onLogout,
}: TopbarProps) {
  return (
    <header className="topbar">
      <button className="menu-btn" onClick={onOpenMobile}>
        <Menu size={20} />
      </button>
      <div className="term-context">
        <span>Active term</span>
        <strong>AY 2026–2027 · First Semester</strong>
        <ChevronDown size={14} />
      </div>
      <div className="top-actions">
        <button className="icon-btn">
          <Search size={18} />
        </button>
        <button className="icon-btn bell">
          <Bell size={18} />
          <i />
        </button>
        <div className="role-switch">
          <span className="avatar">{ROLE_AVATARS[role]}</span>
          <Select
            value={role}
            onChange={(value) => onRoleChange(value as Role)}
          >
            {ROLES.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </Select>
        </div>
        <button className="icon-btn" title="Sign out" onClick={onLogout}>
          <LogOut size={18} />
        </button>
      </div>
    </header>
  );
}
