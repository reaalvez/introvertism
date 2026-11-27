import { useState } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { faculty } from "@/data/mockData";
import { FacultyAvailabilityCard } from "@/pages/faculty/FacultyAvailabilityCard";
import { FacultyListCard } from "@/pages/faculty/FacultyListCard";
import { useAvailabilitySlots } from "@/pages/faculty/useAvailabilitySlots";

export function FacultyPage() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const { slots, toggleSlot } = useAvailabilitySlots();

  return (
    <>
      <PageHeader
        page="faculty"
        action={<Button icon={<Plus size={16} />}>Add faculty</Button>}
      />
      <div className="faculty-layout">
        <FacultyListCard
          selectedIndex={selectedIndex}
          onSelect={setSelectedIndex}
        />
        <FacultyAvailabilityCard
          member={faculty[selectedIndex]}
          slots={slots}
          onToggleSlot={toggleSlot}
        />
      </div>
    </>
  );
}
