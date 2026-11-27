import { useState } from "react";
import { ArrowRight, Sparkles } from "lucide-react";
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

  return (
    <>
      <PageHeader
        page="repair"
        action={
          <Badge tone="warning">
            <Sparkles size={12} /> Simulated repair
          </Badge>
        }
      />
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
                <p>Baseline: Published v7 · Aug 4, 2026</p>
              </div>
            </div>
            {step === 1 ? <DisruptionDetailsForm /> : <ProtectionScopeForm />}
            <Button
              onClick={() => setStep(step + 1)}
              icon={<ArrowRight size={15} />}
            >
              Continue
            </Button>
          </Card>
          <ImpactPreviewCard />
        </div>
      ) : (
        <RepairDiffCard
          isApproved={step === 4}
          onDiscard={() => setStep(1)}
          onApprove={() => setStep(4)}
        />
      )}
    </>
  );
}
