import { CircleHelp } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { CANDIDATE_RELAXATIONS } from "@/data/diagnosticsData";

export function CandidateRelaxationsCard() {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Candidate relaxations</h2>
          <p>Administrative options · not automatic policy changes</p>
        </div>
      </div>
      <div className="relaxations">
        {CANDIDATE_RELAXATIONS.map((item, index) => (
          <div key={item.title}>
            <span>{index + 1}</span>
            <div>
              <strong>{item.title}</strong>
              <p>{item.effect}</p>
              <small>{item.impact}</small>
            </div>
            <button className="link">Evaluate</button>
          </div>
        ))}
      </div>
      <div className="proof-note">
        <CircleHelp size={18} />
        <p>
          <strong>What this result means</strong>This run proves infeasibility
          only for the exact frozen model. Suggestions are candidate relaxations
          and require institutional review.
        </p>
      </div>
    </Card>
  );
}
