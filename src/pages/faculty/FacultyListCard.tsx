import { Search } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { faculty } from "@/data/mockData";
import { cn } from "@/utils/cn";

type FacultyListCardProps = {
  selectedIndex: number;
  onSelect: (index: number) => void;
};

export function FacultyListCard({
  selectedIndex,
  onSelect,
}: FacultyListCardProps) {
  return (
    <Card>
      <div className="toolbar">
        <div className="search">
          <Search size={16} />
          <input placeholder="Search faculty..." />
        </div>
      </div>
      <div className="faculty-list">
        {faculty.map((member, index) => (
          <button
            key={member.name}
            onClick={() => onSelect(index)}
            className={cn("faculty-item", selectedIndex === index && "active")}
          >
            <span className="avatar">{member.initials}</span>
            <span>
              <strong>{member.name}</strong>
              <small>{member.department}</small>
            </span>
            <span className="load">
              <strong>
                {member.load}/{member.max}
              </strong>
              <small>units</small>
            </span>
          </button>
        ))}
      </div>
    </Card>
  );
}
