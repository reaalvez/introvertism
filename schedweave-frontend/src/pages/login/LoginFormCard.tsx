import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Lock, ShieldCheck } from "lucide-react";
import { fetchDatabaseHealth, fetchHealth } from "@/api/health";
import { Button } from "@/components/ui/Button";
import { ApiError } from "@/lib/apiClient";
import type { LoginCredentials } from "@/types/auth";
import type { PageId } from "@/types/navigation";

type LoginFormCardProps = {
  onLogin: (credentials: LoginCredentials) => Promise<void>;
  redirectedFrom?: PageId | null;
};

export function LoginFormCard({
  onLogin,
  redirectedFrom,
}: LoginFormCardProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchHealth(), fetchDatabaseHealth()])
      .then(([appHealth, dbHealth]) => {
        if (cancelled) return;
        const dbLabel =
          dbHealth.status === "ok"
            ? `PostgreSQL (${dbHealth.database ?? "connected"})`
            : "PostgreSQL offline";
        setBackendStatus(`${appHealth.encryption} · ${dbLabel}`);
      })
      .catch(() => {
        if (cancelled) return;
        setBackendStatus("Backend API offline (start FastAPI on port 8000)");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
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
    setSubmitting(true);
    try {
      await onLogin({ email: trimmedEmail, password });
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Sign in failed. Verify your credentials and backend connection.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="login-panel">
      <form className="login-card" onSubmit={handleSubmit} noValidate>
        <img src="/assets/prmsu-seal.png" alt="PRMSU seal" />
        <h2>Welcome to SchedWeave</h2>
        <p>Sign in with your institutional account</p>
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
            placeholder="name@prmsu.edu.ph"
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
            placeholder="Enter your password"
            value={password}
            onChange={(event) => {
              setPassword(event.target.value);
              if (error) setError(null);
            }}
            required
          />
        </label>
        <Button type="submit" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in to workspace"}{" "}
          <ArrowRight size={16} />
        </Button>
        <small>
          {backendStatus ? (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <ShieldCheck size={13} />
              {backendStatus}
            </span>
          ) : (
            "Your role and permissions are verified automatically on sign in."
          )}
        </small>
      </form>
    </section>
  );
}
