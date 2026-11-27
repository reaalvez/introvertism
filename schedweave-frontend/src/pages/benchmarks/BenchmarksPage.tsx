import { useState } from "react";
import { FlaskConical, Play, X } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { BenchmarkComparisonCard } from "@/pages/benchmarks/BenchmarkComparisonCard";
import { ExperimentControlsCard } from "@/pages/benchmarks/ExperimentControlsCard";
import { ReproducibilityCard } from "@/pages/benchmarks/ReproducibilityCard";

export function BenchmarksPage() {
  const [running, setRunning] = useState(false);

  return (
    <>
      <PageHeader
        page="benchmarks"
        action={
          <Button
            onClick={() => setRunning(!running)}
            icon={running ? <X size={15} /> : <Play size={15} />}
          >
            {running ? "Cancel simulated run" : "New experiment"}
          </Button>
        }
      />
      <div className="notice">
        <FlaskConical size={16} />
        <strong>Research mode</strong>
        <span>
          Outcomes are fictional prototype data. No comparative performance
          claim is established.
        </span>
      </div>
      <BenchmarkComparisonCard running={running} />
      <div className="benchmark-bottom">
        <ExperimentControlsCard />
        <ReproducibilityCard />
      </div>
    </>
  );
}
