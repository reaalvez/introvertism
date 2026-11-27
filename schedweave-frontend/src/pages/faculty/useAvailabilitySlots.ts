import { useState } from "react";
import { INITIAL_AVAILABILITY_SLOTS } from "@/data/facultyData";

export function useAvailabilitySlots() {
  const [slots, setSlots] = useState(() => new Set(INITIAL_AVAILABILITY_SLOTS));

  const toggleSlot = (slotKey: string) => {
    setSlots((prev) => {
      const next = new Set(prev);
      if (next.has(slotKey)) {
        next.delete(slotKey);
      } else {
        next.add(slotKey);
      }
      return next;
    });
  };

  return { slots, toggleSlot };
}
