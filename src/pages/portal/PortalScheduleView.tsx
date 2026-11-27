import { ArrowRight, Check, Download } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { scheduleEvents } from "@/data/mockData";
import { PORTAL_PREFERENCE_SUMMARY } from "@/data/portalData";

type PortalScheduleViewProps = {
  onEditPreferences: () => void;
};

export function PortalScheduleView({
  onEditPreferences,
}: PortalScheduleViewProps) {
  const personalEvents = scheduleEvents.filter((event) =>
    event.faculty.includes("Santos"),
  );

  return (
    <div className="portal-grid">
      <Card>
        <div className="card-head">
          <div>
            <h2>This week</h2>
            <p>AY 2026–2027 · First Semester</p>
          </div>
          <Button variant="secondary" icon={<Download size={15} />}>
            Download
          </Button>
        </div>
        <div className="personal-list">
          {personalEvents.map((event) => (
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
              <Badge tone="success">Confirmed</Badge>
            </div>
          ))}
        </div>
      </Card>
      <Card>
        <h2>Preference summary</h2>
        <div className="preference-score">
          <strong>87%</strong>
          <span>preferences satisfied</span>
        </div>
        <div className="summary-list">
          {PORTAL_PREFERENCE_SUMMARY.map((item) => (
            <span key={item}>
              <Check size={15} /> {item}
            </span>
          ))}
        </div>
        <button className="text-action" onClick={onEditPreferences}>
          Update preferences <ArrowRight size={14} />
        </button>
      </Card>
    </div>
  );
}
