export type PortalView = "schedule" | "preferences" | "requests";

type PortalTabsProps = {
  activeView: PortalView;
  onSelectView: (view: PortalView) => void;
};

export function PortalTabs({ activeView, onSelectView }: PortalTabsProps) {
  return (
    <div className="tabs portal-tabs">
      <button
        className={activeView === "schedule" ? "active" : ""}
        onClick={() => onSelectView("schedule")}
      >
        My schedule
      </button>
      <button
        className={activeView === "preferences" ? "active" : ""}
        onClick={() => onSelectView("preferences")}
      >
        Availability & preferences
      </button>
      <button
        className={activeView === "requests" ? "active" : ""}
        onClick={() => onSelectView("requests")}
      >
        Change requests <span>1</span>
      </button>
    </div>
  );
}
