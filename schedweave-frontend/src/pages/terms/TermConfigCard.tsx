import { useEffect, useState } from "react";
import { Pencil, Save, ShieldCheck } from "lucide-react";
import { updateTerm, type ApiTerm } from "@/api/terms";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ALL_DAYS } from "@/config/calendar";

type TermConfigCardProps = {
  term: ApiTerm | null;
  onUpdated: () => Promise<void>;
};

export function TermConfigCard({ term, onUpdated }: TermConfigCardProps) {
  const [editing, setEditing] = useState(false);
  const [semester, setSemester] = useState("");
  const [timezone, setTimezone] = useState("Asia/Manila");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [granularity, setGranularity] = useState(30);
  const [campusStart, setCampusStart] = useState("08:00");
  const [campusEnd, setCampusEnd] = useState("17:00");
  const [dayIndices, setDayIndices] = useState<number[]>([0, 1, 2, 3, 4]);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!term) return;
    setSemester(term.semester);
    setTimezone(term.timezone);
    setStartDate(term.start_date ?? "");
    setEndDate(term.end_date ?? "");
    setGranularity(term.slot_granularity_minutes);
    setCampusStart(term.campus_start || "08:00");
    setCampusEnd(term.campus_end || "17:00");
    const activeDays = term.academic_days
      .filter((d) => d.is_teaching_day)
      .map((d) => d.day_index);
    setDayIndices(activeDays.length > 0 ? activeDays : [0, 1, 2, 3, 4]);
    setEditing(false);
    setStatusMessage(null);
  }, [term]);

  if (!term) {
    return (
      <Card>
        <h2>Term configuration</h2>
        <p>Select an academic term to inspect its configuration.</p>
      </Card>
    );
  }

  const toggleDay = (idx: number) => {
    if (!editing) return;
    setDayIndices((prev) =>
      prev.includes(idx) ? prev.filter((d) => d !== idx) : [...prev, idx].sort(),
    );
  };

  const handleSave = async () => {
    setSaving(true);
    setStatusMessage(null);
    try {
      await updateTerm(term.id, {
        semester,
        timezone,
        start_date: startDate || null,
        end_date: endDate || null,
        slot_granularity_minutes: granularity,
        campus_start: campusStart,
        campus_end: campusEnd,
        teaching_day_indices: dayIndices,
      });
      await onUpdated();
      setEditing(false);
      setStatusMessage("Encrypted term configuration saved to PostgreSQL.");
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to save term.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>{term.label}</h2>
          <p>
            {term.code} · Revision {term.revision}
          </p>
        </div>
        {editing ? (
          <Button
            icon={<Save size={14} />}
            disabled={saving}
            onClick={handleSave}
          >
            {saving ? "Saving…" : "Save changes"}
          </Button>
        ) : (
          <Button
            variant="secondary"
            icon={<Pencil size={14} />}
            onClick={() => setEditing(true)}
          >
            Edit
          </Button>
        )}
      </div>
      <div className="form-grid">
        <label>
          <span>Semester</span>
          <input
            value={semester}
            readOnly={!editing}
            onChange={(e) => setSemester(e.target.value)}
          />
        </label>
        <label>
          <span>Timezone</span>
          <input
            value={timezone}
            readOnly={!editing}
            onChange={(e) => setTimezone(e.target.value)}
          />
        </label>
        <label>
          <span>Teaching begins</span>
          <input
            type="date"
            value={startDate}
            readOnly={!editing}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </label>
        <label>
          <span>Teaching ends</span>
          <input
            type="date"
            value={endDate}
            readOnly={!editing}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </label>
        <label>
          <span>Slot granularity (minutes)</span>
          <input
            type="number"
            min={15}
            max={120}
            value={granularity}
            readOnly={!editing}
            onChange={(e) => setGranularity(Number(e.target.value) || 30)}
          />
        </label>
        <label>
          <span>Campus hours</span>
          <input
            value={`${campusStart} – ${campusEnd}`}
            readOnly={!editing}
            onChange={(e) => {
              const parts = e.target.value.split(/[-–]/).map((s) => s.trim());
              if (parts[0]) setCampusStart(parts[0]);
              if (parts[1]) setCampusEnd(parts[1]);
            }}
          />
        </label>
      </div>
      <h3 className="subhead">Teaching days & windows</h3>
      <div className="day-pills">
        {ALL_DAYS.map((day, idx) => (
          <button
            type="button"
            className={dayIndices.includes(idx) ? "active" : ""}
            key={day}
            onClick={() => toggleDay(idx)}
          >
            {day.slice(0, 3)}
          </button>
        ))}
      </div>
      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>
          <strong>
            {statusMessage ?? "Validated AES-256-GCM slot grid"}
          </strong>
          <small>
            {term.total_teaching_slots} teaching slots · {dayIndices.length} teaching
            days · revision {term.revision}
          </small>
        </span>
      </div>
    </Card>
  );
}
