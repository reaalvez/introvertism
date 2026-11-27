import { Pencil } from "lucide-react";
import type { ApiOffering } from "@/api/catalog";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { DataTable } from "@/components/ui/DataTable";

type OfferingsTableProps = {
  offerings: readonly ApiOffering[];
  onEditOffering?: (offering: ApiOffering) => void;
};

function formatMeetingPattern(
  m: ApiOffering["meetings"][number],
): string {
  const perSessionHours = Math.round((m.duration_minutes / 60) * 10) / 10;
  const totalHours = Math.round(((m.weekly_count * m.duration_minutes) / 60) * 10) / 10;
  if (m.weekly_count > 1) {
    return `${m.meeting_kind} · ${m.weekly_count}× ${perSessionHours}h split (${totalHours}h/wk)`;
  }
  return `${m.meeting_kind} · ${perSessionHours}h straight block`;
}

export function OfferingsTable({ offerings, onEditOffering }: OfferingsTableProps) {
  return (
    <DataTable
      headers={[
        "Course",
        "Section",
        "Modality",
        "Session pattern",
        "Requirement",
        "",
      ]}
      rows={offerings.map((off) => [
        <strong>{off.course_code}</strong>,
        off.section_name,
        off.modality,
        off.meetings.length > 0
          ? off.meetings.map(formatMeetingPattern).join(", ")
          : "1× 1.5h block",
        <Badge tone={off.is_mandatory ? "blue" : "neutral"}>
          {off.is_mandatory ? "Mandatory" : "Elective"}
        </Badge>,
        onEditOffering ? (
          <Button
            variant="ghost"
            icon={<Pencil size={13} />}
            onClick={() => onEditOffering(off)}
          >
            Split / block
          </Button>
        ) : null,
      ])}
    />
  );
}
