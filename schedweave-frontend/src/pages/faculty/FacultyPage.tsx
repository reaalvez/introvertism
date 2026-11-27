import { useCallback, useEffect, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import {
  fetchCourses,
  fetchDepartments,
  type ApiCourse,
  type ApiDepartment,
} from "@/api/catalog";
import {
  createFaculty,
  fetchAdminChangeRequests,
  fetchFaculty,
  reviewChangeRequest,
  updateFacultyCourseHours,
  updateFacultyPreferences,
  updateFacultyQualifications,
  type ApiAdminChangeRequest,
  type ApiFaculty,
} from "@/api/resources";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { formatRelativeTime, WEEKDAYS } from "@/config/calendar";
import { FacultyAvailabilityCard } from "@/pages/faculty/FacultyAvailabilityCard";
import { FacultyListCard } from "@/pages/faculty/FacultyListCard";
import { useAvailabilitySlots } from "@/pages/faculty/useAvailabilitySlots";

export function FacultyPage() {
  const [members, setMembers] = useState<ApiFaculty[]>([]);
  const [courses, setCourses] = useState<ApiCourse[]>([]);
  const [departments, setDepartments] = useState<ApiDepartment[]>([]);
  const [changeRequests, setChangeRequests] = useState<ApiAdminChangeRequest[]>(
    [],
  );
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [showAddModal, setShowAddModal] = useState(false);
  const [fullName, setFullName] = useState("");
  const [initials, setInitials] = useState("");
  const [deptId, setDeptId] = useState("");
  const [maxUnits, setMaxUnits] = useState(18);

  const loadData = useCallback(async () => {
    try {
      const [facList, courseList, deptList, reqList] = await Promise.all([
        fetchFaculty(),
        fetchCourses(),
        fetchDepartments(),
        fetchAdminChangeRequests().catch(() => [] as ApiAdminChangeRequest[]),
      ]);
      setMembers(facList);
      setCourses(courseList);
      setDepartments(deptList);
      setChangeRequests(reqList);
      if (deptList[0] && !deptId) setDeptId(String(deptList[0].id));
      setSelectedId((prev) =>
        prev && facList.some((m) => m.id === prev) ? prev : (facList[0]?.id ?? null),
      );
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load faculty.");
    }
  }, [deptId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredMembers = members.filter((m) =>
    `${m.full_name} ${m.department_name}`.toLowerCase().includes(searchQuery.toLowerCase()),
  );
  const selectedMember =
    members.find((m) => m.id === selectedId) ?? filteredMembers[0] ?? null;

  const { slots, toggleSlot } = useAvailabilitySlots(
    selectedMember?.available_slot_keys ?? [],
  );

  const handleSaveAvailability = async () => {
    if (!selectedMember) return;
    setSaving(true);
    setStatusMessage(null);
    try {
      const slotPayload = Array.from(slots).map((key) => {
        const [dayName, startTime] = key.split("-");
        const dayIdx = Math.max(0, WEEKDAYS.indexOf(dayName as (typeof WEEKDAYS)[number]));
        return {
          day_index: dayIdx,
          start_time: startTime,
          level: "Preferred" as const,
        };
      });
      await updateFacultyPreferences(selectedMember.id, slotPayload);
      setStatusMessage(`Saved encrypted availability for ${selectedMember.full_name}.`);
      await loadData();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to save availability.");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleQualification = async (courseId: number) => {
    if (!selectedMember) return;
    const current = new Set(selectedMember.qualified_course_ids);
    if (current.has(courseId)) current.delete(courseId);
    else current.add(courseId);
    try {
      await updateFacultyQualifications(selectedMember.id, Array.from(current));
      setStatusMessage(`Updated qualified courses for ${selectedMember.full_name}.`);
      await loadData();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to update qualifications.");
    }
  };

  const handleSaveCourseHours = async (payload: {
    max_consecutive_hours: number;
    overrides: { course_id: number; lecture_hours: number; lab_hours: number }[];
  }) => {
    if (!selectedMember) return;
    setSaving(true);
    setStatusMessage(null);
    try {
      const res = await updateFacultyCourseHours(selectedMember.id, payload);
      setStatusMessage(`${res.message} (${selectedMember.full_name})`);
      await loadData();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to save course hours.");
    } finally {
      setSaving(false);
    }
  };

  const handleAddFaculty = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const created = await createFaculty({
        department_id: Number(deptId || departments[0]?.id || 1),
        full_name: fullName.trim(),
        initials: initials.trim() || fullName.trim().slice(0, 2).toUpperCase(),
        max_units: maxUnits,
      });
      setShowAddModal(false);
      setFullName("");
      setInitials("");
      setStatusMessage(`Added ${created.full_name} to encrypted faculty roster.`);
      await loadData();
      setSelectedId(created.id);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to add faculty.");
    } finally {
      setSaving(false);
    }
  };

  const handleReviewRequest = async (
    requestId: number,
    status: "Approved" | "Rejected",
  ) => {
    setSaving(true);
    setStatusMessage(null);
    try {
      const res = await reviewChangeRequest(requestId, status);
      setStatusMessage(res.message);
      await loadData();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Review failed.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        page="faculty"
        action={
          <Button icon={<Plus size={16} />} onClick={() => setShowAddModal(true)}>
            Add faculty
          </Button>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Faculty</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      <div className="faculty-layout">
        <FacultyListCard
          members={filteredMembers}
          selectedId={selectedMember?.id ?? null}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onSelect={setSelectedId}
        />
        {selectedMember && (
          <FacultyAvailabilityCard
            member={selectedMember}
            allCourses={courses}
            slots={slots}
            saving={saving}
            onToggleSlot={toggleSlot}
            onSaveAvailability={handleSaveAvailability}
            onToggleQualification={handleToggleQualification}
            onSaveCourseHours={handleSaveCourseHours}
          />
        )}
      </div>
      <Card className="change-request-card">
        <div className="card-head">
          <div>
            <h2>Faculty change request queue</h2>
            <p>Review schedule adjustment requests submitted via the Faculty Portal</p>
          </div>
          <Badge
            tone={
              changeRequests.some((r) => r.status === "Pending")
                ? "warning"
                : "success"
            }
          >
            {changeRequests.filter((r) => r.status === "Pending").length} pending
          </Badge>
        </div>
        {changeRequests.length === 0 ? (
          <p className="change-request-empty">
            No faculty change requests for this term.
          </p>
        ) : (
          <div className="change-request-list">
            {changeRequests.map((req) => (
              <div className="change-request-row" key={req.id}>
                <span className="avatar">{req.faculty_initials}</span>
                <div className="change-request-body">
                  <strong>
                    {req.faculty_name} · {req.request_type}
                    {req.course_code ? ` (${req.course_code})` : ""}
                  </strong>
                  <p>{req.reason}</p>
                  <time>{formatRelativeTime(req.created_at)}</time>
                </div>
                <div className="change-request-actions">
                  <Badge
                    tone={
                      req.status === "Approved"
                        ? "success"
                        : req.status === "Rejected"
                          ? "danger"
                          : "warning"
                    }
                  >
                    {req.status}
                  </Badge>
                  {req.status === "Pending" && (
                    <>
                      <Button
                        variant="secondary"
                        disabled={saving}
                        onClick={() => handleReviewRequest(req.id, "Rejected")}
                      >
                        Reject
                      </Button>
                      <Button
                        icon={<Check size={14} />}
                        disabled={saving}
                        onClick={() => handleReviewRequest(req.id, "Approved")}
                      >
                        Approve
                      </Button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
      {showAddModal && (
        <div className="modal-backdrop" onMouseDown={() => setShowAddModal(false)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleAddFaculty}
          >
            <div className="card-head">
              <h2>Add faculty member</h2>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setShowAddModal(false)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="form-grid">
              <label>
                <span>Full name</span>
                <input
                  required
                  placeholder="Full name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </label>
              <label>
                <span>Initials</span>
                <input
                  maxLength={4}
                  placeholder="Initials"
                  value={initials}
                  onChange={(e) => setInitials(e.target.value)}
                />
              </label>
              <Select label="Department" value={deptId} onChange={setDeptId}>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </Select>
              <label>
                <span>Maximum units</span>
                <input
                  type="number"
                  min={3}
                  max={30}
                  value={maxUnits}
                  onChange={(e) => setMaxUnits(Number(e.target.value))}
                />
              </label>
            </div>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setShowAddModal(false)}>
                Cancel
              </Button>
              <Button disabled={saving} type="submit">
                {saving ? "Saving…" : "Add faculty"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
