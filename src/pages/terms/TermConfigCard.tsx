import { Pencil, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { days } from "@/data/mockData";

type TermConfigCardProps = {
  termLabel: string;
};

export function TermConfigCard({ termLabel }: TermConfigCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>{termLabel}</h2>
          <p>Term configuration</p>
        </div>
        <Button variant="secondary" icon={<Pencil size={14} />}>
          Edit
        </Button>
      </div>
      <div className="form-grid">
        <label>
          <span>Semester</span>
          <input value="First Semester" readOnly />
        </label>
        <label>
          <span>Timezone</span>
          <input value="Asia/Manila" readOnly />
        </label>
        <label>
          <span>Teaching begins</span>
          <input type="date" value="2026-08-10" readOnly />
        </label>
        <label>
          <span>Teaching ends</span>
          <input type="date" value="2026-12-18" readOnly />
        </label>
        <label>
          <span>Slot granularity</span>
          <input value="30 minutes" readOnly />
        </label>
        <label>
          <span>Campus hours</span>
          <input value="07:30 – 19:30" readOnly />
        </label>
      </div>
      <h3 className="subhead">Teaching days & windows</h3>
      <div className="day-pills">
        {days.map((day) => (
          <button className="active" key={day}>
            {day.slice(0, 3)}
          </button>
        ))}
        <button>Sat</button>
      </div>
      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>
          <strong>Validated slot grid</strong>
          <small>
            120 teaching slots · 3 holidays excluded · no overlap detected
          </small>
        </span>
      </div>
    </Card>
  );
}
