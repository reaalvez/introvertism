import { ShieldCheck } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { days, times, type ScheduleEvent } from "@/data/mockData";
import { WORKSPACE_DAY_DATES } from "@/data/workspaceData";
import { cn } from "@/utils/cn";

type TimetableGridProps = {
  events: readonly ScheduleEvent[];
  onSelectEvent: (event: ScheduleEvent) => void;
};

export function TimetableGrid({ events, onSelectEvent }: TimetableGridProps) {
  const visibleTimes = times.slice(0, 7);

  return (
    <Card className="timetable-card">
      <div className="timetable">
        <div className="time-head" />
        {days.map((day) => (
          <div className="day-head" key={day}>
            <strong>{day}</strong>
            <span>{WORKSPACE_DAY_DATES[day]}</span>
          </div>
        ))}
        {visibleTimes.map((time, timeIndex) => (
          <div className="time-row" style={{ gridRow: timeIndex + 2 }} key={time}>
            {time}
          </div>
        ))}
        {days.map((day, dayIndex) =>
          visibleTimes.map((time, timeIndex) => (
            <div
              className="grid-cell"
              style={{ gridColumn: dayIndex + 2, gridRow: timeIndex + 2 }}
              key={day + time}
            />
          )),
        )}
        {events.map((event) => {
          const dayIndex = days.indexOf(event.day);
          const timeIndex = times.indexOf(event.time);
          return (
            <button
              onClick={() => onSelectEvent(event)}
              key={event.id}
              className={cn("event", event.color)}
              style={{
                gridColumn: dayIndex + 2,
                gridRow: `${timeIndex + 2} / span 2`,
              }}
            >
              <span>{event.code}</span>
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
          <ShieldCheck size={15} /> Independently validated · 0 hard conflicts
        </span>
      </div>
    </Card>
  );
}
