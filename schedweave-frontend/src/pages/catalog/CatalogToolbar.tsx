import { Search, SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import type { CatalogTab } from "@/data/catalogData";

type CatalogToolbarProps = {
  activeTab: CatalogTab;
};

export function CatalogToolbar({ activeTab }: CatalogToolbarProps) {
  return (
    <div className="toolbar">
      <div className="search">
        <Search size={16} />
        <input placeholder={`Search ${activeTab.toLowerCase()}...`} />
      </div>
      <Select>
        <option>All programs</option>
        <option>BSIT</option>
        <option>BSCS</option>
      </Select>
      <Button variant="secondary" icon={<SlidersHorizontal size={15} />}>
        Filters
      </Button>
    </div>
  );
}
