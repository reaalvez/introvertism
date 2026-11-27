import { AlertTriangle, ChevronRight, CircleHelp, Clock3 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import type { PageId } from "@/types/navigation";

type AttentionNeededCardProps = {
  allowedPages: readonly PageId[];
  onNavigate: (page: PageId) => void;
};

const ATTENTION_ITEMS: readonly {
  page: PageId;
  tone: "amber" | "red" | "blue";
  title: string;
  detail: string;
  icon: typeof AlertTriangle;
}[] = [
  {
    page: "faculty",
    tone: "amber",
    title: "2 unassigned offerings",
    detail: "No qualified faculty available",
    icon: AlertTriangle,
  },
  {
    page: "diagnostics",
    tone: "red",
    title: "Lab capacity warning",
    detail: "Wednesday 10:00–12:00",
    icon: CircleHelp,
  },
  {
    page: "terms",
    tone: "blue",
    title: "Review deadline",
    detail: "Closes in 2 days",
    icon: Clock3,
  },
];

export function AttentionNeededCard({
  allowedPages,
  onNavigate,
}: AttentionNeededCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Attention needed</h2>
          <p>Items blocking publication</p>
        </div>
        <Badge tone="danger">{ATTENTION_ITEMS.length}</Badge>
      </div>
      <div className="alerts">
        {ATTENTION_ITEMS.map((item) => {
          const Icon = item.icon;
          const canNavigate = allowedPages.includes(item.page);

          if (!canNavigate) {
            return (
              <div className="alert-row" key={item.page}>
                <span className={`alert-icon ${item.tone}`}>
                  <Icon size={17} />
                </span>
                <span>
                  <strong>{item.title}</strong>
                  <small>{item.detail}</small>
                </span>
              </div>
            );
          }

          return (
            <button
              type="button"
              key={item.page}
              onClick={() => onNavigate(item.page)}
            >
              <span className={`alert-icon ${item.tone}`}>
                <Icon size={17} />
              </span>
              <span>
                <strong>{item.title}</strong>
                <small>{item.detail}</small>
              </span>
              <ChevronRight size={16} />
            </button>
          );
        })}
      </div>
    </Card>
  );
}
