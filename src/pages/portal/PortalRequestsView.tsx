import { Clock3, Plus } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

export function PortalRequestsView() {
  return (
    <Card>
      <div className="card-head">
        <div>
          <h2>Change requests</h2>
          <p>Requests route to the scheduling administrator for review.</p>
        </div>
        <Button icon={<Plus size={15} />}>New request</Button>
      </div>
      <div className="empty-state">
        <Clock3 />
        <h3>One request is under review</h3>
        <p>IT 311 · Request to avoid Friday afternoon · submitted Jul 28</p>
        <Badge tone="warning">In review</Badge>
      </div>
    </Card>
  );
}
