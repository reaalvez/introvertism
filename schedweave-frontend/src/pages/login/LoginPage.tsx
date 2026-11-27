import { LoginBrandPanel } from "@/pages/login/LoginBrandPanel";
import { LoginFormCard } from "@/pages/login/LoginFormCard";
import type { LoginCredentials } from "@/types/auth";
import type { PageId } from "@/types/navigation";

type LoginPageProps = {
  onLogin: (credentials: LoginCredentials) => Promise<void>;
  redirectedFrom?: PageId | null;
};

export function LoginPage({ onLogin, redirectedFrom }: LoginPageProps) {
  return (
    <main className="login-page">
      <LoginBrandPanel />
      <LoginFormCard onLogin={onLogin} redirectedFrom={redirectedFrom} />
    </main>
  );
}
