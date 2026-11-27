import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { SidebarNavGroup } from "@/components/layout/SidebarNavGroup";
import { NAV_GROUPS } from "@/config/navigation";
import type { PageId } from "@/types/navigation";
import { cn } from "@/utils/cn";

type SidebarProps = {
  activePage: PageId;
  allowedPages: readonly PageId[];
  collapsed: boolean;
  mobileOpen: boolean;
  onSelectPage: (page: PageId) => void;
  onToggleCollapsed: () => void;
};

export function Sidebar({
  activePage,
  allowedPages,
  collapsed,
  mobileOpen,
  onSelectPage,
  onToggleCollapsed,
}: SidebarProps) {
  return (
    <aside
      className={cn(
        "sidebar",
        collapsed && "collapsed",
        mobileOpen && "mobile-open",
      )}
    >
      <div className="logo">
        <img src="/assets/prmsu-seal.png" />
        {!collapsed && (
          <span>
            <strong>SchedWeave</strong>
            <small>PRMSU Sta. Cruz</small>
          </span>
        )}
      </div>
      <nav>
        {NAV_GROUPS.map((group) => (
          <SidebarNavGroup
            key={group.section}
            group={group}
            allowedPages={allowedPages}
            activePage={activePage}
            collapsed={collapsed}
            onSelectPage={onSelectPage}
          />
        ))}
      </nav>
      <div className="sidebar-bottom">
        <button onClick={onToggleCollapsed}>
          {collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}{" "}
          {!collapsed && <span>Collapse sidebar</span>}
        </button>
      </div>
    </aside>
  );
}
