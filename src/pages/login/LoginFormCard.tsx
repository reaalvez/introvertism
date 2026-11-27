import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { ROLES } from "@/config/roles";
import type { Role } from "@/types/role";

type LoginFormCardProps = {
  onLogin: (role: Role) => void;
};

export function LoginFormCard({ onLogin }: LoginFormCardProps) {
  const [role, setRole] = useState<Role>("Administrator");

  return (
    <section className="login-panel">
      <div className="login-card">
        <img src="/assets/prmsu-seal.png" />
        <h2>Welcome to SchedWeave</h2>
        <p>Sign in to your role-based workspace</p>
        <label>
          <span>Email address</span>
          <input defaultValue="admin@prmsu.edu.ph" />
        </label>
        <label>
          <span>Password</span>
          <input type="password" defaultValue="prototype" />
        </label>
        <Select
          label="Prototype role"
          value={role}
          onChange={(value) => setRole(value as Role)}
        >
          {ROLES.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </Select>
        <Button onClick={() => onLogin(role)}>
          Sign in to prototype <ArrowRight size={16} />
        </Button>
        <small>This prototype does not perform real authentication.</small>
      </div>
    </section>
  );
}
