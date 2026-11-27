import { useCallback, useEffect, useState } from "react";
import { CalendarOff, Plus, X } from "lucide-react";
import {
  addRoomClosure,
  createRoom,
  fetchRooms,
  type ApiRoom,
} from "@/api/resources";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { RoomMetrics } from "@/pages/rooms/RoomMetrics";
import { RoomsTableCard } from "@/pages/rooms/RoomsTableCard";

export function RoomsPage() {
  const [rooms, setRooms] = useState<ApiRoom[]>([]);
  const [showAddModal, setShowAddModal] = useState(false);
  const [code, setCode] = useState("");
  const [roomType, setRoomType] = useState("Lecture Room");
  const [building, setBuilding] = useState("ICT Building");
  const [capacity, setCapacity] = useState(40);
  const [featuresText, setFeaturesText] = useState("Projector, AC");

  const [closureRoom, setClosureRoom] = useState<ApiRoom | null>(null);
  const [closureKind, setClosureKind] = useState<"Closure" | "Maintenance" | "InstitutionalEvent">("Maintenance");
  const [closureReason, setClosureReason] = useState("");

  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadRooms = useCallback(async () => {
    try {
      const list = await fetchRooms();
      setRooms(list);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load rooms.");
    }
  }, []);

  useEffect(() => {
    void loadRooms();
  }, [loadRooms]);

  const handleAddRoom = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setStatusMessage(null);
    try {
      const created = await createRoom({
        code: code.trim(),
        room_type: roomType,
        capacity,
        building: building.trim(),
        features: featuresText
          .split(",")
          .map((f) => f.trim())
          .filter(Boolean),
      });
      setShowAddModal(false);
      setCode("");
      setStatusMessage(`Added room ${created.code} to encrypted PostgreSQL inventory.`);
      await loadRooms();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to create room.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRecordClosure = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!closureRoom) return;
    setSubmitting(true);
    setStatusMessage(null);
    try {
      const res = await addRoomClosure(closureRoom.id, {
        reason_kind: closureKind,
        reason: closureReason.trim(),
      });
      setClosureRoom(null);
      setClosureReason("");
      setStatusMessage(`${closureRoom.code}: ${res.message}`);
      await loadRooms();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to record room closure.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeader
        page="rooms"
        action={
          <>
            {rooms[0] && (
              <Button
                variant="secondary"
                icon={<CalendarOff size={15} />}
                onClick={() => setClosureRoom(rooms[0])}
              >
                Record closure
              </Button>
            )}
            <Button icon={<Plus size={16} />} onClick={() => setShowAddModal(true)}>
              Add room
            </Button>
          </>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Rooms</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      <RoomMetrics rooms={rooms} />
      <RoomsTableCard rooms={rooms} onRecordClosure={setClosureRoom} />
      {showAddModal && (
        <div className="modal-backdrop" onMouseDown={() => setShowAddModal(false)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleAddRoom}
          >
            <div className="card-head">
              <h2>Add campus room</h2>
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
                <span>Room code</span>
                <input
                  required
                  placeholder="Room code"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </label>
              <Select label="Room type" value={roomType} onChange={setRoomType}>
                <option value="Computer Laboratory">Computer Laboratory</option>
                <option value="Lecture Room">Lecture Room</option>
                <option value="Flexible Space">Flexible Space</option>
              </Select>
              <label>
                <span>Building</span>
                <input
                  required
                  value={building}
                  onChange={(e) => setBuilding(e.target.value)}
                />
              </label>
              <label>
                <span>Capacity</span>
                <input
                  type="number"
                  min={5}
                  value={capacity}
                  onChange={(e) => setCapacity(Number(e.target.value))}
                />
              </label>
              <label>
                <span>Features (comma-separated)</span>
                <input
                  value={featuresText}
                  onChange={(e) => setFeaturesText(e.target.value)}
                />
              </label>
            </div>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setShowAddModal(false)}>
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Saving…" : "Save room"}
              </Button>
            </div>
          </form>
        </div>
      )}
      {closureRoom && (
        <div className="modal-backdrop" onMouseDown={() => setClosureRoom(null)}>
          <form
            className="modal"
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={handleRecordClosure}
          >
            <div className="card-head">
              <h2>Record room unavailability</h2>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setClosureRoom(null)}
              >
                <X size={18} />
              </button>
            </div>
            <div className="stack-form">
              <Select
                label="Room"
                value={String(closureRoom.id)}
                onChange={(val) => {
                  const found = rooms.find((r) => r.id === Number(val));
                  if (found) setClosureRoom(found);
                }}
              >
                {rooms.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.code} ({r.building})
                  </option>
                ))}
              </Select>
              <Select
                label="Reason category"
                value={closureKind}
                onChange={(v) => setClosureKind(v as "Closure" | "Maintenance" | "InstitutionalEvent")}
              >
                <option value="Maintenance">Maintenance</option>
                <option value="Closure">Closure</option>
                <option value="InstitutionalEvent">Institutional Event</option>
              </Select>
              <label>
                <span>Details</span>
                <textarea
                  required
                  placeholder="Describe the maintenance window or closure reason..."
                  value={closureReason}
                  onChange={(e) => setClosureReason(e.target.value)}
                />
              </label>
            </div>
            <div className="modal-actions">
              <Button variant="secondary" onClick={() => setClosureRoom(null)}>
                Cancel
              </Button>
              <Button disabled={submitting} type="submit">
                {submitting ? "Recording…" : "Save closure"}
              </Button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
