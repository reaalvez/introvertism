import { Search } from "lucide-react";
import type { ApiFaculty } from "@/api/resources";
import { Card } from "@/components/ui/Card";
import { cn } from "@/utils/cn";

type FacultyListCardProps = {
  members: readonly ApiFaculty[];
  selectedId: number | null;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onSelect: (id: number) => void;
};

export function FacultyListCard({
  members,
  selectedId,
  searchQuery,
  onSearchChange,
  onSelect,
}: FacultyListCardProps) {
  return (
    <Card>
      <div className="toolbar">
        <div className="search">
          <Search size={16} />
          <input
            placeholder="Search faculty..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>
      </div>
      <div className="faculty-list">
        {members.map((member) => (
          <button
            type="button"
            key={member.id}
            onClick={() => onSelect(member.id)}
            className={cn("faculty-item", selectedId === member.id && "active")}
          >
            <span className="avatar">{member.initials}</span>
            <span>
              <strong>{member.full_name}</strong>
              <small>{member.department_name}</small>
            </span>
            <span className="load">
              <strong>
                {member.assigned_units}/{member.max_units}
              </strong>
              <small>units</small>
            </span>
          </button>
        ))}
      </div>
    </Card>
  );
}
