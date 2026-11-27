import { LoginBrandPanel } from "@/pages/login/LoginBrandPanel";
import { LoginFormCard } from "@/pages/login/LoginFormCard";
import type { Role } from "@/types/role";

type LoginPageProps = {
  onLogin: (role: Role) => void;
};

export function LoginPage({ onLogin }: LoginPageProps) {
  return (
    <main className="login-page">
      <LoginBrandPanel />
      <LoginFormCard onLogin={onLogin} />
    </main>
  );
}
