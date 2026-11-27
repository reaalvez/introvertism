import { useCallback, useEffect, useState } from "react";
import { ArrowRight, ShieldCheck } from "lucide-react";
import {
  approveRepairRun,
  createDisruption,
  fetchDisruptionsContext,
  runRepair,
  type ApiDisruptionCreated,
  type ApiDisruptionsContext,
  type ApiRepairResult,
} from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { DisruptionDetailsForm } from "@/pages/repair/DisruptionDetailsForm";
import { ImpactPreviewCard } from "@/pages/repair/ImpactPreviewCard";
import { ProtectionScopeForm } from "@/pages/repair/ProtectionScopeForm";
import { RepairDiffCard } from "@/pages/repair/RepairDiffCard";
import { RepairStepper } from "@/pages/repair/RepairStepper";

export function RepairPage() {
  const [step, setStep] = useState(1);
  const [context, setContext] = useState<ApiDisruptionsContext | null>(null);
  const [disruptionType, setDisruptionType] = useState("RoomClosure");
  const [affectedResourceId, setAffectedResourceId] = useState<number>(0);
  const [notes, setNotes] = useState(
    "Network infrastructure maintenance and laboratory rewiring.",
  );
  const [maxMoved, setMaxMoved] = useState(8);
  const [freezeUnaffected, setFreezeUnaffected] = useState(true);
  const [escalatingRadius, setEscalatingRadius] = useState(true);

  const [createdDisruption, setCreatedDisruption] =
    useState<ApiDisruptionCreated | null>(null);
  const [repairResult, setRepairResult] = useState<ApiRepairResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadContext = useCallback(async () => {
    try {
      const ctx = await fetchDisruptionsContext();
      setContext(ctx);
      if (ctx.rooms[0]) {
        setAffectedResourceId((prev) => (prev ? prev : ctx.rooms[0].id));
      }
    } catch (err) {
      setStatusMessage(
        err instanceof Error ? err.message : "Failed to load repair context.",
      );
    }
  }, []);

  useEffect(() => {
    void loadContext();
  }, [loadContext]);

  const handleDisruptionTypeChange = (nextType: string) => {
    setDisruptionType(nextType);
    if (nextType === "RoomClosure" && context?.rooms[0]) {
      setAffectedResourceId(context.rooms[0].id);
    } else if (nextType === "FacultyUnavailable" && context?.faculty[0]) {
      setAffectedResourceId(context.faculty[0].id);
    } else {
      setAffectedResourceId(0);
    }
  };

  const handleContinue = async () => {
    if (!context?.baseline) {
      setStatusMessage("No baseline schedule version available.");
      return;
    }
    setBusy(true);
    setStatusMessage(null);
    try {
      if (step === 1) {
        const created = await createDisruption({
          term_id: context.term_id,
          baseline_version_id: context.baseline.id,
          disruption_type: disruptionType,
          affected_resource_ids: [affectedResourceId],
          max_moved_events: maxMoved,
          notes,
        });
        setCreatedDisruption(created);
        setStep(2);
      } else if (step === 2 && createdDisruption) {
        const res = await runRepair({
          baseline_version_id: context.baseline.id,
          disruption_id: createdDisruption.id,
          allocated_time_seconds: 180,
          seed: 42,
        });
        setRepairResult(res);
        setStep(3);
      }
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Repair step failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async () => {
    if (!repairResult) return;
    setBusy(true);
    setStatusMessage(null);
    try {
      const res = await approveRepairRun(repairResult.run_id);
      setStatusMessage(res.message);
      setStep(4);
      await loadContext();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDiscard = () => {
    setStep(1);
    setCreatedDisruption(null);
    setRepairResult(null);
    setStatusMessage(null);
  };

  return (
    <>
      <PageHeader
        page="repair"
        action={
          <Badge tone="success">
            <ShieldCheck size={12} /> Live minimal-change repair
          </Badge>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Repair</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      <RepairStepper currentStep={step} />
      {step < 3 ? (
        <div className="generate-layout">
          <Card>
            <div className="card-head">
              <div>
                <h2>
                  {step === 1
                    ? "Disruption details"
                    : "Protection & movement budget"}
                </h2>
                <p>
                  {context?.baseline
                    ? `Baseline: ${context.baseline.label} (${context.baseline.state} v${context.baseline.revision})`
                    : "Loading baseline version…"}
                </p>
              </div>
            </div>
            {step === 1 ? (
              <DisruptionDetailsForm
                disruptionType={disruptionType}
                affectedResourceId={affectedResourceId}
                notes={notes}
                rooms={context?.rooms ?? []}
                faculty={context?.faculty ?? []}
                onDisruptionTypeChange={handleDisruptionTypeChange}
                onAffectedResourceChange={setAffectedResourceId}
                onNotesChange={setNotes}
              />
            ) : (
              <ProtectionScopeForm
                maxMoved={maxMoved}
                freezeUnaffected={freezeUnaffected}
                escalatingRadius={escalatingRadius}
                totalEvents={context?.baseline?.event_count ?? 0}
                onMaxMovedChange={setMaxMoved}
                onFreezeChange={setFreezeUnaffected}
                onEscalatingChange={setEscalatingRadius}
              />
            )}
            <Button
              disabled={busy || !context?.baseline}
              onClick={handleContinue}
              icon={<ArrowRight size={15} />}
            >
              {busy
                ? step === 1
                  ? "Recording disruption…"
                  : "Computing minimal-change repair…"
                : step === 1
                  ? "Compute impact & continue"
                  : "Run minimal-change repair"}
            </Button>
          </Card>
          <ImpactPreviewCard
            impact={createdDisruption?.impact ?? null}
            affectedTitles={createdDisruption?.affected_event_titles ?? []}
          />
        </div>
      ) : (
        <RepairDiffCard
          result={repairResult}
          isApproved={step === 4}
          busy={busy}
          onDiscard={handleDiscard}
          onApprove={handleApprove}
        />
      )}
    </>
  );
}
