import type { ReactNode } from "react";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";
import { useSidebarState } from "@/hooks/useSidebarState";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";
import { cn } from "@/utils/cn";

type AppShellProps = {
  activePage: PageId;
  allowedPages: readonly PageId[];
  role: Role;
  onSelectPage: (page: PageId) => void;
  onRoleChange: (role: Role) => void;
  onLogout: () => void;
  children: ReactNode;
};

export function AppShell({
  activePage,
  allowedPages,
  role,
  onSelectPage,
  onRoleChange,
  onLogout,
  children,
}: AppShellProps) {
  const { collapsed, mobileOpen, toggleCollapsed, openMobile, closeMobile } =
    useSidebarState();

  const handleSelectPage = (page: PageId) => {
    onSelectPage(page);
    closeMobile();
  };

  return (
    <div className="app-shell">
      {mobileOpen && (
        <button
          className="mobile-overlay"
          onClick={closeMobile}
          aria-label="Close navigation"
        />
      )}
      <Sidebar
        activePage={activePage}
        allowedPages={allowedPages}
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onSelectPage={handleSelectPage}
        onToggleCollapsed={toggleCollapsed}
      />
      <div className={cn("main-wrap", collapsed && "wide")}>
        <Topbar
          role={role}
          onOpenMobile={openMobile}
          onRoleChange={onRoleChange}
          onLogout={onLogout}
        />
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
