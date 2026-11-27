import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Plus, X } from "lucide-react";
import {
  commitCsvImport,
  createCourse,
  createProgram,
  createSection,
  fetchCourses,
  fetchDepartments,
  fetchPrograms,
  fetchSections,
  previewCsvImport,
  type ApiCourse,
  type ApiDepartment,
  type ApiImportPreview,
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
import { ProgramsTable } from "@/pages/catalog/ProgramsTable";
import { SectionsTable } from "@/pages/catalog/SectionsTable";

export function CatalogPage() {
  const [tab, setTab] = useState<CatalogTab>("Courses");
  const [programs, setPrograms] = useState<ApiProgram[]>([]);
  const [courses, setCourses] = useState<ApiCourse[]>([]);
  const [sections, setSections] = useState<ApiSection[]>([]);
  const [departments, setDepartments] = useState<ApiDepartment[]>([]);
  const [activeTermId, setActiveTermId] = useState<number>(1);
  const [searchQuery, setSearchQuery] = useState("");
  const [programFilter, setProgramFilter] = useState("All programs");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [showAddModal, setShowAddModal] = useState(false);
  const [formCode, setFormCode] = useState("");
  const [formTitle, setFormTitle] = useState("");
  const [formDeptId, setFormDeptId] = useState<string>("");
  const [formProgId, setFormProgId] = useState<string>("");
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
      const [progs, crses, secs, depts, terms] = await Promise.all([
        fetchPrograms(),
        fetchCourses(),
        fetchSections(),
        fetchDepartments(),
        fetchTerms(),
      ]);
      setPrograms(progs);
      setCourses(crses);
      setSections(secs);
      setDepartments(depts);
      const active = terms.find((t) => t.is_active) ?? terms[0];
      if (active) setActiveTermId(active.id);
      if (depts[0] && !formDeptId) setFormDeptId(String(depts[0].id));
      if (progs[0] && !formProgId) setFormProgId(String(progs[0].id));
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load catalog.");
    }
  }, [formDeptId, formProgId]);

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

  const tabCounts: Record<CatalogTab, number> = {
    Programs: programs.length,
    Courses: courses.length,
    Sections: sections.length,
  };
  const visibleCount =
    tab === "Courses"
      ? filteredCourses.length
      : tab === "Programs"
        ? filteredPrograms.length
        : filteredSections.length;

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setStatusMessage(null);
    try {
      const preview = await previewCsvImport(file);
      setImportPreview(preview);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "CSV preview failed.");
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
      setStatusMessage(err instanceof Error ? err.message : "CSV commit failed.");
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
      } else {
        await createSection({
          term_id: activeTermId,
          program_id: Number(formProgId || programs[0]?.id || 1),
          name: formCode.trim(),
          year_level: formYearLevel,
          expected_size: formSize,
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

  return (
    <>
      <PageHeader
        page="catalog"
        action={
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              style={{ display: "none" }}
              onChange={handleFileChange}
            />
            <Button
              variant="secondary"
              icon={<Download size={16} />}
              onClick={() => fileInputRef.current?.click()}
            >
              Import CSV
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
              <h2>CSV Import Preview · {importPreview.filename}</h2>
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
          <CoursesTable courses={filteredCourses} />
        ) : tab === "Programs" ? (
          <ProgramsTable programs={filteredPrograms} />
        ) : (
          <SectionsTable sections={filteredSections} />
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
                    <span>Lecture / Lab hours</span>
                    <div style={{ display: "flex", gap: "8px" }}>
                      <input
                        type="number"
                        value={formLecHours}
                        onChange={(e) => setFormLecHours(Number(e.target.value))}
                      />
                      <input
                        type="number"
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
    </>
  );
}
