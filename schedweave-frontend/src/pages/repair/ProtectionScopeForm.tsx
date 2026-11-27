export function ProtectionScopeForm() {
  return (
    <div className="stack-form">
      <label>
        <span>Maximum changed classes</span>
        <input type="range" min="2" max="20" defaultValue="8" />
      </label>
      <label className="check-row">
        <input type="checkbox" defaultChecked />
        <span>
          <strong>Freeze unaffected Monday classes</strong>
          <small>Protect 38 scheduled events from movement.</small>
        </span>
      </label>
      <label className="check-row">
        <input type="checkbox" defaultChecked />
        <span>
          <strong>Escalating repair radius</strong>
          <small>Widen neighborhood only when local repair fails.</small>
        </span>
      </label>
    </div>
  );
}
