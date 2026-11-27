import { useCallback, useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { fetchPolicies, type ApiPolicy } from "@/api/resources";
import {
  cancelSolverRun,
  createSolverRun,
  fetchSolverRun,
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

  const [submitting, setSubmitting] = useState(false);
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
  const isRunInFlight =
    activeRun?.status === "QUEUED" || activeRun?.status === "RUNNING";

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
  }, [activeRun?.id, activeRun?.status]);

  // Poll live status + checkpoint metrics while active run is QUEUED or RUNNING
  useEffect(() => {
    if (!activeRun || !isRunInFlight) return;
    let cancelled = false;
    const pollId = window.setInterval(async () => {
      try {
        const [updatedRun, updatedMetrics] = await Promise.all([
          fetchSolverRun(activeRun.id),
          fetchSolverRunMetrics(activeRun.id),
        ]);
        if (cancelled) return;
        setMetrics(updatedMetrics);
        setRuns((prev) =>
          prev.map((r) => (r.id === updatedRun.id ? updatedRun : r)),
        );
        if (updatedRun.status === "FEASIBLE" || updatedRun.status === "OPTIMAL") {
          setStatusMessage(
            `Run ${updatedRun.run_code} completed (${updatedRun.status}) and persisted a new Draft schedule version.`,
          );
        } else if (updatedRun.status === "CANCELLED") {
          setStatusMessage(`Run ${updatedRun.run_code} was safely cancelled.`);
        }
      } catch {
        // Keep polling on transient error
      }
    }, 1000);

    return () => {
      cancelled = true;
      window.clearInterval(pollId);
    };
  }, [activeRun, isRunInFlight]);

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
    setSubmitting(true);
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
      setMetrics([]);
      setStatusMessage(
        `Queued ${created.run_code} for durable worker execution. Streaming live checkpoints…`,
      );
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to queue solver run.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelRun = async () => {
    if (!activeRun) return;
    try {
      const res = await cancelSolverRun(activeRun.id);
      setStatusMessage(res.message);
      const refreshed = await fetchSolverRun(activeRun.id);
      setRuns((prev) => prev.map((r) => (r.id === refreshed.id ? refreshed : r)));
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Cancel request failed.");
    }
  };

  return (
    <>
      <PageHeader
        page="generate"
        action={
          <Badge tone="success">
            <ShieldCheck size={12} /> Durable async worker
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
          running={submitting || isRunInFlight}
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
          running={isRunInFlight}
          onSelectRun={setSelectedRunId}
          onCancelRun={handleCancelRun}
        />
      </div>
    </>
  );
}
