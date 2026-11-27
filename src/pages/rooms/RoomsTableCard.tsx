import { Search } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { Select } from "@/components/ui/Select";
import { rooms } from "@/data/mockData";

export function RoomsTableCard() {
  return (
    <Card>
      <div className="toolbar">
        <div className="search">
          <Search size={16} />
          <input placeholder="Search rooms or buildings..." />
        </div>
        <Select>
          <option>All room types</option>
        </Select>
        <Select>
          <option>All buildings</option>
        </Select>
      </div>
      <DataTable
        headers={[
          "Room",
          "Type",
          "Building",
          "Capacity",
          "Features",
          "Utilization",
        ]}
        rows={rooms.map((room) => [
          <div>
            <strong>{room.room}</strong>
            <small>{room.utilization > 88 ? "High demand" : "Available"}</small>
          </div>,
          room.type,
          room.building,
          room.capacity,
          room.features,
          <div className="util-cell">
            <span>{room.utilization}%</span>
            <div className="progress">
              <span style={{ width: `${room.utilization}%` }} />
            </div>
          </div>,
        ])}
      />
    </Card>
  );
}
