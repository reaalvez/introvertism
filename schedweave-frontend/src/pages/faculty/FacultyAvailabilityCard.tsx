import { useEffect, useState } from "react";
import { Plus, RotateCcw, Save } from "lucide-react";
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
  onSaveCourseHours: (payload: {
    max_consecutive_hours: number;
    overrides: { course_id: number; lecture_hours: number; lab_hours: number }[];
  }) => void;
};

export function FacultyAvailabilityCard({
  member,
  allCourses,
  slots,
  saving,
  onToggleSlot,
  onSaveAvailability,
  onToggleQualification,
  onSaveCourseHours,
}: FacultyAvailabilityCardProps) {
  const [editingQuals, setEditingQuals] = useState(false);
  const [maxConsec, setMaxConsec] = useState(member.max_consecutive_hours);
  const [draftHours, setDraftHours] = useState<
    Record<number, { lecture_hours: number; lab_hours: number }>
  >({});

  useEffect(() => {
    setMaxConsec(member.max_consecutive_hours);
    const nextDraft: Record<number, { lecture_hours: number; lab_hours: number }> = {};
    for (const course of allCourses) {
      if (!member.qualified_course_ids.includes(course.id)) continue;
      const ov = member.course_hour_overrides?.[course.id];
      nextDraft[course.id] = {
        lecture_hours: ov ? ov.lecture_hours : course.lecture_hours,
        lab_hours: ov ? ov.lab_hours : course.lab_hours,
      };
    }
    setDraftHours(nextDraft);
  }, [member, allCourses]);

  const qualifiedCourses = allCourses.filter((c) =>
    member.qualified_course_ids.includes(c.id),
  );
  const loadPercent = Math.min(100, (member.assigned_units / Math.max(member.max_units, 1)) * 100);

  const handleHourChange = (
    courseId: number,
    field: "lecture_hours" | "lab_hours",
    raw: string,
  ) => {
    const val = Math.max(0, Math.min(9, Number(raw) || 0));
    setDraftHours((prev) => ({
      ...prev,
      [courseId]: {
        lecture_hours: prev[courseId]?.lecture_hours ?? 0,
        lab_hours: prev[courseId]?.lab_hours ?? 0,
        [field]: val,
      },
    }));
  };

  const handleResetCourse = (course: ApiCourse) => {
    setDraftHours((prev) => ({
      ...prev,
      [course.id]: {
        lecture_hours: course.lecture_hours,
        lab_hours: course.lab_hours,
      },
    }));
  };

  const handleCommitCourseHours = () => {
    const overrides: { course_id: number; lecture_hours: number; lab_hours: number }[] = [];
    for (const course of qualifiedCourses) {
      const cur = draftHours[course.id];
      if (!cur) continue;
      const isCustom =
        Math.abs(cur.lecture_hours - course.lecture_hours) > 1e-6 ||
        Math.abs(cur.lab_hours - course.lab_hours) > 1e-6;
      if (isCustom && cur.lecture_hours + cur.lab_hours > 0) {
        overrides.push({
          course_id: course.id,
          lecture_hours: cur.lecture_hours,
          lab_hours: cur.lab_hours,
        });
      }
    }
    onSaveCourseHours({
      max_consecutive_hours: Math.max(1, Math.min(12, maxConsec)),
      overrides,
    });
  };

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
      <div className="course-hours-panel">
        <div className="course-hours-head">
          <div>
            <h3>Subject LEC / LAB hours &amp; straight-hour limit</h3>
            <p>
              Customize LEC and LAB contact hours per subject for {member.full_name} (supports up to 9h straight blocks)
            </p>
          </div>
          <div className="course-hours-controls">
            <label>
              <span>Max straight hrs</span>
              <input
                type="number"
                min={1}
                max={12}
                value={maxConsec}
                onChange={(e) => setMaxConsec(Math.max(1, Math.min(12, Number(e.target.value) || 6)))}
              />
            </label>
            <Button
              variant="secondary"
              icon={<Save size={14} />}
              disabled={saving}
              onClick={handleCommitCourseHours}
            >
              Save hours
            </Button>
          </div>
        </div>
        {qualifiedCourses.length > 0 && (
          <div className="course-hours-list">
            {qualifiedCourses.map((course) => {
              const entry = draftHours[course.id] ?? {
                lecture_hours: course.lecture_hours,
                lab_hours: course.lab_hours,
              };
              const total = Math.round((entry.lecture_hours + entry.lab_hours) * 10) / 10;
              const isCustom =
                Math.abs(entry.lecture_hours - course.lecture_hours) > 1e-6 ||
                Math.abs(entry.lab_hours - course.lab_hours) > 1e-6;
              return (
                <div className="course-hours-row" key={course.id}>
                  <div>
                    <strong>
                      {course.code} · {course.title}
                    </strong>
                    <small>
                      Default: {course.lecture_hours}L / {course.lab_hours}Lab
                    </small>
                  </div>
                  <label>
                    <span>LEC (h)</span>
                    <input
                      type="number"
                      min={0}
                      max={9}
                      step={0.5}
                      value={entry.lecture_hours}
                      onChange={(e) => handleHourChange(course.id, "lecture_hours", e.target.value)}
                    />
                  </label>
                  <label>
                    <span>LAB (h)</span>
                    <input
                      type="number"
                      min={0}
                      max={9}
                      step={0.5}
                      value={entry.lab_hours}
                      onChange={(e) => handleHourChange(course.id, "lab_hours", e.target.value)}
                    />
                  </label>
                  <Badge tone={isCustom ? "violet" : total >= 6 ? "warning" : "neutral"}>
                    {total}h{isCustom ? " · Custom" : ""}
                  </Badge>
                  <button
                    type="button"
                    className="icon-btn"
                    title="Reset to course default"
                    disabled={!isCustom}
                    onClick={() => handleResetCourse(course)}
                  >
                    <RotateCcw size={14} />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </Card>
  );
}
