type ProtectionScopeFormProps = {
  maxMoved: number;
  freezeUnaffected: boolean;
  escalatingRadius: boolean;
  totalEvents: number;
  onMaxMovedChange: (value: number) => void;
  onFreezeChange: (value: boolean) => void;
  onEscalatingChange: (value: boolean) => void;
};

export function ProtectionScopeForm({
  maxMoved,
  freezeUnaffected,
  escalatingRadius,
  totalEvents,
  onMaxMovedChange,
  onFreezeChange,
  onEscalatingChange,
}: ProtectionScopeFormProps) {
  return (
    <div className="stack-form">
      <label>
        <span>Maximum changed classes ({maxMoved})</span>
        <input
          type="range"
          min="1"
          max={Math.max(10, totalEvents)}
          value={maxMoved}
          onChange={(e) => onMaxMovedChange(Number(e.target.value))}
        />
      </label>
      <label className="check-row">
        <input
          type="checkbox"
          checked={freezeUnaffected}
          onChange={(e) => onFreezeChange(e.target.checked)}
        />
        <span>
          <strong>Freeze unaffected classes</strong>
          <small>
            Protect non-impacted events across the {totalEvents} baseline
            scheduled sessions.
          </small>
        </span>
      </label>
      <label className="check-row">
        <input
          type="checkbox"
          checked={escalatingRadius}
          onChange={(e) => onEscalatingChange(e.target.checked)}
        />
        <span>
          <strong>Escalating repair radius</strong>
          <small>Widen neighborhood only when same-slot replacement fails.</small>
        </span>
      </label>
    </div>
  );
}
