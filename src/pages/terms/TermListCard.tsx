import { CalendarDays, ChevronRight, Search } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { ACADEMIC_TERMS } from "@/data/termsData";
import { cn } from "@/utils/cn";

type TermListCardProps = {
  selectedTerm: string;
  onSelectTerm: (term: string) => void;
};

export function TermListCard({
  selectedTerm,
  onSelectTerm,
}: TermListCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Academic terms</h2>
          <p>3 configured terms</p>
        </div>
        <Search size={17} />
      </div>
      <div className="term-list">
        {ACADEMIC_TERMS.map((term) => (
          <button
            key={term.label}
            onClick={() => onSelectTerm(term.label)}
            className={cn("term-item", selectedTerm === term.label && "active")}
          >
            <span className="term-icon">
              <CalendarDays size={18} />
            </span>
            <span>
              <strong>{term.label}</strong>
              <small>{term.subtitle}</small>
            </span>
            {term.active && <Badge tone="success">Active</Badge>}
            <ChevronRight size={16} />
          </button>
        ))}
      </div>
    </Card>
  );
}
