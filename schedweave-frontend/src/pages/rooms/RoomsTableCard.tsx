import { useState } from "react";
import { Search } from "lucide-react";
import type { ApiRoom } from "@/api/resources";
import { Card } from "@/components/ui/Card";
import { DataTable } from "@/components/ui/DataTable";
import { Select } from "@/components/ui/Select";

type RoomsTableCardProps = {
  rooms: readonly ApiRoom[];
  onRecordClosure: (room: ApiRoom) => void;
};

export function RoomsTableCard({
  rooms,
  onRecordClosure,
}: RoomsTableCardProps) {
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("All room types");
  const [buildingFilter, setBuildingFilter] = useState("All buildings");

  const roomTypes = Array.from(new Set(rooms.map((r) => r.room_type)));
  const buildings = Array.from(new Set(rooms.map((r) => r.building)));

  const filtered = rooms.filter((r) => {
    const q = query.trim().toLowerCase();
    const matchesQ =
      !q ||
      `${r.code} ${r.building} ${r.room_type} ${r.features.join(" ")}`
        .toLowerCase()
        .includes(q);
    const matchesType =
      typeFilter === "All room types" || r.room_type === typeFilter;
    const matchesBldg =
      buildingFilter === "All buildings" || r.building === buildingFilter;
    return matchesQ && matchesType && matchesBldg;
  });

  return (
    <Card>
      <div className="toolbar">
        <div className="search">
          <Search size={16} />
          <input
            placeholder="Search rooms or buildings..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <Select value={typeFilter} onChange={setTypeFilter}>
          <option value="All room types">All room types</option>
          {roomTypes.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </Select>
        <Select value={buildingFilter} onChange={setBuildingFilter}>
          <option value="All buildings">All buildings</option>
          {buildings.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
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
          "Action",
        ]}
        rows={filtered.map((room) => [
          <div>
            <strong>{room.code}</strong>
            <small>{room.demand_status}</small>
          </div>,
          room.room_type,
          room.building,
          room.capacity,
          room.features.join(", ") || "Standard",
          <div className="util-cell">
            <span>{room.utilization_percent}%</span>
            <div className="progress">
              <span style={{ width: `${room.utilization_percent}%` }} />
            </div>
          </div>,
          <button
            type="button"
            className="link"
            onClick={() => onRecordClosure(room)}
          >
            Log closure
          </button>,
        ])}
      />
    </Card>
  );
}
