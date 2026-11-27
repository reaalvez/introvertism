import { Lock, Play, Settings2 } from "lucide-react";
import type { ApiPolicy } from "@/api/resources";
import type { ApiTermInstance } from "@/api/terms";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";

type RunConfigCardProps = {
  instances: readonly ApiTermInstance[];
  policies: readonly ApiPolicy[];
  selectedInstanceId: string;
  algorithm: string;
  timeBudget: number;
  seed: number;
  warmStart: boolean;
  allowPartial: boolean;
  running: boolean;
  onInstanceChange: (value: string) => void;
  onAlgorithmChange: (value: string) => void;
  onTimeBudgetChange: (value: number) => void;
  onSeedChange: (value: number) => void;
  onWarmStartChange: (value: boolean) => void;
  onAllowPartialChange: (value: boolean) => void;
  onFreezeSnapshot: () => void;
  onStart: () => void;
};

export function RunConfigCard({
  instances,
  policies,
  selectedInstanceId,
  algorithm,
  timeBudget,
  seed,
  warmStart,
  allowPartial,
  running,
  onInstanceChange,
  onAlgorithmChange,
  onTimeBudgetChange,
  onSeedChange,
  onWarmStartChange,
  onAllowPartialChange,
  onFreezeSnapshot,
  onStart,
}: RunConfigCardProps) {
  const approvedPolicy = policies.find((p) => p.status === "Approved") ?? policies[0];

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Run configuration</h2>
          <p>Launch a reproducible optimization job against PostgreSQL data</p>
        </div>
        <Settings2 size={18} />
      </div>
      <div className="stack-form">
        <Select
          label="Frozen input snapshot"
          value={selectedInstanceId}
          onChange={onInstanceChange}
        >
          {instances.map((inst) => (
            <option key={inst.id} value={inst.id}>
              {inst.snapshot_code} · {inst.offering_count} offerings
            </option>
          ))}
        </Select>
        <Select
          label="Algorithm"
          value={algorithm}
          onChange={onAlgorithmChange}
        >
          <option value="joint_cpsat_alns">Joint CP-SAT + adaptive ALNS</option>
          <option value="joint_cpsat">Joint CP-SAT only</option>
          <option value="phased_cpsat">Phased CP-SAT baseline</option>
          <option value="plain_ga">Plain genetic algorithm</option>
        </Select>
        <div className="form-grid">
          <label>
            <span>Time budget (seconds)</span>
            <input
              type="number"
              min={10}
              max={900}
              value={timeBudget}
              onChange={(e) => onTimeBudgetChange(Number(e.target.value) || 300)}
            />
          </label>
          <label>
            <span>Random seed</span>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeedValue(e.target.value, onSeedChange)}
            />
          </label>
        </div>
        <Select label="Policy profile" value={String(approvedPolicy?.id ?? "")}>
          {policies.map((p) => (
            <option key={p.id} value={p.id}>
              {p.version_tag} · {p.preset_name} ({p.status})
            </option>
          ))}
        </Select>
        <label className="check-row">
          <input
            type="checkbox"
            checked={warmStart}
            onChange={(e) => onWarmStartChange(e.target.checked)}
          />
          <span>
            <strong>Use previous schedule as solution hint</strong>
            <small>Warm-start from the active term baseline</small>
          </span>
        </label>
        <label className="check-row">
          <input
            type="checkbox"
            checked={allowPartial}
            onChange={(e) => onAllowPartialChange(e.target.checked)}
          />
          <span>
            <strong>Allow partial diagnostic schedule</strong>
            <small>Cannot be published without approved exception</small>
          </span>
        </label>
      </div>
      <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
        <Button
          variant="secondary"
          icon={<Lock size={15} />}
          onClick={onFreezeSnapshot}
        >
          Freeze snapshot
        </Button>
        <Button disabled={running} onClick={onStart} icon={<Play size={16} />}>
          {running ? "Running optimization…" : "Run schedule generation"}
        </Button>
      </div>
    </Card>
  );
}

function setSeedValue(raw: string, cb: (n: number) => void) {
  const num = Number(raw);
  cb(Number.isNaN(num) ? 42 : num);
}
