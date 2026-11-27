import type { ApiCourse } from "@/api/catalog";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";

type CoursesTableProps = {
  courses: readonly ApiCourse[];
};

function formatContactHours(lec: number, lab: number): string {
  const parts: string[] = [];
  if (lec > 0) parts.push(`${lec}L`);
  if (lab > 0) parts.push(`${lab}Lab`);
  return parts.join(" / ") || "—";
}

export function CoursesTable({ courses }: CoursesTableProps) {
  return (
    <DataTable
      headers={[
        "Course",
        "Program",
        "Units",
        "Contact hours",
        "Room requirement",
        "Status",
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
      ])}
    />
  );
}
