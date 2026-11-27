import { Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { PageHeader } from "@/components/ui/PageHeader";
import { RunConfigCard } from "@/pages/generation/RunConfigCard";
import { RunMonitorCard } from "@/pages/generation/RunMonitorCard";
import { useGenerationSimulation } from "@/pages/generation/useGenerationSimulation";

export function GenerationPage() {
  const { running, progress, done, startSimulation } =
    useGenerationSimulation();

  return (
    <>
      <PageHeader
        page="generate"
        action={
          <Badge tone="warning">
            <Sparkles size={12} /> Simulation only
          </Badge>
        }
      />
      <div className="generate-layout">
        <RunConfigCard running={running} onStart={startSimulation} />
        <RunMonitorCard running={running} progress={progress} done={done} />
      </div>
    </>
  );
}
