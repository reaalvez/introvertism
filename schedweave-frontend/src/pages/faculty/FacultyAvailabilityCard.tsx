import { useState } from "react";
import { Plus, Save } from "lucide-react";
import type { ApiCourse } from "@/api/catalog";
import type { ApiFaculty } from "@/api/resources";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FacultyAvailabilityGrid } from "@/pages/faculty/FacultyAvailabilityGrid";

type FacultyAvailabilityCardProps = {
  member: ApiFaculty;
  allCourses: readonly ApiCourse[];
  slots: ReadonlySet<string>;
  saving: boolean;
  onToggleSlot: (slotKey: string) => void;
  onSaveAvailability: () => void;
  onToggleQualification: (courseId: number) => void;
};

export function FacultyAvailabilityCard({
  member,
  allCourses,
  slots,
  saving,
  onToggleSlot,
  onSaveAvailability,
  onToggleQualification,
}: FacultyAvailabilityCardProps) {
  const [editingQuals, setEditingQuals] = useState(false);
  const loadPercent = Math.min(100, (member.assigned_units / Math.max(member.max_units, 1)) * 100);

  return (
    <Card className="availability-card">
      <div className="card-head">
        <div>
          <h2>{member.full_name}</h2>
          <p>
            {member.department_name} · {member.availability_status} ({member.availability_percent}% open)
          </p>
        </div>
        <Button
          variant="secondary"
          icon={<Save size={15} />}
          disabled={saving}
          onClick={onSaveAvailability}
        >
          {saving ? "Saving…" : "Save availability"}
        </Button>
      </div>
      <div className="load-strip">
        <span>
          <strong>{member.assigned_units} units</strong>
          <small>Current assigned load</small>
        </span>
        <div className="progress">
          <span style={{ width: `${loadPercent}%` }} />
        </div>
        <span>{member.max_units} max</span>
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
      <FacultyAvailabilityGrid
        slots={slots}
        unavailableSlots={new Set(member.unavailable_slot_keys)}
        onToggleSlot={onToggleSlot}
      />
      <div className="qualification-row">
        <div>
          <h3>Qualified courses</h3>
          <p>Approved course–faculty matrix</p>
        </div>
        {editingQuals
          ? allCourses.map((course) => {
              const active = member.qualified_course_ids.includes(course.id);
              return (
                <button
                  key={course.id}
                  type="button"
                  onClick={() => onToggleQualification(course.id)}
                  style={{ border: "none", background: "transparent", cursor: "pointer", padding: 0 }}
                >
                  <Badge tone={active ? "blue" : "neutral"}>
                    {active ? "✓ " : "+ "}
                    {course.code}
                  </Badge>
                </button>
              );
            })
          : member.qualified_course_codes.map((courseCode) => (
              <Badge key={courseCode} tone="blue">
                {courseCode}
              </Badge>
            ))}
        <Button
          variant="ghost"
          icon={<Plus size={14} />}
          onClick={() => setEditingQuals((prev) => !prev)}
        >
          {editingQuals ? "Done" : "Edit"}
        </Button>
      </div>
    </Card>
  );
}
