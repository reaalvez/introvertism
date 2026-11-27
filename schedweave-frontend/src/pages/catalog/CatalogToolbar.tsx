import { Search } from "lucide-react";
import { Select } from "@/components/ui/Select";
import type { CatalogTab } from "@/config/calendar";

type CatalogToolbarProps = {
  activeTab: CatalogTab;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  programFilter: string;
  onProgramFilterChange: (value: string) => void;
  programCodes: readonly string[];
};

export function CatalogToolbar({
  activeTab,
  searchQuery,
  onSearchChange,
  programFilter,
  onProgramFilterChange,
  programCodes,
}: CatalogToolbarProps) {
  return (
    <div className="toolbar">
      <div className="search">
        <Search size={16} />
        <input
          placeholder={`Search ${activeTab.toLowerCase()}...`}
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
        />
      </div>
      <Select value={programFilter} onChange={onProgramFilterChange}>
        <option value="All programs">All programs</option>
        {programCodes.map((code) => (
          <option key={code} value={code}>
            {code}
          </option>
        ))}
      </Select>
    </div>
  );
}
