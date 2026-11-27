import { useEffect, useState } from "react";
import { CalendarDays, ChevronRight, Search } from "lucide-react";
import { fetchTerms } from "@/api/terms";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { ACADEMIC_TERMS, type AcademicTerm } from "@/data/termsData";
import { cn } from "@/utils/cn";

type TermListCardProps = {
  selectedTerm: string;
  onSelectTerm: (term: string) => void;
};

export function TermListCard({
  selectedTerm,
  onSelectTerm,
}: TermListCardProps) {
  const [terms, setTerms] = useState<readonly AcademicTerm[]>(ACADEMIC_TERMS);

  useEffect(() => {
    let cancelled = false;
    fetchTerms()
      .then((apiTerms) => {
        if (cancelled || apiTerms.length === 0) return;
        const mapped: AcademicTerm[] = apiTerms.map((term) => ({
          label: term.label,
          subtitle: term.is_archived
            ? `${term.semester} · Archived term`
            : `${term.semester}${term.start_date && term.end_date ? ` · ${term.start_date} to ${term.end_date}` : ""}`,
          active: term.is_active,
        }));
        setTerms(mapped);
        const active = mapped.find((t) => t.active);
        if (active) {
          onSelectTerm(active.label);
        }
      })
      .catch(() => {
        // Retain fallback terms if API is unreachable.
      });
    return () => {
      cancelled = true;
    };
  }, [onSelectTerm]);

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Academic terms</h2>
          <p>{terms.length} configured terms</p>
        </div>
        <Search size={17} />
      </div>
      <div className="term-list">
        {terms.map((term) => (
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
