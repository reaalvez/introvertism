import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Plus, X } from "lucide-react";
import {
  commitCsvImport,
  createCourse,
  createOffering,
  createProgram,
  createSection,
  fetchCourses,
  fetchDepartments,
  fetchOfferings,
  fetchPrograms,
  fetchSections,
  previewCsvImport,
  updateCourse,
  updateOffering,
  type ApiCourse,
  type ApiDepartment,
  type ApiImportPreview,
  type ApiOffering,
  type ApiProgram,
  type ApiSection,
} from "@/api/catalog";
import { fetchTerms } from "@/api/terms";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import type { CatalogTab } from "@/config/calendar";
import { CatalogPagination } from "@/pages/catalog/CatalogPagination";
import { CatalogTabs } from "@/pages/catalog/CatalogTabs";
import { CatalogToolbar } from "@/pages/catalog/CatalogToolbar";
import { CoursesTable } from "@/pages/catalog/CoursesTable";
import { OfferingsTable } from "@/pages/catalog/OfferingsTable";
import { ProgramsTable } from "@/pages/catalog/ProgramsTable";
import { SectionsTable } from "@/pages/catalog/SectionsTable";

export function CatalogPage() {
  const [tab, setTab] = useState<CatalogTab>("Courses");
  const [programs, setPrograms] = useState<ApiProgram[]>([]);
  const [courses, setCourses] = useState<ApiCourse[]>([]);
  const [sections, setSections] = useState<ApiSection[]>([]);
  const [offerings, setOfferings] = useState<ApiOffering[]>([]);
  const [departments, setDepartments] = useState<ApiDepartment[]>([]);
  const [activeTermId, setActiveTermId] = useState<number>(1);
  const [searchQuery, setSearchQuery] = useState("");
  const [programFilter, setProgramFilter] = useState("All programs");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [showAddModal, setShowAddModal] = useState(false);
  const [editingCourse, setEditingCourse] = useState<ApiCourse | null>(null);
  const [editLecHours, setEditLecHours] = useState(2);
  const [editLabHours, setEditLabHours] = useState(3);
  const [editUnits, setEditUnits] = useState(3);
  const [editRoomType, setEditRoomType] = useState("Computer Laboratory");
  const [editingOffering, setEditingOffering] = useState<ApiOffering | null>(null);
  const [editOffModality, setEditOffModality] = useState<"Onsite" | "Online" | "Hybrid">("Onsite");
  const [editOffKind, setEditOffKind] = useState<"Lecture" | "Laboratory" | "Combined">("Combined");
  const [editOffWeeklyCount, setEditOffWeeklyCount] = useState(1);
  const [editOffDuration, setEditOffDuration] = useState(90);
  const [formCode, setFormCode] = useState("");
  const [formTitle, setFormTitle] = useState("");
  const [formDeptId, setFormDeptId] = useState<string>("");
  const [formProgId, setFormProgId] = useState<string>("");
  const [formCourseId, setFormCourseId] = useState<string>("");
  const [formSectionId, setFormSectionId] = useState<string>("");
  const [formModality, setFormModality] = useState<"Onsite" | "Online" | "Hybrid">("Onsite");
  const [formMeetingKind, setFormMeetingKind] = useState<"Lecture" | "Laboratory" | "Combined">("Combined");
  const [formWeeklyCount, setFormWeeklyCount] = useState(1);
  const [formDuration, setFormDuration] = useState(90);
  const [formUnits, setFormUnits] = useState(3);
  const [formLecHours, setFormLecHours] = useState(2);
  const [formLabHours, setFormLabHours] = useState(3);
  const [formRoomType, setFormRoomType] = useState("Computer Laboratory");
  const [formYearLevel, setFormYearLevel] = useState(1);
  const [formSize, setFormSize] = useState(35);
  const [submitting, setSubmitting] = useState(false);

  const [importPreview, setImportPreview] = useState<ApiImportPreview | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [progs, crses, secs, offs, depts, terms] = await Promise.all([
        fetchPrograms(),
        fetchCourses(),
        fetchSections(),
        fetchOfferings(),
        fetchDepartments(),
        fetchTerms(),
      ]);
      setPrograms(progs);
      setCourses(crses);
      setSections(secs);
      setOfferings(offs);
      setDepartments(depts);
      const active = terms.find((t) => t.is_active) ?? terms[0];
      if (active) setActiveTermId(active.id);
      if (depts[0] && !formDeptId) setFormDeptId(String(depts[0].id));
      if (progs[0] && !formProgId) setFormProgId(String(progs[0].id));
      if (crses[0] && !formCourseId) setFormCourseId(String(crses[0].id));
      if (secs[0] && !formSectionId) setFormSectionId(String(secs[0].id));
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load catalog.");
    }
  }, [formDeptId, formProgId, formCourseId, formSectionId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const q = searchQuery.trim().toLowerCase();
  const filteredPrograms = programs.filter(
    (p) =>
      (!q || `${p.code} ${p.name} ${p.department_name}`.toLowerCase().includes(q)) &&
      (programFilter === "All programs" || p.code === programFilter),
  );
  const filteredCourses = courses.filter(
    (c) =>
      (!q || `${c.code} ${c.title} ${c.required_room_type}`.toLowerCase().includes(q)) &&
      (programFilter === "All programs" || c.program_code === programFilter),
  );
  const filteredSections = sections.filter(
    (s) =>
      (!q || `${s.name} ${s.program_code}`.toLowerCase().includes(q)) &&
      (programFilter === "All programs" || s.program_code === programFilter),
  );
  const filteredOfferings = offerings.filter(
    (o) =>
      (!q || `${o.course_code} ${o.section_name} ${o.modality}`.toLowerCase().includes(q)) &&
      (programFilter === "All programs" || o.section_name.startsWith(programFilter)),
  );

  const tabCounts: Record<CatalogTab, number> = {
    Programs: programs.length,
    Courses: courses.length,
    Sections: sections.length,
    Offerings: offerings.length,
  };
  const visibleCount =
    tab === "Courses"
      ? filteredCourses.length
      : tab === "Programs"
        ? filteredPrograms.length
        : tab === "Sections"
          ? filteredSections.length
          : filteredOfferings.length;

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setStatusMessage(null);
    try {
      const preview = await previewCsvImport(file);
      setImportPreview(preview);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Workbook preview failed.");
    } finally {
      e.target.value = "";
    }
  };

  const handleCommitImport = async () => {
    if (!importPreview) return;
    try {
      const res = await commitCsvImport(importPreview.batch_id);
      setStatusMessage(res.message);
      setImportPreview(null);
      await loadAll();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Workbook commit failed.");
    }
  };

  const handleAddSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setStatusMessage(null);
    try {
      if (tab === "Programs") {
        await createProgram({
          department_id: Number(formDeptId || departments[0]?.id || 1),
          code: formCode.trim(),
          name: formTitle.trim(),
        });
      } else if (tab === "Courses") {
        await createCourse({
          department_id: formDeptId ? Number(formDeptId) : null,
          program_id: formProgId ? Number(formProgId) : null,
          code: formCode.trim(),
          title: formTitle.trim(),
          units: formUnits,
          lecture_hours: formLecHours,
          lab_hours: formLabHours,
          required_room_type: formRoomType,
        });
      } else if (tab === "Sections") {
        await createSection({
          term_id: activeTermId,
          program_id: Number(formProgId || programs[0]?.id || 1),
          name: formCode.trim(),
          year_level: formYearLevel,
          expected_size: formSize,
        });
      } else {
        await createOffering({
          term_id: activeTermId,
          course_id: Number(formCourseId || courses[0]?.id),
          section_id: Number(formSectionId || sections[0]?.id),
          modality: formModality,
          is_mandatory: true,
          meetings: [
            {
              meeting_kind: formMeetingKind,
              weekly_count: formWeeklyCount,
              duration_minutes: formDuration,
              modality: formModality,
            },
          ],
        });
      }
      setShowAddModal(false);
      setFormCode("");
      setFormTitle("");
      setStatusMessage(`Added ${tab.slice(0, -1).toLowerCase()} to encrypted PostgreSQL catalog.`);
      await loadAll();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenEditCourse = (course: ApiCourse) => {
    setEditingCourse(course);
    setEditLecHours(course.lecture_hours);
    setEditLabHours(course.lab_hours);
    setEditUnits(course.units);
    setEditRoomType(course.required_room_type);
  };

  const handleSaveEditCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingCourse) return;
    setSubmitting(true);
    setStatusMessage(null);
    try {
      await updateCourse(editingCourse.id, {
        units: editUnits,
        lecture_hours: editLecHours,
        lab_hours: editLabHours,
        required_room_type: editRoomType,
      });
      setStatusMessage(
        `Updated ${editingCourse.code} contact hours (${editLecHours}L / ${editLabHours}Lab = ${editLecHours + editLabHours}h).`,
      );
      setEditingCourse(null);
      await loadAll();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Course update failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenEditOffering = (off: ApiOffering) => {
    const first = off.meetings[0];
    setEditingOffering(off);
    setEditOffModality(off.modality);
    setEditOffKind(first?.meeting_kind ?? "Combined");
    setEditOffWeeklyCount(first?.weekly_count ?? 1);
    setEditOffDuration(first?.duration_minutes ?? 90);
  };

  const handleSaveEditOffering = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingOffering) return;
    setSubmitting(true);
    setStatusMessage(null);
    try {
      await updateOffering(editingOffering.id, {
        modality: editOffModality,
        meetings: [
          {
            meeting_kind: editOffKind,
            weekly_count: editOffWeeklyCount,
            duration_minutes: editOffDuration,
            modality: editOffModality,
            same_faculty_required: true,
          },
        ],
      });
      const perH = Math.round((editOffDuration / 60) * 10) / 10;
      const totH = Math.round(((editOffWeeklyCount * editOffDuration) / 60) * 10) / 10;
      setStatusMessage(
        `Updated ${editingOffering.course_code} (${editingOffering.section_name}) to ${editOffWeeklyCount}× ${perH}h (${totH}h/week).`,
      );
      setEditingOffering(null);
      await loadAll();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Offering update failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const sessionPresets: readonly { label: string; weeklyCount: number; duration: number }[] = [
    { label: "1h + 1h split", weeklyCount: 2, duration: 60 },
    { label: "Full 2h block", weeklyCount: 1, duration: 120 },
    { label: "1.5h + 1.5h split", weeklyCount: 2, duration: 90 },
    { label: "Full 3h block", weeklyCount: 1, duration: 180 },
    { label: "Full 5h block", weeklyCount: 1, duration: 300 },
    { label: "Full 8h block", weeklyCount: 1, duration: 480 },
  ];

  return (
    <>
      <PageHeader
        page="catalog"
        action={
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              style={{ display: "none" }}
              onChange={handleFileChange}
            />
            <Button
              variant="secondary"
              icon={<Download size={16} />}
              onClick={() => fileInputRef.current?.click()}
            >
              Import XLSX / CSV
            </Button>
            <Button
              icon={<Plus size={16} />}
              onClick={() => setShowAddModal(true)}
            >
              Add {tab.slice(0, -1)}
            </Button>
          </>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Catalog</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      {importPreview && (
        <Card>
          <div className="card-head">
            <div>
              <h2>Workbook Import Preview · {importPreview.filename}</h2>
              <p>
                {importPreview.valid_rows} valid / {importPreview.error_rows} errors of{" "}
                {importPreview.total_rows} rows (SHA-256 {importPreview.file_sha256.slice(0, 12)}…)
              </p>
            </div>
            <div style={{ display: "flex", gap: "8px" }}>
              <Button variant="secondary" onClick={() => setImportPreview(null)}>
                Cancel
              </Button>
              <Button
                disabled={importPreview.valid_rows === 0}
                onClick={handleCommitImport}
              >
                Commit {importPreview.valid_rows} rows
              </Button>
            </div>
          </div>
        </Card>
      )}
      <Card>
        <CatalogTabs activeTab={tab} counts={tabCounts} onSelectTab={setTab} />
        <CatalogToolbar
          activeTab={tab}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          programFilter={programFilter}
          onProgramFilterChange={setProgramFilter}
          programCodes={programs.map((p) => p.code)}
        />
        {tab === "Courses" ? (
          <CoursesTable courses={filteredCourses} onEditCourse={handleOpenEditCourse} />
        ) : tab === "Programs" ? (
          <ProgramsTable programs={filteredPrograms} />
        ) : tab === "Sections" ? (
          <SectionsTable sections={filteredSections} />
        ) : (
          <OfferingsTable
            offerings={filteredOfferings}
            onEditOffering={handleOpenEditOffering}
          />
        )}
        <CatalogPagination shownCount={visibleCount} totalCount={tabCounts[tab]} />
      </Card>
      {showAddModal && (
        <div className="modal-backdrop" onMouseDown={() => setShowAddModal(false)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleAddSubmit}
          >
            <div className="card-head">
              <h2>Add {tab.slice(0, -1)}</h2>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setShowAddModal(false)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="form-grid">
              {tab === "Offerings" ? (
                <>
                  <Select
                    label="Course"
                    value={formCourseId}
                    onChange={setFormCourseId}
                  >
                    {courses.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.code} — {c.title}
                      </option>
                    ))}
                  </Select>
                  <Select
                    label="Section"
                    value={formSectionId}
                    onChange={setFormSectionId}
                  >
                    {sections.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.expected_size} students)
                      </option>
                    ))}
                  </Select>
                  <Select
                    label="Modality"
                    value={formModality}
                    onChange={(v) => setFormModality(v as "Onsite" | "Online" | "Hybrid")}
                  >
                    <option value="Onsite">Onsite</option>
                    <option value="Hybrid">Hybrid</option>
                    <option value="Online">Online</option>
                  </Select>
                  <Select
                    label="Meeting kind"
                    value={formMeetingKind}
                    onChange={(v) => setFormMeetingKind(v as "Lecture" | "Laboratory" | "Combined")}
                  >
                    <option value="Combined">Combined</option>
                    <option value="Lecture">Lecture</option>
                    <option value="Laboratory">Laboratory</option>
                  </Select>
                  <label>
                    <span>Sessions per week (split)</span>
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={formWeeklyCount}
                      onChange={(e) => setFormWeeklyCount(Math.max(1, Math.min(5, Number(e.target.value) || 1)))}
                    />
                  </label>
                  <label>
                    <span>Minutes per session (30–540)</span>
                    <input
                      type="number"
                      min={30}
                      max={540}
                      step={30}
                      value={formDuration}
                      onChange={(e) => setFormDuration(Math.max(30, Math.min(540, Number(e.target.value) || 90)))}
                    />
                  </label>
                  <div style={{ gridColumn: "1 / -1", display: "flex", gap: "6px", flexWrap: "wrap" }}>
                    {sessionPresets.map((preset) => (
                      <Button
                        key={preset.label}
                        type="button"
                        variant={
                          formWeeklyCount === preset.weeklyCount && formDuration === preset.duration
                            ? "primary"
                            : "secondary"
                        }
                        onClick={() => {
                          setFormWeeklyCount(preset.weeklyCount);
                          setFormDuration(preset.duration);
                        }}
                      >
                        {preset.label}
                      </Button>
                    ))}
                  </div>
                </>
              ) : (
                <>
                  <label>
                    <span>{tab === "Sections" ? "Section name" : "Code"}</span>
                    <input
                      required
                      placeholder={tab === "Sections" ? "Section name" : tab === "Courses" ? "Course code" : "Program code"}
                      value={formCode}
                      onChange={(e) => setFormCode(e.target.value)}
                    />
                  </label>
                  {tab !== "Sections" && (
                    <label>
                      <span>{tab === "Courses" ? "Course title" : "Program name"}</span>
                      <input
                        required
                        value={formTitle}
                        onChange={(e) => setFormTitle(e.target.value)}
                      />
                    </label>
                  )}
                  {(tab === "Programs" || tab === "Courses") && (
                    <Select
                      label="Department"
                      value={formDeptId}
                      onChange={setFormDeptId}
                    >
                      {departments.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.code} — {d.name}
                        </option>
                      ))}
                    </Select>
                  )}
                  {(tab === "Courses" || tab === "Sections") && (
                    <Select
                      label="Program"
                      value={formProgId}
                      onChange={setFormProgId}
                    >
                      {programs.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.code}
                        </option>
                      ))}
                    </Select>
                  )}
                  {tab === "Courses" && (
                    <>
                      <label>
                        <span>Units</span>
                        <input
                          type="number"
                          step="0.5"
                          value={formUnits}
                          onChange={(e) => setFormUnits(Number(e.target.value))}
                        />
                      </label>
                      <label>
                        <span>Lecture / Lab hours (0–9 each)</span>
                        <div style={{ display: "flex", gap: "8px" }}>
                          <input
                            type="number"
                            min={0}
                            max={9}
                            step={0.5}
                            value={formLecHours}
                            onChange={(e) => setFormLecHours(Number(e.target.value))}
                          />
                          <input
                            type="number"
                            min={0}
                            max={9}
                            step={0.5}
                            value={formLabHours}
                            onChange={(e) => setFormLabHours(Number(e.target.value))}
                          />
                        </div>
                      </label>
                      <Select
                        label="Required room type"
                        value={formRoomType}
                        onChange={setFormRoomType}
                      >
                        <option value="Computer Laboratory">Computer Laboratory</option>
                        <option value="Lecture Room">Lecture Room</option>
                        <option value="Flexible Space">Flexible Space</option>
                      </Select>
                    </>
                  )}
                  {tab === "Sections" && (
                    <>
                      <label>
                        <span>Year level</span>
                        <input
                          type="number"
                          min={1}
                          max={6}
                          value={formYearLevel}
                          onChange={(e) => setFormYearLevel(Number(e.target.value))}
                        />
                      </label>
                      <label>
                        <span>Expected students</span>
                        <input
                          type="number"
                          min={1}
                          value={formSize}
                          onChange={(e) => setFormSize(Number(e.target.value))}
                        />
                      </label>
                    </>
                  )}
                </>
              )}
            </div>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setShowAddModal(false)}>
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Saving…" : "Save"}
              </Button>
            </div>
          </form>
        </div>
      )}
      {editingCourse && (
        <div className="modal-backdrop" onMouseDown={() => setEditingCourse(null)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleSaveEditCourse}
          >
            <div className="card-head">
              <div>
                <h2>Edit {editingCourse.code}</h2>
                <p>{editingCourse.title}</p>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setEditingCourse(null)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="form-grid">
              <label>
                <span>Lecture hours (LEC)</span>
                <input
                  type="number"
                  min={0}
                  max={9}
                  step={0.5}
                  value={editLecHours}
                  onChange={(e) => setEditLecHours(Math.max(0, Math.min(9, Number(e.target.value) || 0)))}
                />
              </label>
              <label>
                <span>Laboratory hours (LAB)</span>
                <input
                  type="number"
                  min={0}
                  max={9}
                  step={0.5}
                  value={editLabHours}
                  onChange={(e) => setEditLabHours(Math.max(0, Math.min(9, Number(e.target.value) || 0)))}
                />
              </label>
              <label>
                <span>Units</span>
                <input
                  type="number"
                  min={0}
                  max={12}
                  step={0.5}
                  value={editUnits}
                  onChange={(e) => setEditUnits(Number(e.target.value) || 0)}
                />
              </label>
              <Select
                label="Required room type"
                value={editRoomType}
                onChange={setEditRoomType}
              >
                <option value="Computer Laboratory">Computer Laboratory</option>
                <option value="Lecture Room">Lecture Room</option>
                <option value="Flexible Space">Flexible Space</option>
              </Select>
            </div>
            <p style={{ fontSize: "11px", color: "var(--muted)", marginTop: "10px" }}>
              Total continuous contact block: <strong>{editLecHours + editLabHours} hours</strong> (per-professor overrides can still customize LEC/LAB hours in the Faculty tab).
            </p>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setEditingCourse(null)}>
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Saving…" : "Save hours"}
              </Button>
            </div>
          </form>
        </div>
      )}
      {editingOffering && (
        <div className="modal-backdrop" onMouseDown={() => setEditingOffering(null)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleSaveEditOffering}
          >
            <div className="card-head">
              <div>
                <h2>
                  Session format · {editingOffering.course_code} ({editingOffering.section_name})
                </h2>
                <p>Choose split sessions (e.g. 1h + 1h or 1.5h + 1.5h) or a single straight block</p>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setEditingOffering(null)}
              >
                <X size={18} />
              </button>
            </div>
            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "14px" }}>
              {sessionPresets.map((preset) => (
                <Button
                  key={preset.label}
                  type="button"
                  variant={
                    editOffWeeklyCount === preset.weeklyCount && editOffDuration === preset.duration
                      ? "primary"
                      : "secondary"
                  }
                  onClick={() => {
                    setEditOffWeeklyCount(preset.weeklyCount);
                    setEditOffDuration(preset.duration);
                  }}
                >
                  {preset.label}
                </Button>
              ))}
            </div>
            <div className="form-grid">
              <Select
                label="Modality"
                value={editOffModality}
                onChange={(v) => setEditOffModality(v as "Onsite" | "Online" | "Hybrid")}
              >
                <option value="Onsite">Onsite</option>
                <option value="Hybrid">Hybrid</option>
                <option value="Online">Online</option>
              </Select>
              <Select
                label="Meeting kind"
                value={editOffKind}
                onChange={(v) => setEditOffKind(v as "Lecture" | "Laboratory" | "Combined")}
              >
                <option value="Combined">Combined</option>
                <option value="Lecture">Lecture</option>
                <option value="Laboratory">Laboratory</option>
              </Select>
              <label>
                <span>Sessions per week (split)</span>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={editOffWeeklyCount}
                  onChange={(e) =>
                    setEditOffWeeklyCount(Math.max(1, Math.min(5, Number(e.target.value) || 1)))
                  }
                />
              </label>
              <label>
                <span>Minutes per session (30–540)</span>
                <input
                  type="number"
                  min={30}
                  max={540}
                  step={30}
                  value={editOffDuration}
                  onChange={(e) =>
                    setEditOffDuration(Math.max(30, Math.min(540, Number(e.target.value) || 60)))
                  }
                />
              </label>
            </div>
            <p style={{ fontSize: "11px", color: "var(--muted)", marginTop: "10px" }}>
              Weekly schedule:{" "}
              <strong>
                {editOffWeeklyCount}× {Math.round((editOffDuration / 60) * 10) / 10}h ={" "}
                {Math.round(((editOffWeeklyCount * editOffDuration) / 60) * 10) / 10} hours/week
              </strong>{" "}
              {editOffWeeklyCount > 1
                ? `(split across ${editOffWeeklyCount} distinct days, same professor)`
                : "(single continuous straight block)"}
            </p>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setEditingOffering(null)}>
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Saving…" : "Save format"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
