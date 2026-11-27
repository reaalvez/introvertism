import { useState } from "react";
import { CalendarDays, ChevronRight, Search } from "lucide-react";
import type { ApiTerm } from "@/api/terms";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { cn } from "@/utils/cn";

type TermListCardProps = {
  terms: readonly ApiTerm[];
  selectedTermId: number | null;
  onSelectTerm: (termId: number) => void;
};

export function TermListCard({
  terms,
  selectedTermId,
  onSelectTerm,
}: TermListCardProps) {
  const [query, setQuery] = useState("");
  const filtered = terms.filter((t) =>
    `${t.label} ${t.semester} ${t.code}`.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Academic terms</h2>
          <p>{terms.length} configured terms in PostgreSQL</p>
        </div>
        <Search size={17} />
      </div>
      <div className="toolbar" style={{ marginBottom: "10px" }}>
        <div className="search">
          <Search size={15} />
          <input
            placeholder="Filter terms..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </div>
      <div className="term-list">
        {filtered.map((term) => {
          const subtitle = term.is_archived
            ? `${term.semester} · Archived term`
            : `${term.semester}${term.start_date && term.end_date ? ` · ${term.start_date} to ${term.end_date}` : ""}`;
          return (
            <button
              type="button"
              key={term.id}
              onClick={() => onSelectTerm(term.id)}
              className={cn("term-item", selectedTermId === term.id && "active")}
            >
              <span className="term-icon">
                <CalendarDays size={18} />
              </span>
              <span>
                <strong>{term.label}</strong>
                <small>{subtitle}</small>
              </span>
              {term.is_active && <Badge tone="success">Active</Badge>}
              <ChevronRight size={16} />
            </button>
          );
        })}
      </div>
    </Card>
  );
}
