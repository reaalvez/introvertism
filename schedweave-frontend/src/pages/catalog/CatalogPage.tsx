import { useState } from "react";
import { Download, Plus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { CATALOG_TAB_COUNTS, type CatalogTab } from "@/data/catalogData";
import { CatalogPagination } from "@/pages/catalog/CatalogPagination";
import { CatalogTabs } from "@/pages/catalog/CatalogTabs";
import { CatalogToolbar } from "@/pages/catalog/CatalogToolbar";
import { CoursesTable } from "@/pages/catalog/CoursesTable";
import { ProgramsTable } from "@/pages/catalog/ProgramsTable";
import { SectionsTable } from "@/pages/catalog/SectionsTable";

export function CatalogPage() {
  const [tab, setTab] = useState<CatalogTab>("Courses");

  return (
    <>
      <PageHeader
        page="catalog"
        action={
          <>
            <Button variant="secondary" icon={<Download size={16} />}>
              Import CSV
            </Button>
            <Button icon={<Plus size={16} />}>Add {tab.slice(0, -1)}</Button>
          </>
        }
      />
      <Card>
        <CatalogTabs activeTab={tab} onSelectTab={setTab} />
        <CatalogToolbar activeTab={tab} />
        {tab === "Courses" ? (
          <CoursesTable />
        ) : tab === "Programs" ? (
          <ProgramsTable />
        ) : (
          <SectionsTable />
        )}
        <CatalogPagination totalCount={CATALOG_TAB_COUNTS[tab]} />
      </Card>
    </>
  );
}
