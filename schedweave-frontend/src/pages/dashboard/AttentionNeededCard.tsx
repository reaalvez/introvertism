import { AlertTriangle, ChevronRight, CircleHelp, Clock3 } from "lucide-react";
import type { ApiDashboardOverview } from "@/api/dashboard";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import type { PageId } from "@/types/navigation";

type AttentionNeededCardProps = {
  items: ApiDashboardOverview["attention_items"];
  allowedPages: readonly PageId[];
  onNavigate: (page: PageId) => void;
};

function iconForTone(tone: "amber" | "red" | "blue") {
  if (tone === "red") return CircleHelp;
  if (tone === "blue") return Clock3;
  return AlertTriangle;
}

export function AttentionNeededCard({
  items,
  allowedPages,
  onNavigate,
}: AttentionNeededCardProps) {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Attention needed</h2>
          <p>Live items requiring review</p>
        </div>
        <Badge tone={items.length > 0 ? "danger" : "success"}>
          {items.length}
        </Badge>
      </div>
      <div className="alerts">
        {items.length === 0 ? (
          <p>All readiness checks are clear.</p>
        ) : (
          items.map((item) => {
            const Icon = iconForTone(item.tone);
            const canNavigate = allowedPages.includes(item.page);

            if (!canNavigate) {
              return (
                <div className="alert-row" key={`${item.page}-${item.title}`}>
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
                key={`${item.page}-${item.title}`}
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
          })
        )}
      </div>
    </Card>
  );
}
