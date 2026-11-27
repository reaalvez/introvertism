import { useEffect, useState } from "react";
import { fetchRecentActivity } from "@/api/dashboard";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { RECENT_ACTIVITIES, type RecentActivity } from "@/data/dashboardData";

function formatRelativeTime(isoDate: string): string {
  const parsed = Date.parse(isoDate);
  if (Number.isNaN(parsed)) {
    return isoDate;
  }
  const diffMinutes = Math.max(0, Math.round((Date.now() - parsed) / 60000));
  if (diffMinutes < 1) return "Just now";
  if (diffMinutes < 60) return `${diffMinutes} min ago`;
  const diffHours = Math.round(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours} hr${diffHours === 1 ? "" : "s"} ago`;
  return new Date(parsed).toLocaleDateString();
}

export function RecentActivityCard() {
  const [activities, setActivities] =
    useState<readonly RecentActivity[]>(RECENT_ACTIVITIES);

  useEffect(() => {
    let cancelled = false;
    fetchRecentActivity()
      .then((apiEvents) => {
        if (cancelled || apiEvents.length === 0) return;
        setActivities(
          apiEvents.map((ev) => ({
            initials: ev.actor_initials,
            actor: ev.actor_name,
            description: ev.description,
            timestamp: formatRelativeTime(ev.created_at),
            category: ev.category,
          })),
        );
      })
      .catch(() => {
        // Retain fallback mock activity if API is unreachable.
      });
    return () => {
      cancelled = true;
    };
  }, []);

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
        {activities.map((activity) => (
          <div className="activity-row" key={`${activity.actor}-${activity.description}`}>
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
