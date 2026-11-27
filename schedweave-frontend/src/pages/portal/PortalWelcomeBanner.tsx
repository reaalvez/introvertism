import type { ApiPortalSchedule } from "@/api/operations";

type PortalWelcomeBannerProps = {
  profile: ApiPortalSchedule["profile"] | null;
};

export function PortalWelcomeBanner({ profile }: PortalWelcomeBannerProps) {
  const pct = profile
    ? Math.min(
        100,
        Math.round((profile.assigned_units / Math.max(profile.max_units, 1)) * 100),
      )
    : 0;

  return (
    <div className="portal-welcome">
      <div className="avatar big">{profile?.initials ?? "FA"}</div>
      <div>
        <p>Welcome back,</p>
        <h2>{profile?.full_name ?? "Loading faculty profile…"}</h2>
        <span>
          {profile
            ? `${profile.department} · ${profile.employment_status}`
            : "Fetching encrypted profile…"}
        </span>
      </div>
      <div>
        <small>Current workload</small>
        <strong>
          {profile
            ? `${profile.assigned_units} / ${profile.max_units} units`
            : "—"}
        </strong>
        <div className="progress">
          <span style={{ width: `${pct}%` }} />
        </div>
      </div>
    </div>
  );
}
