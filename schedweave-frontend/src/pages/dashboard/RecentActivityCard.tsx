import { useEffect, useState } from "react";
import { fetchRecentActivity, type ApiAuditEvent } from "@/api/dashboard";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { formatRelativeTime } from "@/config/calendar";

export function RecentActivityCard() {
  const [activities, setActivities] = useState<ApiAuditEvent[]>([]);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchRecentActivity(showAll ? 25 : 6)
      .then((apiEvents) => {
        if (cancelled) return;
        setActivities(apiEvents);
      })
      .catch(() => {
        if (!cancelled) setActivities([]);
      });
    return () => {
      cancelled = true;
    };
  }, [showAll]);

  return (
    <Card className="span-2">
      <div className="card-head">
        <div>
          <h2>Recent activity</h2>
          <p>Encrypted hash-chained administrative audit trail</p>
        </div>
        <button
          type="button"
          className="link"
          onClick={() => setShowAll((prev) => !prev)}
        >
          {showAll ? "Show recent" : "View audit log"}
        </button>
      </div>
      <div className="activity-list">
        {activities.length === 0 ? (
          <p>No audited activity recorded yet.</p>
        ) : (
          activities.map((activity) => (
            <div className="activity-row" key={activity.id}>
              <span className="avatar">{activity.actor_initials}</span>
              <div>
                <strong>{activity.actor_name}</strong>
                <p>{activity.description}</p>
              </div>
              <Badge>{activity.category}</Badge>
              <time>{formatRelativeTime(activity.created_at)}</time>
            </div>
          ))
        )}
      </div>
    </Card>
  );
}
