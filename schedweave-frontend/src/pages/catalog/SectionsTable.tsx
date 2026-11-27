import type { ApiSection } from "@/api/catalog";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";

type SectionsTableProps = {
  sections: readonly ApiSection[];
};

function ordinalYear(year: number): string {
  const suffixes = ["th", "st", "nd", "rd"];
  const mod = year % 100;
  const suffix = suffixes[(mod - 20) % 10] || suffixes[mod] || suffixes[0];
  return `${year}${suffix} year`;
}

export function SectionsTable({ sections }: SectionsTableProps) {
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
      rows={sections.map((section) => [
        section.name,
        section.program_code,
        ordinalYear(section.year_level),
        String(section.expected_size),
        String(section.offerings_count),
        <Badge tone={section.offerings_count > 0 ? "success" : "warning"}>
          {section.status_label}
        </Badge>,
      ])}
    />
  );
}
