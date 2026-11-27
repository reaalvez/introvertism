import { useState } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { TermConfigCard } from "@/pages/terms/TermConfigCard";
import { TermListCard } from "@/pages/terms/TermListCard";

export function TermsPage() {
  const [activeTerm, setActiveTerm] = useState("AY 2026–2027");

  return (
    <>
      <PageHeader
        page="terms"
        action={<Button icon={<Plus size={16} />}>Create term</Button>}
      />
      <div className="two-col">
        <TermListCard
          selectedTerm={activeTerm}
          onSelectTerm={setActiveTerm}
        />
        <TermConfigCard termLabel={activeTerm} />
      </div>
    </>
  );
}
