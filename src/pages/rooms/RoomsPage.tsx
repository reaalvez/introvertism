import { Plus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { RoomMetrics } from "@/pages/rooms/RoomMetrics";
import { RoomsTableCard } from "@/pages/rooms/RoomsTableCard";

export function RoomsPage() {
  return (
    <>
      <PageHeader
        page="rooms"
        action={<Button icon={<Plus size={16} />}>Add room</Button>}
      />
      <RoomMetrics />
      <RoomsTableCard />
    </>
  );
}
