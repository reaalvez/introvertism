import { AppShell } from "@/components/layout/AppShell";
import { PageRenderer } from "@/components/PageRenderer";
import { useAuthState } from "@/hooks/useAuthState";
import { usePageNavigation } from "@/hooks/usePageNavigation";
import { LoginPage } from "@/pages/login/LoginPage";

function App() {
  const { loggedIn, role, setRole, login, logout } = useAuthState();
  const { page, allowedPages, setPage } = usePageNavigation(role);

  if (!loggedIn) {
    return <LoginPage onLogin={login} />;
  }

  return (
    <AppShell
      activePage={page}
      allowedPages={allowedPages}
      role={role}
      onSelectPage={setPage}
      onRoleChange={setRole}
      onLogout={logout}
    >
      <PageRenderer page={page} onNavigate={setPage} />
    </AppShell>
  );
}

export default App;
