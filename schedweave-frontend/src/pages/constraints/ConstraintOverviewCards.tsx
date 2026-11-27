import type { ApiPolicy } from "@/api/resources";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";

type ConstraintOverviewCardsProps = {
  policy: ApiPolicy | null;
  policies: readonly ApiPolicy[];
  onSelectPolicy: (policyId: number) => void;
};

export function ConstraintOverviewCards({
  policy,
  policies,
  onSelectPolicy,
}: ConstraintOverviewCardsProps) {
  const hardCount =
    policy?.rules.filter((r) => r.severity === "Hard").length ?? 0;
  const softCount =
    policy?.rules.filter((r) => r.severity === "Soft").length ?? 0;

  return (
    <div className="constraint-top">
      <Card>
        <small>ACTIVE PROFILE</small>
        <h2>{policy?.preset_name ?? "Loading policy…"}</h2>
        <p>
          {policy?.description ??
            "Encrypted scheduling rules and soft-objective weights stored in PostgreSQL."}
        </p>
        <div>
          <Badge tone="blue">{hardCount} hard rules</Badge>
          <Badge tone="violet">{softCount} soft rules</Badge>
        </div>
      </Card>
      <Card>
        <small>POLICY SNAPSHOT</small>
        <h2>{policy ? `${policy.version_tag} (${policy.policy_hash.slice(0, 10)}…)` : "Loading…"}</h2>
        <p>
          Every solver run binds cryptographically to this policy version and SHA-256 hash.
        </p>
        {policies.length > 0 && (
          <Select
            label="Version history"
            value={String(policy?.id ?? "")}
            onChange={(val) => onSelectPolicy(Number(val))}
          >
            {policies.map((p) => (
              <option key={p.id} value={p.id}>
                {p.version_tag} · {p.status}
              </option>
            ))}
          </Select>
        )}
      </Card>
    </div>
  );
}
