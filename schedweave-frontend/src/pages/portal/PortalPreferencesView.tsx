import { Fragment } from "react";
import { Save } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { days, times } from "@/data/mockData";
import { PORTAL_PREFERENCE_OPTIONS } from "@/data/portalData";

export function PortalPreferencesView() {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Availability submission</h2>
          <p>
            Window closes August 2, 2026 · hard unavailability is distinct from
            preferences
          </p>
        </div>
        <Badge tone="success">Submitted</Badge>
      </div>
      <div className="preference-options">
        {PORTAL_PREFERENCE_OPTIONS.map((option, index) => (
          <button className={index === 0 ? "active" : ""} key={option}>
            <i className={`p${index}`} />
            {option}
          </button>
        ))}
      </div>
      <div className="availability-grid compact">
        <div />
        {days.map((day) => (
          <strong key={day}>{day.slice(0, 3)}</strong>
        ))}
        {times.slice(0, 6).map((time) => (
          <Fragment key={time}>
            <span>{time}</span>
            {days.map((day, dayIndex) => {
              const slotClass =
                (dayIndex + time.charCodeAt(1)) % 5 === 0
                  ? "unavailable"
                  : dayIndex % 3 === 0
                    ? "available"
                    : "";
              return <button className={slotClass} key={day + time} />;
            })}
          </Fragment>
        ))}
      </div>
      <div className="modal-actions">
        <Button variant="secondary">Reset</Button>
        <Button icon={<Save size={15} />}>Save submission</Button>
      </div>
    </Card>
  );
}
