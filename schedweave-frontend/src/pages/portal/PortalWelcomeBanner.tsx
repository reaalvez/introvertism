export function PortalWelcomeBanner() {
  return (
    <div className="portal-welcome">
      <div className="avatar big">MS</div>
      <div>
        <p>Welcome back,</p>
        <h2>Dr. Maria Santos</h2>
        <span>Information Technology · Full-time faculty</span>
      </div>
      <div>
        <small>Current workload</small>
        <strong>18 / 21 units</strong>
        <div className="progress">
          <span style={{ width: "86%" }} />
        </div>
      </div>
    </div>
  );
}
