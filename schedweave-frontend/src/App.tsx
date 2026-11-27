import { useCallback, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { PageRenderer } from "@/components/PageRenderer";
import { useAuthState } from "@/hooks/useAuthState";
import { usePageNavigation } from "@/hooks/usePageNavigation";
import { getSelectedTermId, setSelectedTermId } from "@/lib/apiClient";
import { LoginPage } from "@/pages/login/LoginPage";

function App() {
  const { user, login, logout } = useAuthState();
  const { page, allowedPages, redirectedFrom, setPage, resetToLogin } =
    usePageNavigation(user);
  const [selectedTermId, setTermIdState] = useState<number | null>(() =>
    getSelectedTermId(),
  );

  const handleSelectTerm = useCallback((termId: number | null) => {
    setSelectedTermId(termId);
    setTermIdState(termId);
  }, []);

  const handleLogout = () => {
    handleSelectTerm(null);
    resetToLogin();
    logout();
  };

  if (!user || !page) {
    return <LoginPage onLogin={login} redirectedFrom={redirectedFrom} />;
  }

  return (
    <AppShell
      activePage={page}
      allowedPages={allowedPages}
      user={user}
      selectedTermId={selectedTermId}
      onSelectTerm={handleSelectTerm}
      onSelectPage={setPage}
      onLogout={handleLogout}
    >
      <PageRenderer
        key={`${page}-${selectedTermId ?? "active"}`}
        page={page}
        role={user.role}
        allowedPages={allowedPages}
        onNavigate={setPage}
      />
    </AppShell>
  );
}

export default App;
