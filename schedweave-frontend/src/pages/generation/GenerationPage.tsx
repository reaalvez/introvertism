import { useCallback, useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { fetchPolicies, type ApiPolicy } from "@/api/resources";
import {
  createSolverRun,
  fetchSolverRunMetrics,
  fetchSolverRuns,
  type ApiRunMetric,
  type ApiSolverRun,
} from "@/api/schedules";
import {
  fetchTermInstances,
  fetchTerms,
  freezeTermInstance,
  type ApiTermInstance,
} from "@/api/terms";
import { Badge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/PageHeader";
import { RunConfigCard } from "@/pages/generation/RunConfigCard";
import { RunMonitorCard } from "@/pages/generation/RunMonitorCard";

export function GenerationPage() {
  const [termId, setTermId] = useState<number>(1);
  const [instances, setInstances] = useState<ApiTermInstance[]>([]);
  const [policies, setPolicies] = useState<ApiPolicy[]>([]);
  const [runs, setRuns] = useState<ApiSolverRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [metrics, setMetrics] = useState<ApiRunMetric[]>([]);

  const [selectedInstanceId, setSelectedInstanceId] = useState<string>("");
  const [algorithm, setAlgorithm] = useState("joint_cpsat_alns");
  const [timeBudget, setTimeBudget] = useState(300);
  const [seed, setSeed] = useState(104729);
  const [warmStart, setWarmStart] = useState(true);
  const [allowPartial, setAllowPartial] = useState(false);

  const [running, setRunning] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    const [terms, pols, runList] = await Promise.all([
      fetchTerms(),
      fetchPolicies(),
      fetchSolverRuns(),
    ]);
    const activeTerm = terms.find((t) => t.is_active) ?? terms[0];
    if (activeTerm) {
      setTermId(activeTerm.id);
      const insts = await fetchTermInstances(activeTerm.id);
      setInstances(insts);
      if (insts[0] && !selectedInstanceId) {
        setSelectedInstanceId(String(insts[0].id));
      }
    }
    setPolicies(pols);
    setRuns(runList);
    setSelectedRunId((prev) =>
      prev && runList.some((r) => r.id === prev) ? prev : (runList[0]?.id ?? null),
    );
  }, [selectedInstanceId]);

  useEffect(() => {
    loadRuns().catch((err) => {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load solver context.");
    });
  }, [loadRuns]);

  const activeRun = runs.find((r) => r.id === selectedRunId) ?? runs[0] ?? null;

  useEffect(() => {
    if (!activeRun) {
      setMetrics([]);
      return;
    }
    let cancelled = false;
    fetchSolverRunMetrics(activeRun.id)
      .then((m) => {
        if (!cancelled) setMetrics(m);
      })
      .catch(() => {
        if (!cancelled) setMetrics([]);
      });
    return () => {
      cancelled = true;
    };
  }, [activeRun]);

  const handleFreezeSnapshot = async () => {
    setStatusMessage(null);
    try {
      const snap = await freezeTermInstance(termId);
      setStatusMessage(`Snapshot ${snap.snapshot_code} ready (${snap.offering_count} offerings).`);
      await loadRuns();
      setSelectedInstanceId(String(snap.id));
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to freeze snapshot.");
    }
  };

  const handleLaunchRun = async () => {
    const instId = Number(selectedInstanceId || instances[0]?.id);
    if (!instId) {
      setStatusMessage("Freeze an input snapshot first.");
      return;
    }
    setRunning(true);
    setStatusMessage(null);
    try {
      const created = await createSolverRun({
        term_id: termId,
        instance_id: instId,
        algorithm,
        seed,
        allocated_time_seconds: timeBudget,
        config: { warm_start: warmStart, allow_partial: allowPartial },
      });
      await loadRuns();
      setSelectedRunId(created.id);
      setStatusMessage(
        `Run ${created.run_code} completed (${created.status}) and persisted a new Draft schedule version.`,
      );
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Solver run failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <>
      <PageHeader
        page="generate"
        action={
          <Badge tone="success">
            <ShieldCheck size={12} /> Live backend solver
          </Badge>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Solver</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      <div className="generate-layout">
        <RunConfigCard
          instances={instances}
          policies={policies}
          selectedInstanceId={selectedInstanceId}
          algorithm={algorithm}
          timeBudget={timeBudget}
          seed={seed}
          warmStart={warmStart}
          allowPartial={allowPartial}
          running={running}
          onInstanceChange={setSelectedInstanceId}
          onAlgorithmChange={setAlgorithm}
          onTimeBudgetChange={setTimeBudget}
          onSeedChange={setSeed}
          onWarmStartChange={setWarmStart}
          onAllowPartialChange={setAllowPartial}
          onFreezeSnapshot={handleFreezeSnapshot}
          onStart={handleLaunchRun}
        />
        <RunMonitorCard
          runs={runs}
          activeRun={activeRun}
          metrics={metrics}
          running={running}
          onSelectRun={setSelectedRunId}
        />
      </div>
    </>
  );
}
