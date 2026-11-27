import { Badge } from "@/components/ui/Badge";

export function LoginBrandPanel() {
  return (
    <section className="login-brand">
      <div className="brand-mark">
        <img src="/assets/prmsu-seal.png" />
        <span>
          <strong>SchedWeave</strong>
          <small>PRMSU Sta. Cruz</small>
        </span>
      </div>
      <div>
        <Badge tone="warning">Academic scheduling intelligence</Badge>
        <h1>
          Build better timetables.
          <br />
          Protect every constraint.
        </h1>
        <p>
          A unified workspace for explainable schedule generation, repair, and
          academic resource planning.
        </p>
      </div>
      <footer>Frontend prototype · Optimization outcomes are simulated</footer>
    </section>
  );
}
