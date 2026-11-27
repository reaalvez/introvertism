import { useState } from "react";
import { Check, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { scheduleEvents, type ScheduleEvent } from "@/data/mockData";
import { EventEditModal } from "@/pages/workspace/EventEditModal";
import { TimetableGrid } from "@/pages/workspace/TimetableGrid";
import { WorkspaceToolbar } from "@/pages/workspace/WorkspaceToolbar";

export function WorkspacePage() {
  const [events, setEvents] = useState(scheduleEvents);
  const [filter, setFilter] = useState("All sections");
  const [editingEvent, setEditingEvent] = useState<ScheduleEvent | null>(null);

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
