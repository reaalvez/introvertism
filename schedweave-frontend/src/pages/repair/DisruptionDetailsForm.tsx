import { Select } from "@/components/ui/Select";
import { WEEKDAYS } from "@/config/calendar";

type DisruptionDetailsFormProps = {
  disruptionType: string;
  affectedResourceId: number;
  notes: string;
  rooms: readonly { id: number; code: string }[];
  faculty: readonly { id: number; full_name: string }[];
  onDisruptionTypeChange: (value: string) => void;
  onAffectedResourceChange: (value: number) => void;
  onNotesChange: (value: string) => void;
};

export function DisruptionDetailsForm({
  disruptionType,
  affectedResourceId,
  notes,
  rooms,
  faculty,
  onDisruptionTypeChange,
  onAffectedResourceChange,
  onNotesChange,
}: DisruptionDetailsFormProps) {
  return (
    <div className="stack-form">
      <Select
        label="Disruption type"
        value={disruptionType}
        onChange={onDisruptionTypeChange}
      >
        <option value="RoomClosure">Room unavailable / closure</option>
        <option value="FacultyUnavailable">Faculty unavailable</option>
        <option value="SlotBlocked">Day / slot blocked</option>
      </Select>
      {disruptionType === "RoomClosure" ? (
        <Select
          label="Affected room"
          value={String(affectedResourceId)}
          onChange={(val) => onAffectedResourceChange(Number(val))}
        >
          {rooms.map((r) => (
            <option key={r.id} value={r.id}>
              {r.code}
            </option>
          ))}
        </Select>
      ) : disruptionType === "FacultyUnavailable" ? (
        <Select
          label="Affected faculty"
          value={String(affectedResourceId)}
          onChange={(val) => onAffectedResourceChange(Number(val))}
        >
          {faculty.map((f) => (
            <option key={f.id} value={f.id}>
              {f.full_name}
            </option>
          ))}
        </Select>
      ) : (
        <Select
          label="Blocked teaching day"
          value={String(affectedResourceId)}
          onChange={(val) => onAffectedResourceChange(Number(val))}
        >
          {WEEKDAYS.map((day, idx) => (
            <option key={day} value={idx}>
              {day}
            </option>
          ))}
        </Select>
      )}
      <label>
        <span>Reason</span>
        <textarea
          value={notes}
          onChange={(e) => onNotesChange(e.target.value)}
        />
      </label>
    </div>
  );
}
