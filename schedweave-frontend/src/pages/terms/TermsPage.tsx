import { useCallback, useEffect, useState } from "react";
import { Plus, X } from "lucide-react";
import { createTerm, fetchTerms, type ApiTerm } from "@/api/terms";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { TermConfigCard } from "@/pages/terms/TermConfigCard";
import { TermListCard } from "@/pages/terms/TermListCard";

export function TermsPage() {
  const [terms, setTerms] = useState<ApiTerm[]>([]);
  const [selectedTermId, setSelectedTermId] = useState<number | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [code, setCode] = useState("");
  const [label, setLabel] = useState("");
  const [semester, setSemester] = useState("2nd Semester");
  const [startDate, setStartDate] = useState("2027-01-11");
  const [endDate, setEndDate] = useState("2027-05-21");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadTerms = useCallback(async () => {
    try {
      const apiTerms = await fetchTerms();
      setTerms(apiTerms);
      setSelectedTermId((prev) => {
        if (prev && apiTerms.some((t) => t.id === prev)) return prev;
        return (apiTerms.find((t) => t.is_active) ?? apiTerms[0])?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load terms.");
    }
  }, []);

  useEffect(() => {
    void loadTerms();
  }, [loadTerms]);

  const selectedTerm = terms.find((t) => t.id === selectedTermId) ?? terms[0] ?? null;

  const handleCreateTerm = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await createTerm({
        code: code.trim(),
        label: label.trim(),
        semester: semester.trim(),
        start_date: startDate || null,
        end_date: endDate || null,
      });
      setShowCreateModal(false);
      setCode("");
      setLabel("");
      await loadTerms();
      setSelectedTermId(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create term.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeader
        page="terms"
        action={
          <Button
            icon={<Plus size={16} />}
            onClick={() => setShowCreateModal(true)}
          >
            Create term
          </Button>
        }
      />
      {error && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Notice</strong>
          <span>{error}</span>
        </div>
      )}
      <div className="two-col">
        <TermListCard
          terms={terms}
          selectedTermId={selectedTerm?.id ?? null}
          onSelectTerm={setSelectedTermId}
        />
        <TermConfigCard term={selectedTerm} onUpdated={loadTerms} />
      </div>
      {showCreateModal && (
        <div className="modal-backdrop" onMouseDown={() => setShowCreateModal(false)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleCreateTerm}
          >
            <div className="card-head">
              <h2>Create academic term</h2>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setShowCreateModal(false)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="form-grid">
              <label>
                <span>Term code</span>
                <input
                  required
                  placeholder="AY2026-2027-S2"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </label>
              <label>
                <span>Academic year label</span>
                <input
                  required
                  placeholder="AY 2026-2027"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                />
              </label>
              <label>
                <span>Semester</span>
                <input
                  required
                  value={semester}
                  onChange={(e) => setSemester(e.target.value)}
                />
              </label>
              <label>
                <span>Start date</span>
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                />
              </label>
              <label>
                <span>End date</span>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                />
              </label>
            </div>
            <div className="modal-actions">
              <Button
                variant="secondary"
                onClick={() => setShowCreateModal(false)}
              >
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Creating…" : "Create term"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
