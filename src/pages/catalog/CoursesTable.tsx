import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";
import { courses } from "@/data/mockData";

export function CoursesTable() {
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
        course.program,
        course.units,
        course.hours,
        course.room,
        <Badge tone="success">Ready</Badge>,
      ])}
    />
  );
}
