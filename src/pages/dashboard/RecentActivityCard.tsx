import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { RECENT_ACTIVITIES } from "@/data/dashboardData";

export function RecentActivityCard() {
  return (
    <Card className="span-2">
      <div className="card-head">
        <div>
          <h2>Recent activity</h2>
          <p>Audit-ready administrative actions</p>
        </div>
        <button className="link">View audit log</button>
      </div>
      <div className="activity-list">
        {RECENT_ACTIVITIES.map((activity) => (
          <div className="activity-row" key={activity.description}>
            <span className="avatar">{activity.initials}</span>
            <div>
              <strong>{activity.actor}</strong>
              <p>{activity.description}</p>
            </div>
            <Badge>{activity.category}</Badge>
            <time>{activity.timestamp}</time>
          </div>
        ))}
      </div>
    </Card>
  );
}
