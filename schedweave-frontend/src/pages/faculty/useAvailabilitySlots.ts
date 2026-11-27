import { useEffect, useState } from "react";

export function useAvailabilitySlots(initialSlotKeys: readonly string[]) {
  const [slots, setSlots] = useState<Set<string>>(() => new Set(initialSlotKeys));
  const serialized = initialSlotKeys.join("|");

  useEffect(() => {
    setSlots(new Set(initialSlotKeys));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serialized]);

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
