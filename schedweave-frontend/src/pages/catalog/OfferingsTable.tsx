import type { ApiOffering } from "@/api/catalog";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";

type OfferingsTableProps = {
  offerings: readonly ApiOffering[];
};

export function OfferingsTable({ offerings }: OfferingsTableProps) {
  return (
    <DataTable
      headers={[
        "Course",
        "Section",
        "Modality",
        "Meeting requirements",
        "Requirement",
      ]}
      rows={offerings.map((off) => [
        <strong>{off.course_code}</strong>,
        off.section_name,
        off.modality,
        off.meetings.length > 0
          ? off.meetings
              .map(
                (m) =>
                  `${m.meeting_kind} · ${m.weekly_count}× ${m.duration_minutes} min`,
              )
              .join(", ")
          : "1× 90 min",
        <Badge tone={off.is_mandatory ? "blue" : "neutral"}>
          {off.is_mandatory ? "Mandatory" : "Elective"}
        </Badge>,
      ])}
    />
  );
}
