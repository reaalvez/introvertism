import { CATALOG_TABS, type CatalogTab } from "@/config/calendar";

type CatalogTabsProps = {
  activeTab: CatalogTab;
  counts: Record<CatalogTab, number>;
  onSelectTab: (tab: CatalogTab) => void;
};

export function CatalogTabs({
  activeTab,
  counts,
  onSelectTab,
}: CatalogTabsProps) {
  return (
    <div className="tabs">
      {CATALOG_TABS.map((tab) => (
        <button
          type="button"
          key={tab}
          className={activeTab === tab ? "active" : ""}
          onClick={() => onSelectTab(tab)}
        >
          {tab}
          <span>{counts[tab]}</span>
        </button>
      ))}
    </div>
  );
}
