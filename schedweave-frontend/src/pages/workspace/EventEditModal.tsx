import { useState } from "react";
import { Save, ShieldCheck, X } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { TEACHING_TIME_SLOTS, WEEKDAYS } from "@/config/calendar";
import type { EditableScheduleEvent } from "@/pages/workspace/WorkspacePage";

type EventEditModalProps = {
  event: EditableScheduleEvent;
  rooms: readonly { id: number; code: string }[];
  faculty: readonly { id: number; full_name: string }[];
  saving: boolean;
  onChange: (updated: EditableScheduleEvent) => void;
  onClose: () => void;
  onCommit: (reason: string) => void;
};

export function EventEditModal({
  event,
  rooms,
  faculty,
  saving,
  onChange,
  onClose,
  onCommit,
}: EventEditModalProps) {
  const [reason, setReason] = useState("Manual timetable adjustment");

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal" onMouseDown={(e) => e.stopPropagation()}>
        <div className="card-head">
          <div>
            <Badge tone="blue">{event.code}</Badge>
            <h2>Edit scheduled event</h2>
          </div>
          <button type="button" className="icon-btn" onClick={onClose}>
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
            {WEEKDAYS.map((day) => (
              <option key={day} value={day}>
                {day}
              </option>
            ))}
          </Select>
          <Select
            label="Start time"
            value={event.time}
            onChange={(time) => onChange({ ...event, time })}
          >
            {TEACHING_TIME_SLOTS.slice(0, 7).map((time) => (
              <option key={time} value={time}>
                {time}
              </option>
            ))}
          </Select>
          <Select
            label="Room"
            value={event.room}
            onChange={(room) => onChange({ ...event, room })}
          >
            {rooms.map((r) => (
              <option key={r.id} value={r.code}>
                {r.code}
              </option>
            ))}
          </Select>
          <Select
            label="Faculty"
            value={event.faculty}
            onChange={(member) => onChange({ ...event, faculty: member })}
          >
            {faculty.map((member) => (
              <option key={member.id} value={member.full_name}>
                {member.full_name}
              </option>
            ))}
          </Select>
        </div>
        <label style={{ display: "block", marginTop: "10px" }}>
          <span>Audit reason</span>
          <input
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            style={{ width: "100%" }}
          />
        </label>
        <div className="inline-note success">
          <ShieldCheck size={17} />
          <span>
            <strong>Server-side conflict check enabled</strong>
            <small>
              Hard constraints H02 (room), H03 (faculty), and H04 (section) are
              verified atomically on commit.
            </small>
          </span>
        </div>
        <label className="check-row">
          <input
            type="checkbox"
            checked={event.isPinned}
            onChange={(e) =>
              onChange({ ...event, isPinned: e.target.checked })
            }
          />
          <span>
            <strong>Pin this manual edit</strong>
            <small>Future solver runs will treat this placement as locked.</small>
          </span>
        </label>
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            disabled={saving}
            onClick={() => onCommit(reason)}
            icon={<Save size={15} />}
          >
            {saving ? "Validating…" : "Commit change"}
          </Button>
        </div>
      </div>
    </div>
  );
}
