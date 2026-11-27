import { SlidersHorizontal } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { WORKSPACE_SECTION_FILTERS } from "@/data/workspaceData";

type WorkspaceToolbarProps = {
  filter: string;
  onFilterChange: (value: string) => void;
};

export function WorkspaceToolbar({
  filter,
  onFilterChange,
}: WorkspaceToolbarProps) {
  return (
    <div className="workspace-bar">
      <div>
        <Badge tone="warning">Draft v8</Badge>
        <span>Last saved 4 minutes ago</span>
      </div>
      <div>
        <Select value={filter} onChange={onFilterChange}>
          {WORKSPACE_SECTION_FILTERS.map((option) => (
            <option key={option}>{option}</option>
          ))}
        </Select>
        <Button variant="secondary" icon={<SlidersHorizontal size={15} />}>
          Filters
        </Button>
      </div>
    </div>
  );
}
