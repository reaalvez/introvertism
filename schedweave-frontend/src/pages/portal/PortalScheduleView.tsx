import { ArrowRight, Check, Download } from "lucide-react";
import type { ApiPortalSchedule } from "@/api/operations";
import { downloadScheduleCsv } from "@/api/schedules";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

type PortalScheduleViewProps = {
  schedule: ApiPortalSchedule | null;
  onEditPreferences: () => void;
};

export function PortalScheduleView({
  schedule,
  onEditPreferences,
}: PortalScheduleViewProps) {
  const personalEvents = schedule?.events ?? [];
  const summaryBullets = schedule?.preference_summary ?? [];

  return (
    <div className="portal-grid">
      <Card>
        <div className="card-head">
          <div>
            <h2>This week</h2>
            <p>
              {schedule
                ? `${schedule.term_label} · ${schedule.semester}`
                : "Loading term schedule…"}
            </p>
          </div>
          <Button
            variant="secondary"
            icon={<Download size={15} />}
            disabled={!schedule?.version_id}
            onClick={() =>
              schedule?.version_id && void downloadScheduleCsv(schedule.version_id)
            }
          >
            Download
          </Button>
        </div>
        <div className="personal-list">
          {personalEvents.length === 0 ? (
            <p>No scheduled classes assigned for this term yet.</p>
          ) : (
            personalEvents.map((event) => (
              <div key={event.id}>
                <span>
                  <strong>{event.day.slice(0, 3)}</strong>
                  <small>{event.time}</small>
                </span>
                <i className={event.color} />
                <div>
                  <strong>
                    {event.code} · {event.title}
                  </strong>
                  <p>
                    {event.section} · {event.room}
                  </p>
                </div>
                <Badge tone="success">{event.status}</Badge>
              </div>
            ))
          )}
        </div>
      </Card>
      <Card>
        <h2>Preference summary</h2>
        <div className="preference-score">
          <strong>{schedule ? `${schedule.preference_score}%` : "—"}</strong>
          <span>preferences satisfied</span>
        </div>
        <div className="summary-list">
          {summaryBullets.map((item) => (
            <span key={item}>
              <Check size={15} /> {item}
            </span>
          ))}
        </div>
        <button type="button" className="text-action" onClick={onEditPreferences}>
          Update preferences <ArrowRight size={14} />
        </button>
      </Card>
    </div>
  );
}
