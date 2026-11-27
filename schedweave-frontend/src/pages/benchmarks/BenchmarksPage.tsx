import { useCallback, useEffect, useState } from "react";
import { FlaskConical, Play, X } from "lucide-react";
import {
  cancelExperiment,
  createExperiment,
  downloadExperimentCsv,
  fetchExperiments,
  type ApiExperiment,
} from "@/api/operations";
import { fetchTermInstances, fetchTerms } from "@/api/terms";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { BenchmarkComparisonCard } from "@/pages/benchmarks/BenchmarkComparisonCard";
import { ExperimentControlsCard } from "@/pages/benchmarks/ExperimentControlsCard";
import { ReproducibilityCard } from "@/pages/benchmarks/ReproducibilityCard";

export function BenchmarksPage() {
  const [experiments, setExperiments] = useState<ApiExperiment[]>([]);
  const [selectedExpId, setSelectedExpId] = useState<number | null>(null);
  const [termId, setTermId] = useState<number>(1);
  const [instanceId, setInstanceId] = useState<number>(1);
  const [repetitions, setRepetitions] = useState(5);
  const [timeBudget, setTimeBudget] = useState(300);
  const [baseSeed, setBaseSeed] = useState(104729);
  const [submitting, setSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadExperiments = useCallback(async () => {
    try {
      const [expList, terms] = await Promise.all([
        fetchExperiments(),
        fetchTerms(),
      ]);
      setExperiments(expList);
      setSelectedExpId((prev) =>
        prev && expList.some((e) => e.id === prev) ? prev : (expList[0]?.id ?? null),
      );
      const activeTerm = terms.find((t) => t.is_active) ?? terms[0];
      if (activeTerm) {
        setTermId(activeTerm.id);
        const insts = await fetchTermInstances(activeTerm.id);
        if (insts[0]) setInstanceId(insts[0].id);
      }
    } catch (err) {
      setStatusMessage(
        err instanceof Error ? err.message : "Failed to load experiments.",
      );
    }
  }, []);

  useEffect(() => {
    void loadExperiments();
  }, [loadExperiments]);

  const activeExperiment =
    experiments.find((e) => e.id === selectedExpId) ?? experiments[0] ?? null;

  const isExpInFlight =
    activeExperiment?.status === "Queued" ||
    activeExperiment?.status === "Running";

  useEffect(() => {
    if (!isExpInFlight) return;
    const pollId = window.setInterval(() => {
      void loadExperiments();
    }, 1000);
    return () => window.clearInterval(pollId);
  }, [isExpInFlight, loadExperiments]);

  const handleLaunchExperiment = async () => {
    setSubmitting(true);
    setStatusMessage(null);
    try {
      const seeds = Array.from(
        { length: Math.min(10, Math.max(1, repetitions)) },
        (_, i) => baseSeed + i,
      );
      const created = await createExperiment({
        term_id: termId,
        instance_id: instanceId,
        name: `Paired-seed comparison · ${new Date().toLocaleDateString()}`,
        experiment_code: "E1",
        algorithms: [
          "joint_cpsat_alns",
          "joint_cpsat",
          "phased_cpsat",
          "plain_ga",
        ],
        seeds,
        time_limit_seconds: timeBudget,
      });
      await loadExperiments();
      setSelectedExpId(created.id);
      setStatusMessage(
        `Queued ${created.code} for durable worker execution. Polling live results…`,
      );
    } catch (err) {
      setStatusMessage(
        err instanceof Error ? err.message : "Experiment queueing failed.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelExperiment = async () => {
    if (!activeExperiment) return;
    try {
      const res = await cancelExperiment(activeExperiment.id);
      setStatusMessage(res.message);
      await loadExperiments();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Cancel failed.");
    }
  };

  return (
    <>
      <PageHeader
        page="benchmarks"
        action={
          isExpInFlight ? (
            <Button
              variant="secondary"
              onClick={handleCancelExperiment}
              icon={<X size={15} />}
            >
              Cancel experiment
            </Button>
          ) : (
            <Button
              disabled={submitting}
              onClick={handleLaunchExperiment}
              icon={<Play size={15} />}
            >
              {submitting ? "Queueing…" : "New experiment"}
            </Button>
          )
        }
      />
      <div className="notice">
        <FlaskConical size={16} />
        <strong>Research benchmark ledger</strong>
        <span>
          {statusMessage ??
            "All paired-seed experiment runs are executed asynchronously by the durable worker and persisted encrypted in PostgreSQL."}
        </span>
      </div>
      <BenchmarkComparisonCard
        experiments={experiments}
        experiment={activeExperiment}
        running={isExpInFlight}
        onSelectExperiment={setSelectedExpId}
      />
      <div className="benchmark-bottom">
        <ExperimentControlsCard
          datasetLabel={activeExperiment?.dataset_label ?? "Active Term Pilot"}
          repetitions={repetitions}
          timeBudget={timeBudget}
          baseSeed={baseSeed}
          onRepetitionsChange={setRepetitions}
          onTimeBudgetChange={setTimeBudget}
          onBaseSeedChange={setBaseSeed}
        />
        <ReproducibilityCard
          records={activeExperiment?.reproducibility ?? []}
          onExportCsv={() =>
            activeExperiment && void downloadExperimentCsv(activeExperiment.id)
          }
          disabled={!activeExperiment}
        />
      </div>
    </>
  );
}
