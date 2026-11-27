import { useCallback, useEffect, useState } from "react";
import { Check, Download, RefreshCw } from "lucide-react";
import {
  applyScheduleOverride,
  downloadScheduleXlsx,
  fetchScheduleDetail,
  fetchScheduleVersions,
  transitionScheduleVersion,
  type ApiScheduleDetail,
  type ApiScheduleEvent,
  type ApiScheduleVersion,
} from "@/api/schedules";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { halfHourSlotFromTime, WEEKDAYS } from "@/config/calendar";
import { EventEditModal } from "@/pages/workspace/EventEditModal";
import { TimetableGrid } from "@/pages/workspace/TimetableGrid";
import { WorkspaceToolbar } from "@/pages/workspace/WorkspaceToolbar";

export type EditableScheduleEvent = {
  id: number;
  code: string;
  title: string;
  section: string;
  facultyId: number | null;
  faculty: string;
  roomId: number | null;
  room: string;
  day: string;
  time: string;
  endTime: string;
  durationHours: number;
  lectureHours: number | null;
  labHours: number | null;
  sessionIndex: number;
  weeklyCount: number;
  isPinned: boolean;
  color: "blue" | "gold" | "teal" | "violet";
};

function toEditable(ev: ApiScheduleEvent): EditableScheduleEvent {
  return {
    id: ev.id,
    code: ev.course_code,
    title: ev.title,
    section: ev.section,
    facultyId: ev.faculty_id,
    faculty: ev.faculty_name ?? "Unassigned",
    roomId: ev.room_id,
    room: ev.room_code ?? "TBA",
    day:
      ev.day_index !== null && WEEKDAYS[ev.day_index]
        ? WEEKDAYS[ev.day_index]
        : "Monday",
    time: ev.start_time ?? "08:00",
    endTime: ev.end_time ?? "",
    durationHours: Math.round(((ev.duration_slots ?? 3) / 2) * 10) / 10,
    lectureHours: ev.lecture_hours ?? null,
    labHours: ev.lab_hours ?? null,
    sessionIndex: ev.session_index ?? 1,
    weeklyCount: ev.weekly_count ?? 1,
    isPinned: ev.is_pinned,
    color: ev.color,
  };
}

export function WorkspacePage() {
  const [detail, setDetail] = useState<ApiScheduleDetail | null>(null);
  const [versions, setVersions] = useState<ApiScheduleVersion[]>([]);
  const [selectedVersionId, setSelectedVersionId] = useState<number | undefined>(
    undefined,
  );
  const [showVersionPicker, setShowVersionPicker] = useState(false);
  const [filter, setFilter] = useState("All sections");
  const [editingEvent, setEditingEvent] = useState<EditableScheduleEvent | null>(
    null,
  );
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const loadWorkspace = useCallback(async (versionId?: number) => {
    try {
      const [det, vers] = await Promise.all([
        fetchScheduleDetail(versionId),
        fetchScheduleVersions(),
      ]);
      setDetail(det);
      setVersions(vers);
      setSelectedVersionId(det.version.id);
    } catch (err) {
      setStatusMessage(
        err instanceof Error ? err.message : "Failed to load timetable workspace.",
      );
    }
  }, []);

  useEffect(() => {
    void loadWorkspace(selectedVersionId);
  }, [loadWorkspace, selectedVersionId]);

  const events = (detail?.events ?? []).map(toEditable);
  const visibleEvents =
    filter === "All sections"
      ? events
      : events.filter((event) => event.section === filter);

  const handleCommitEdit = async (reason: string) => {
    if (!editingEvent || !detail) return;
    setSaving(true);
    setStatusMessage(null);
    try {
      const dayIndex = Math.max(
        0,
        WEEKDAYS.indexOf(editingEvent.day as (typeof WEEKDAYS)[number]),
      );
      const roomObj = detail.rooms.find((r) => r.code === editingEvent.room);
      const facObj = detail.faculty.find(
        (f) => f.full_name === editingEvent.faculty,
      );
      const res = await applyScheduleOverride(detail.version.id, {
        expected_revision: detail.version.revision,
        event_id: editingEvent.id,
        day_index: dayIndex,
        start_slot: halfHourSlotFromTime(editingEvent.time),
        room_id: roomObj?.id ?? editingEvent.roomId,
        faculty_id: facObj?.id ?? editingEvent.facultyId,
        pin_event: editingEvent.isPinned,
        reason: reason || "Manual timetable adjustment",
      });
      setEditingEvent(null);
      setStatusMessage(`${res.message} (Revision ${res.new_revision})`);
      await loadWorkspace(detail.version.id);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Override failed.");
    } finally {
      setSaving(false);
    }
  };

  const handleWorkflowAdvance = async () => {
    if (!detail) return;
    const action =
      detail.version.state === "Draft"
        ? "submit-review"
        : detail.version.state === "InReview"
          ? "approve"
          : "publish";
    setSaving(true);
    setStatusMessage(null);
    try {
      const res = await transitionScheduleVersion(
        detail.version.id,
        action,
        detail.version.revision,
      );
      setStatusMessage(res.message);
      await loadWorkspace(detail.version.id);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Workflow update failed.");
    } finally {
      setSaving(false);
    }
  };

  const workflowLabel =
    detail?.version.state === "Draft"
      ? "Submit for review"
      : detail?.version.state === "InReview"
        ? "Approve schedule"
        : detail?.version.state === "Approved"
          ? "Publish official"
          : "Published";

  return (
    <>
      <PageHeader
        page="workspace"
        action={
          <>
            <Button
              variant="secondary"
              icon={<Download size={15} />}
              disabled={!detail}
              onClick={() => detail && void downloadScheduleXlsx(detail.version.id)}
            >
              Export XLSX
            </Button>
            <Button
              variant="secondary"
              icon={<RefreshCw size={15} />}
              onClick={() => setShowVersionPicker((prev) => !prev)}
            >
              Version history ({versions.length})
            </Button>
            <Button
              icon={<Check size={15} />}
              disabled={saving || !detail || detail.version.state === "Published"}
              onClick={handleWorkflowAdvance}
            >
              {workflowLabel}
            </Button>
          </>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Workspace</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      {showVersionPicker && versions.length > 0 && (
        <div style={{ marginBottom: "12px", maxWidth: "420px" }}>
          <Select
            label="Select schedule version"
            value={String(selectedVersionId ?? "")}
            onChange={(val) => setSelectedVersionId(Number(val))}
          >
            {versions.map((v) => (
              <option key={v.id} value={v.id}>
                #{v.id} · {v.label} ({v.state} v{v.revision})
              </option>
            ))}
          </Select>
        </div>
      )}
      <WorkspaceToolbar
        version={detail?.version ?? null}
        sections={detail?.sections ?? []}
        filter={filter}
        visibleCount={visibleEvents.length}
        totalCount={events.length}
        onFilterChange={setFilter}
      />
      <TimetableGrid
        events={visibleEvents}
        dayDates={detail?.day_dates ?? {}}
        isValidated={detail?.version.is_hard_validated ?? true}
        onSelectEvent={setEditingEvent}
      />
      {editingEvent && detail && (
        <EventEditModal
          event={editingEvent}
          rooms={detail.rooms}
          faculty={detail.faculty}
          saving={saving}
          onChange={setEditingEvent}
          onClose={() => setEditingEvent(null)}
          onCommit={handleCommitEdit}
        />
      )}
    </>
  );
}
