import { Plus, Save } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { QUALIFIED_COURSES } from "@/data/facultyData";
import type { faculty } from "@/data/mockData";
import { FacultyAvailabilityGrid } from "@/pages/faculty/FacultyAvailabilityGrid";

type FacultyMember = (typeof faculty)[number];

type FacultyAvailabilityCardProps = {
  member: FacultyMember;
  slots: ReadonlySet<string>;
  onToggleSlot: (slotKey: string) => void;
};

export function FacultyAvailabilityCard({
  member,
  slots,
  onToggleSlot,
}: FacultyAvailabilityCardProps) {
  const loadPercent = (member.load / member.max) * 100;

  return (
    <Card className="availability-card">
      <div className="card-head">
        <div>
          <h2>{member.name}</h2>
          <p>
            {member.department} · {member.status}
          </p>
        </div>
        <Button variant="secondary" icon={<Save size={15} />}>
          Save availability
        </Button>
      </div>
      <div className="load-strip">
        <span>
          <strong>{member.load} units</strong>
          <small>Current assigned load</small>
        </span>
        <div className="progress">
          <span style={{ width: `${loadPercent}%` }} />
        </div>
        <span>{member.max} max</span>
      </div>
      <div className="legend">
        <span>
          <i className="available" />
          Available / preferred
        </span>
        <span>
          <i className="unavailable" />
          Unavailable
        </span>
        <span>
          <i className="neutral" />
          No preference
        </span>
      </div>
      <FacultyAvailabilityGrid slots={slots} onToggleSlot={onToggleSlot} />
      <div className="qualification-row">
        <div>
          <h3>Qualified courses</h3>
          <p>Approved course–faculty matrix</p>
        </div>
        {QUALIFIED_COURSES.map((courseCode) => (
          <Badge key={courseCode} tone="blue">
            {courseCode}
          </Badge>
        ))}
        <Button variant="ghost" icon={<Plus size={14} />}>
          Edit
        </Button>
      </div>
    </Card>
  );
}
