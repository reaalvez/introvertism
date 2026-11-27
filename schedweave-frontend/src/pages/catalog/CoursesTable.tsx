import { Pencil } from "lucide-react";
import type { ApiCourse } from "@/api/catalog";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { DataTable } from "@/components/ui/DataTable";

type CoursesTableProps = {
  courses: readonly ApiCourse[];
  onEditCourse?: (course: ApiCourse) => void;
};

function formatContactHours(lec: number, lab: number): string {
  const parts: string[] = [];
  if (lec > 0) parts.push(`${lec}L`);
  if (lab > 0) parts.push(`${lab}Lab`);
  const total = Math.round((lec + lab) * 10) / 10;
  return parts.length > 0 ? `${parts.join(" / ")} (${total}h)` : "—";
}

export function CoursesTable({ courses, onEditCourse }: CoursesTableProps) {
  return (
    <DataTable
      headers={[
        "Course",
        "Program",
        "Units",
        "Contact hours",
        "Room requirement",
        "Status",
        "",
      ]}
      rows={courses.map((course) => [
        <div>
          <strong>{course.code}</strong>
          <small>{course.title}</small>
        </div>,
        course.program_code,
        course.units,
        formatContactHours(course.lecture_hours, course.lab_hours),
        course.required_room_type,
        <Badge tone="success">Ready</Badge>,
        onEditCourse ? (
          <Button
            variant="ghost"
            icon={<Pencil size={13} />}
            onClick={() => onEditCourse(course)}
          >
            Edit hours
          </Button>
        ) : null,
      ])}
    />
  );
}
