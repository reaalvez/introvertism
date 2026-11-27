import type { ApiProgram } from "@/api/catalog";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";

type ProgramsTableProps = {
  programs: readonly ApiProgram[];
};

export function ProgramsTable({ programs }: ProgramsTableProps) {
  return (
    <DataTable
      headers={[
        "Program",
        "Code",
        "Department",
        "Offerings",
        "Sections",
        "Readiness",
      ]}
      rows={programs.map((program) => [
        program.name,
        program.code,
        program.department_name,
        String(program.offerings_count),
        String(program.sections_count),
        <Badge
          tone={
            program.readiness_status === "Ready"
              ? "success"
              : program.readiness_status === "Review"
                ? "warning"
                : "neutral"
          }
        >
          {program.readiness_status}
        </Badge>,
      ])}
    />
  );
}
