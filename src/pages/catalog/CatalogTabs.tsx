import {
  CATALOG_TAB_COUNTS,
  CATALOG_TABS,
  type CatalogTab,
} from "@/data/catalogData";

type CatalogTabsProps = {
  activeTab: CatalogTab;
  onSelectTab: (tab: CatalogTab) => void;
};

export function CatalogTabs({ activeTab, onSelectTab }: CatalogTabsProps) {
  return (
    <div className="tabs">
      {CATALOG_TABS.map((tab) => (
        <button
          key={tab}
          className={activeTab === tab ? "active" : ""}
          onClick={() => onSelectTab(tab)}
        >
          {tab}
          <span>{CATALOG_TAB_COUNTS[tab]}</span>
        </button>
      ))}
    </div>
  );
}
