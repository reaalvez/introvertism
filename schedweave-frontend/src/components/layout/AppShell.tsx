import type { ReactNode } from "react";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";
import { useSidebarState } from "@/hooks/useSidebarState";
import type { AuthUser } from "@/types/auth";
import type { PageId } from "@/types/navigation";
import { cn } from "@/utils/cn";

type AppShellProps = {
  activePage: PageId;
  allowedPages: readonly PageId[];
  user: AuthUser;
  selectedTermId: number | null;
  onSelectTerm: (termId: number | null) => void;
  onSelectPage: (page: PageId) => void;
  onLogout: () => void;
  children: ReactNode;
};

export function AppShell({
  activePage,
  allowedPages,
  user,
  selectedTermId,
  onSelectTerm,
  onSelectPage,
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
          type="button"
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
          user={user}
          selectedTermId={selectedTermId}
          onSelectTerm={onSelectTerm}
          onSelectPage={handleSelectPage}
          onOpenMobile={openMobile}
          onLogout={onLogout}
        />
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
