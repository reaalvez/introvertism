import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";
import { CATALOG_PROGRAMS } from "@/data/catalogData";

export function ProgramsTable() {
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
      rows={CATALOG_PROGRAMS.map((program) => [
        program.name,
        program.code,
        program.department,
        program.offerings,
        program.sections,
        <Badge tone={program.readinessTone}>{program.readinessLabel}</Badge>,
      ])}
    />
  );
}
