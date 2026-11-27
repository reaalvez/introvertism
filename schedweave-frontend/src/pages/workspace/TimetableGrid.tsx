import { ShieldCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { TEACHING_TIME_SLOTS, WEEKDAYS } from "@/config/calendar";
import type { EditableScheduleEvent } from "@/pages/workspace/WorkspacePage";
import { cn } from "@/utils/cn";

type TimetableGridProps = {
  events: readonly EditableScheduleEvent[];
  dayDates: Record<string, string>;
  isValidated: boolean;
  onSelectEvent: (event: EditableScheduleEvent) => void;
};

function formatHoursTag(event: EditableScheduleEvent): string {
  const parts: string[] = [`${event.durationHours}h`];
  if (event.weeklyCount > 1) {
    parts.push(`Session ${event.sessionIndex}/${event.weeklyCount}`);
  } else if (
    event.lectureHours !== null &&
    event.labHours !== null &&
    event.lectureHours + event.labHours > 0
  ) {
    const breakdown: string[] = [];
    if (event.lectureHours > 0) breakdown.push(`${event.lectureHours}L`);
    if (event.labHours > 0) breakdown.push(`${event.labHours}Lab`);
    if (breakdown.length > 0) parts.push(breakdown.join("/"));
  }
  return parts.join(" · ");
}

export function TimetableGrid({
  events,
  dayDates,
  isValidated,
  onSelectEvent,
}: TimetableGridProps) {
  const visibleTimes = TEACHING_TIME_SLOTS;

  // Group concurrent events by (day, startTime) so parallel classes across
  // different sections/rooms stack cleanly inside the cell instead of covering each other.
  const eventsByCell = new Map<string, EditableScheduleEvent[]>();
  for (const event of events) {
    const day = WEEKDAYS.includes(event.day as (typeof WEEKDAYS)[number])
      ? event.day
      : WEEKDAYS[0];
    const slot = visibleTimes.includes(
      event.time as (typeof visibleTimes)[number],
    )
      ? event.time
      : visibleTimes[0];
    const key = `${day}::${slot}`;
    const bucket = eventsByCell.get(key);
    if (bucket) {
      bucket.push(event);
    } else {
      eventsByCell.set(key, [event]);
    }
  }

  return (
    <Card className="timetable-card">
      <div className="timetable">
        <div className="time-head" />
        {WEEKDAYS.map((day) => (
          <div className="day-head" key={day}>
            <strong>{day}</strong>
            <span>{dayDates[day] ?? ""}</span>
          </div>
        ))}
        {visibleTimes.map((time, timeIndex) => (
          <div className="time-row" style={{ gridRow: timeIndex + 2 }} key={time}>
            {time}
          </div>
        ))}
        {WEEKDAYS.map((day, dayIndex) =>
          visibleTimes.map((time, timeIndex) => {
            const cellEvents = eventsByCell.get(`${day}::${time}`) ?? [];
            return (
              <div
                className="grid-cell"
                style={{ gridColumn: dayIndex + 2, gridRow: timeIndex + 2 }}
                key={day + time}
              >
                {cellEvents.map((event) => (
                  <button
                    type="button"
                    onClick={() => onSelectEvent(event)}
                    key={event.id}
                    className={cn("event", event.color)}
                    title={`${event.code} ${event.title} · ${event.section} · ${event.room} · ${event.faculty}${event.endTime ? ` (${event.time}–${event.endTime})` : ""}`}
                  >
                    <span className="event-top">
                      <span>
                        {event.code}
                        {event.isPinned ? " · Pinned" : ""}
                      </span>
                      {event.endTime && (
                        <time>
                          {event.time}–{event.endTime}
                        </time>
                      )}
                    </span>
                    <strong>{event.title}</strong>
                    <small>
                      {event.section} · {event.room}
                    </small>
                    <small>
                      {event.faculty} · {formatHoursTag(event)}
                    </small>
                  </button>
                ))}
              </div>
            );
          }),
        )}
      </div>
      <div className="timetable-footer">
        <span>
          <i className="blue" />
          Lecture
        </span>
        <span>
          <i className="teal" />
          Computer laboratory
        </span>
        <span>
          <i className="violet" />
          Project / flexible
        </span>
        <span>
          <i className="gold" />
          General education
        </span>
        <span className="push">
          <ShieldCheck size={15} />{" "}
          {isValidated
            ? "Independently validated · 0 hard conflicts"
            : "Pending validation"}
        </span>
      </div>
    </Card>
  );
}
