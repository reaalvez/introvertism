import { useState, type FormEvent } from "react";
import { ArrowRight, Lock } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { ROLE_DEFAULT_EMAILS, ROLES } from "@/config/roles";
import type { LoginCredentials } from "@/types/auth";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";

type LoginFormCardProps = {
  onLogin: (credentials: LoginCredentials) => void;
  redirectedFrom?: PageId | null;
};

export function LoginFormCard({
  onLogin,
  redirectedFrom,
}: LoginFormCardProps) {
  const [role, setRole] = useState<Role>("Administrator");
  const [email, setEmail] = useState(ROLE_DEFAULT_EMAILS.Administrator);
  const [password, setPassword] = useState("prototype");
  const [error, setError] = useState<string | null>(null);

  const handleRoleChange = (nextValue: string) => {
    const nextRole = nextValue as Role;
    setRole(nextRole);
    setEmail(ROLE_DEFAULT_EMAILS[nextRole]);
    setError(null);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setError("Enter a valid institutional email address.");
      return;
    }

    if (password.trim().length === 0) {
      setError("Enter your password to continue.");
      return;
    }

    setError(null);
    onLogin({ email: trimmedEmail, role });
  };

  return (
    <section className="login-panel">
      <form className="login-card" onSubmit={handleSubmit} noValidate>
        <img src="/assets/prmsu-seal.png" alt="PRMSU seal" />
        <h2>Welcome to SchedWeave</h2>
        <p>Sign in to your role-based workspace</p>
        {redirectedFrom && (
          <div className="login-notice" role="status">
            <Lock size={14} />
            <span>Sign in required to access /{redirectedFrom}.</span>
          </div>
        )}
        {error && (
          <div className="login-error" role="alert">
            {error}
          </div>
        )}
        <label>
          <span>Email address</span>
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
              if (error) setError(null);
            }}
            required
          />
        </label>
        <label>
          <span>Password</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => {
              setPassword(event.target.value);
              if (error) setError(null);
            }}
            required
          />
        </label>
        <Select
          label="Prototype role"
          value={role}
          onChange={handleRoleChange}
        >
          {ROLES.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </Select>
        <Button type="submit">
          Sign in to workspace <ArrowRight size={16} />
        </Button>
        <small>
          Role-based access controls are enforced per authenticated session.
        </small>
      </form>
    </section>
  );
}
