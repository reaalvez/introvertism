import { Save, ShieldCheck, X } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { days, faculty, rooms, times, type ScheduleEvent } from "@/data/mockData";

type EventEditModalProps = {
  event: ScheduleEvent;
  onChange: (updated: ScheduleEvent) => void;
  onClose: () => void;
  onCommit: () => void;
};

export function EventEditModal({
  event,
  onChange,
  onClose,
  onCommit,
}: EventEditModalProps) {
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal" onMouseDown={(e) => e.stopPropagation()}>
        <div className="card-head">
          <div>
            <Badge tone="blue">{event.code}</Badge>
            <h2>Edit scheduled event</h2>
          </div>
          <button className="icon-btn" onClick={onClose}>
            <X size={18} />
          </button>
        </div>
        <p>
          {event.title} · {event.section}
        </p>
        <div className="form-grid">
          <Select
            label="Day"
            value={event.day}
            onChange={(day) => onChange({ ...event, day })}
          >
            {days.map((day) => (
              <option key={day}>{day}</option>
            ))}
          </Select>
          <Select
            label="Start time"
            value={event.time}
            onChange={(time) => onChange({ ...event, time })}
          >
            {times.map((time) => (
              <option key={time}>{time}</option>
            ))}
          </Select>
          <Select
            label="Room"
            value={event.room}
            onChange={(room) => onChange({ ...event, room })}
          >
            {rooms.map((room) => (
              <option key={room.room}>{room.room}</option>
            ))}
          </Select>
          <Select
            label="Faculty"
            value={event.faculty}
            onChange={(member) => onChange({ ...event, faculty: member })}
          >
            {faculty.map((member) => (
              <option key={member.name}>{member.name}</option>
            ))}
          </Select>
        </div>
        <div className="inline-note success">
          <ShieldCheck size={17} />
          <span>
            <strong>Proposed move is valid</strong>
            <small>No hard conflicts · estimated soft penalty +8</small>
          </span>
        </div>
        <label className="check-row">
          <input type="checkbox" />
          <span>
            <strong>Pin this manual edit</strong>
            <small>Future runs must respect this placement.</small>
          </span>
        </label>
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={onCommit} icon={<Save size={15} />}>
            Commit change
          </Button>
        </div>
      </div>
    </div>
  );
}
