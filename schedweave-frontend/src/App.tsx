import { AppShell } from "@/components/layout/AppShell";
import { PageRenderer } from "@/components/PageRenderer";
import { useAuthState } from "@/hooks/useAuthState";
import { usePageNavigation } from "@/hooks/usePageNavigation";
import { LoginPage } from "@/pages/login/LoginPage";

function App() {
  const { user, login, logout } = useAuthState();
  const { page, allowedPages, redirectedFrom, setPage, resetToLogin } =
    usePageNavigation(user);

  const handleLogout = () => {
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
      onSelectPage={setPage}
      onLogout={handleLogout}
    >
      <PageRenderer
        page={page}
        role={user.role}
        allowedPages={allowedPages}
        onNavigate={setPage}
      />
    </AppShell>
  );
}

export default App;
