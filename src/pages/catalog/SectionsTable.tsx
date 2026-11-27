import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";
import { CATALOG_SECTIONS } from "@/data/catalogData";

export function SectionsTable() {
  return (
    <DataTable
      headers={[
        "Section",
        "Program",
        "Year level",
        "Students",
        "Offerings",
        "Status",
      ]}
      rows={CATALOG_SECTIONS.map((section) => [
        section.name,
        section.program,
        section.yearLevel,
        section.students,
        section.offerings,
        <Badge tone={section.statusTone}>{section.statusLabel}</Badge>,
      ])}
    />
  );
}
