import { CircleHelp } from "lucide-react";
import type { ApiDiagnosticSummary } from "@/api/operations";
import { Card } from "@/components/ui/Card";

type CandidateRelaxationsCardProps = {
  relaxations: ApiDiagnosticSummary["candidate_relaxations"];
  onEvaluate: (title: string) => void;
};

export function CandidateRelaxationsCard({
  relaxations,
  onEvaluate,
}: CandidateRelaxationsCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Candidate relaxations</h2>
          <p>Administrative options · not automatic policy changes</p>
        </div>
      </div>
      <div className="relaxations">
        {relaxations.map((item, index) => (
          <div key={item.title}>
            <span>{index + 1}</span>
            <div>
              <strong>{item.title}</strong>
              <p>{item.effect}</p>
              <small>{item.impact}</small>
            </div>
            <button
              type="button"
              className="link"
              onClick={() => onEvaluate(item.title)}
            >
              Evaluate
            </button>
          </div>
        ))}
      </div>
      <div className="proof-note">
        <CircleHelp size={18} />
        <p>
          <strong>What this result means</strong>This diagnostic evaluates the
          exact frozen snapshot and policy rules. Candidate relaxations require
          explicit institutional review before applying.
        </p>
      </div>
    </Card>
  );
}
