import { useCallback, useEffect, useState } from "react";
import { Clock3, Plus, X } from "lucide-react";
import {
  createPortalRequest,
  fetchPortalRequests,
  type ApiPortalRequest,
} from "@/api/operations";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";
import { formatRelativeTime } from "@/config/calendar";

type PortalRequestsViewProps = {
  termId?: number;
};

export function PortalRequestsView({ termId }: PortalRequestsViewProps) {
  const [requests, setRequests] = useState<ApiPortalRequest[]>([]);
  const [showModal, setShowModal] = useState(false);
  const [requestType, setRequestType] = useState("Time slot adjustment");
  const [courseCode, setCourseCode] = useState("");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadRequests = useCallback(async () => {
    try {
      const list = await fetchPortalRequests();
      setRequests(list);
    } catch (err) {
      setFeedback(
        err instanceof Error ? err.message : "Failed to load change requests.",
      );
    }
  }, []);

  useEffect(() => {
    void loadRequests();
  }, [loadRequests]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback(null);
    try {
      await createPortalRequest({
        term_id: termId,
        request_type: requestType,
        course_code: courseCode.trim() || undefined,
        reason: reason.trim(),
      });
      setShowModal(false);
      setCourseCode("");
      setReason("");
      setFeedback("Encrypted schedule change request submitted to administrator.");
      await loadRequests();
    } catch (err) {
      setFeedback(
        err instanceof Error ? err.message : "Failed to submit request.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Change requests</h2>
          <p>Requests route encrypted to the scheduling administrator for review.</p>
        </div>
        <Button icon={<Plus size={15} />} onClick={() => setShowModal(true)}>
          New request
        </Button>
      </div>
      {feedback && (
        <div className="notice" style={{ marginBottom: "12px" }}>
          <span className="notice-dot" />
          <strong>Requests</strong>
          <span>{feedback}</span>
        </div>
      )}
      {requests.length === 0 ? (
        <div className="empty-state">
          <Clock3 />
          <h3>No active change requests</h3>
          <p>Submit a request whenever you need a time slot or room adjustment.</p>
        </div>
      ) : (
        <div className="activity-list">
          {requests.map((req) => (
            <div className="activity-row" key={req.id}>
              <span className="avatar">RQ</span>
              <div>
                <strong>
                  {req.request_type}
                  {req.course_code ? ` · ${req.course_code}` : ""}
                </strong>
                <p>{req.reason}</p>
              </div>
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
              <time>{formatRelativeTime(req.created_at)}</time>
            </div>
          ))}
        </div>
      )}
      {showModal && (
        <div className="modal-backdrop" onMouseDown={() => setShowModal(false)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleSubmit}
          >
            <div className="card-head">
              <h2>New schedule change request</h2>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setShowModal(false)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="stack-form">
              <Select
                label="Request type"
                value={requestType}
                onChange={setRequestType}
              >
                <option value="Time slot adjustment">Time slot adjustment</option>
                <option value="Room change">Room change</option>
                <option value="Load rebalancing">Load rebalancing</option>
              </Select>
              <label>
                <span>Course code (optional)</span>
                <input
                  placeholder="Course code"
                  value={courseCode}
                  onChange={(e) => setCourseCode(e.target.value)}
                />
              </label>
              <label>
                <span>Reason</span>
                <textarea
                  required
                  placeholder="Explain the scheduling constraint or requested adjustment..."
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              </label>
            </div>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setShowModal(false)}>
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Submitting…" : "Submit request"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </Card>
  );
}
