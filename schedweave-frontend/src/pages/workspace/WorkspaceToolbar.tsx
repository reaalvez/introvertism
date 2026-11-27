import type { ApiScheduleVersion } from "@/api/schedules";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { formatRelativeTime } from "@/config/calendar";

type WorkspaceToolbarProps = {
  version: ApiScheduleVersion | null;
  sections: readonly string[];
  filter: string;
  visibleCount: number;
  totalCount: number;
  onFilterChange: (value: string) => void;
};

export function WorkspaceToolbar({
  version,
  sections,
  filter,
  visibleCount,
  totalCount,
  onFilterChange,
}: WorkspaceToolbarProps) {
  const options = ["All sections", ...sections];

  return (
    <div className="workspace-bar">
      <div>
        <Badge
          tone={
            version?.state === "Published"
              ? "success"
              : version?.state === "Approved"
                ? "blue"
                : "warning"
          }
        >
          {version ? `${version.state} v${version.revision}` : "Loading…"}
        </Badge>
        <span>
          {version
            ? `Updated ${formatRelativeTime(version.updated_at)} · Showing ${visibleCount} of ${totalCount} classes`
            : "Loading version metadata…"}
        </span>
      </div>
      <div>
        <Select value={filter} onChange={onFilterChange}>
          {options.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </Select>
      </div>
    </div>
  );
}
