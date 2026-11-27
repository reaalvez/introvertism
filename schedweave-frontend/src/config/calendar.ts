/** Pure structural UI calendar & option constants (no mock domain records). */

export const WEEKDAYS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
] as const;

export const ALL_DAYS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
] as const;

export const TEACHING_TIME_SLOTS = [
  "08:00",
  "09:00",
  "10:00",
  "11:00",
  "13:00",
  "14:00",
  "15:00",
  "16:00",
] as const;

export const PREFERENCE_LEVEL_OPTIONS = [
  "Preferred",
  "Available",
  "Avoid",
  "Unavailable",
] as const;

export type PreferenceLevelOption = (typeof PREFERENCE_LEVEL_OPTIONS)[number];

export const REPAIR_STEP_LABELS = [
  "Declare disruption",
  "Set protection scope",
  "Review repair diff",
  "Approve",
] as const;

export type CatalogTab = "Programs" | "Courses" | "Sections" | "Offerings";

export const CATALOG_TABS: readonly CatalogTab[] = [
  "Programs",
  "Courses",
  "Sections",
  "Offerings",
];

export function halfHourSlotFromTime(timeStr: string): number {
  const [hoursStr, minsStr] = timeStr.split(":");
  const hours = Number(hoursStr);
  const mins = Number(minsStr || 0);
  if (Number.isNaN(hours)) return 0;
  return Math.max(0, (hours - 8) * 2 + (mins >= 30 ? 1 : 0));
}

export function formatRelativeTime(isoDate: string): string {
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
