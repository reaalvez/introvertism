import { useCallback, useEffect, useState } from "react";
import { Plus, X } from "lucide-react";
import {
  fetchCourses,
  fetchDepartments,
  type ApiCourse,
  type ApiDepartment,
} from "@/api/catalog";
import {
  createFaculty,
  fetchFaculty,
  updateFacultyPreferences,
  updateFacultyQualifications,
  type ApiFaculty,
} from "@/api/resources";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { WEEKDAYS } from "@/config/calendar";
import { FacultyAvailabilityCard } from "@/pages/faculty/FacultyAvailabilityCard";
import { FacultyListCard } from "@/pages/faculty/FacultyListCard";
import { useAvailabilitySlots } from "@/pages/faculty/useAvailabilitySlots";

export function FacultyPage() {
  const [members, setMembers] = useState<ApiFaculty[]>([]);
  const [courses, setCourses] = useState<ApiCourse[]>([]);
  const [departments, setDepartments] = useState<ApiDepartment[]>([]);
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
      const [facList, courseList, deptList] = await Promise.all([
        fetchFaculty(),
        fetchCourses(),
        fetchDepartments(),
      ]);
      setMembers(facList);
      setCourses(courseList);
      setDepartments(deptList);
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
          />
        )}
      </div>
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
                  placeholder="Prof. Elena Mendoza"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </label>
              <label>
                <span>Initials</span>
                <input
                  maxLength={4}
                  placeholder="EM"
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
