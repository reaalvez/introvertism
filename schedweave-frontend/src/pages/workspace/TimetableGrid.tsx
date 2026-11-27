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

export function TimetableGrid({
  events,
  dayDates,
  isValidated,
  onSelectEvent,
}: TimetableGridProps) {
  const visibleTimes = TEACHING_TIME_SLOTS.slice(0, 7);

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
          visibleTimes.map((time, timeIndex) => (
            <div
              className="grid-cell"
              style={{ gridColumn: dayIndex + 2, gridRow: timeIndex + 2 }}
              key={day + time}
            />
          )),
        )}
        {events.map((event) => {
          const dayIndex = Math.max(
            0,
            WEEKDAYS.indexOf(event.day as (typeof WEEKDAYS)[number]),
          );
          const timeIndex = Math.max(
            0,
            TEACHING_TIME_SLOTS.indexOf(
              event.time as (typeof TEACHING_TIME_SLOTS)[number],
            ),
          );
          return (
            <button
              type="button"
              onClick={() => onSelectEvent(event)}
              key={event.id}
              className={cn("event", event.color)}
              style={{
                gridColumn: dayIndex + 2,
                gridRow: `${timeIndex + 2} / span 2`,
              }}
            >
              <span>
                {event.code}
                {event.isPinned ? " · Pinned" : ""}
              </span>
              <strong>{event.title}</strong>
              <small>
                {event.section} · {event.room}
              </small>
              <small>{event.faculty}</small>
            </button>
          );
        })}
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
