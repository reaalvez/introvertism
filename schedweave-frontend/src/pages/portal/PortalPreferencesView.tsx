import { Fragment, useEffect, useState } from "react";
import { Save } from "lucide-react";
import {
  fetchPortalPreferences,
  savePortalPreferences,
} from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import {
  PREFERENCE_LEVEL_OPTIONS,
  TEACHING_TIME_SLOTS,
  WEEKDAYS,
  type PreferenceLevelOption,
} from "@/config/calendar";

type PortalPreferencesViewProps = {
  onSaved: () => Promise<void>;
};

export function PortalPreferencesView({ onSaved }: PortalPreferencesViewProps) {
  const [activeBrush, setActiveBrush] =
    useState<PreferenceLevelOption>("Preferred");
  const [slotMap, setSlotMap] = useState<Record<string, PreferenceLevelOption>>(
    {},
  );
  const [comments, setComments] = useState("");
  const [submissionStatus, setSubmissionStatus] = useState("Draft");
  const [termId, setTermId] = useState<number | undefined>(undefined);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchPortalPreferences()
      .then((data) => {
        if (cancelled) return;
        const map: Record<string, PreferenceLevelOption> = {};
        for (const s of data.slots) {
          map[`${s.day_index}-${s.start_time}`] = s.level;
        }
        setSlotMap(map);
        setComments(data.comments || "");
        setSubmissionStatus(data.submission_status);
        setTermId(data.term_id);
      })
      .catch((err) => {
        if (!cancelled) {
          setFeedback(
            err instanceof Error ? err.message : "Failed to load preferences.",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleToggleCell = (dayIndex: number, time: string) => {
    const key = `${dayIndex}-${time}`;
    setSlotMap((prev) => {
      const next = { ...prev };
      if (next[key] === activeBrush) {
        delete next[key];
      } else {
        next[key] = activeBrush;
      }
      return next;
    });
  };

  const handleSave = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      const slots = Object.entries(slotMap).map(([key, level]) => {
        const [dayStr, startTime] = key.split("-");
        return { day_index: Number(dayStr), start_time: startTime, level };
      });
      const res = await savePortalPreferences({ term_id: termId, slots, comments });
      setSubmissionStatus("Submitted");
      setFeedback(res.message);
      await onSaved();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Availability submission</h2>
          <p>
            Select a brush below and click grid slots. Hard unavailability is
            stored encrypted separately from soft preferences.
          </p>
        </div>
        <Badge tone="success">{submissionStatus}</Badge>
      </div>
      {feedback && (
        <div className="notice" style={{ marginBottom: "12px" }}>
          <span className="notice-dot" />
          <strong>Preferences</strong>
          <span>{feedback}</span>
        </div>
      )}
      <div className="preference-options">
        {PREFERENCE_LEVEL_OPTIONS.map((option, index) => (
          <button
            type="button"
            className={activeBrush === option ? "active" : ""}
            key={option}
            onClick={() => setActiveBrush(option)}
          >
            <i className={`p${index}`} />
            {option}
          </button>
        ))}
      </div>
      <div className="availability-grid compact">
        <div />
        {WEEKDAYS.map((day) => (
          <strong key={day}>{day.slice(0, 3)}</strong>
        ))}
        {TEACHING_TIME_SLOTS.slice(0, 6).map((time) => (
          <Fragment key={time}>
            <span>{time}</span>
            {WEEKDAYS.map((day, dayIndex) => {
              const level = slotMap[`${dayIndex}-${time}`];
              const slotClass =
                level === "Unavailable"
                  ? "unavailable"
                  : level === "Preferred" || level === "Available"
                    ? "available"
                    : "";
              return (
                <button
                  type="button"
                  title={`${day} ${time}: ${level ?? "No preference"}`}
                  className={slotClass}
                  key={`${day}-${time}`}
                  onClick={() => handleToggleCell(dayIndex, time)}
                />
              );
            })}
          </Fragment>
        ))}
      </div>
      <label style={{ display: "block", marginTop: "12px" }}>
        <span>Scheduling notes</span>
        <input
          style={{ width: "100%" }}
          placeholder="Optional note for the scheduling administrator..."
          value={comments}
          onChange={(e) => setComments(e.target.value)}
        />
      </label>
      <div className="modal-actions">
        <Button variant="secondary" onClick={() => setSlotMap({})}>
          Reset
        </Button>
        <Button
          disabled={saving}
          onClick={handleSave}
          icon={<Save size={15} />}
        >
          {saving ? "Encrypting & saving…" : "Save submission"}
        </Button>
      </div>
    </Card>
  );
}
