import { Select } from "@/components/ui/Select";

export function DisruptionDetailsForm() {
  return (
    <div className="stack-form">
      <Select label="Disruption type">
        <option>Room unavailable</option>
        <option>Faculty unavailable</option>
        <option>Slot blocked</option>
        <option>Section added</option>
      </Select>
      <Select label="Affected resource">
        <option>ICT Lab 2</option>
      </Select>
      <div className="form-grid">
        <label>
          <span>Effective from</span>
          <input type="date" defaultValue="2026-08-17" />
        </label>
        <label>
          <span>Until</span>
          <input type="date" defaultValue="2026-08-21" />
        </label>
      </div>
      <label>
        <span>Reason</span>
        <textarea defaultValue="Network infrastructure maintenance and laboratory rewiring." />
      </label>
    </div>
  );
}
