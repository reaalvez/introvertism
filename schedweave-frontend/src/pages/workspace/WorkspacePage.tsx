import { useEffect, useState } from "react";
import { Check, RefreshCw } from "lucide-react";
import { fetchActiveScheduleEvents } from "@/api/schedules";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { days, scheduleEvents, type ScheduleEvent } from "@/data/mockData";
import { EventEditModal } from "@/pages/workspace/EventEditModal";
import { TimetableGrid } from "@/pages/workspace/TimetableGrid";
import { WorkspaceToolbar } from "@/pages/workspace/WorkspaceToolbar";

export function WorkspacePage() {
  const [events, setEvents] = useState<ScheduleEvent[]>(scheduleEvents);
  const [filter, setFilter] = useState("All sections");
  const [editingEvent, setEditingEvent] = useState<ScheduleEvent | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchActiveScheduleEvents()
      .then((apiEvents) => {
        if (cancelled || apiEvents.length === 0) return;
        setEvents(
          apiEvents.map((ev) => ({
            id: ev.id,
            code: ev.course_code,
            title: ev.title,
            section: ev.section,
            faculty: ev.faculty_name ?? "Unassigned",
            room: ev.room_code ?? "TBA",
            day:
              ev.day_index !== null && days[ev.day_index]
                ? days[ev.day_index]
                : "Monday",
            time: ev.start_time ?? "08:00",
            color: ev.color,
          })),
        );
      })
      .catch(() => {
        // Retain fallback schedule events if API is unreachable.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const visibleEvents =
    filter === "All sections"
      ? events
      : events.filter((event) => event.section === filter);

  const handleCommitEdit = () => {
    if (!editingEvent) {
      return;
    }
    setEvents((prev) =>
      prev.map((event) => (event.id === editingEvent.id ? editingEvent : event)),
    );
    setEditingEvent(null);
  };

  return (
    <>
      <PageHeader
        page="workspace"
        action={
          <>
            <Button variant="secondary" icon={<RefreshCw size={15} />}>
              Version history
            </Button>
            <Button icon={<Check size={15} />}>Submit for review</Button>
          </>
        }
      />
      <WorkspaceToolbar filter={filter} onFilterChange={setFilter} />
      <TimetableGrid events={visibleEvents} onSelectEvent={setEditingEvent} />
      {editingEvent && (
        <EventEditModal
          event={editingEvent}
          onChange={setEditingEvent}
          onClose={() => setEditingEvent(null)}
          onCommit={handleCommitEdit}
        />
      )}
    </>
  );
}
