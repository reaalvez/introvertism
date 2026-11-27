import { Fragment } from "react";
import { Check } from "lucide-react";
import { days, times } from "@/data/mockData";

type FacultyAvailabilityGridProps = {
  slots: ReadonlySet<string>;
  onToggleSlot: (slotKey: string) => void;
};

export function FacultyAvailabilityGrid({
  slots,
  onToggleSlot,
}: FacultyAvailabilityGridProps) {
  return (
    <div className="availability-grid">
      <div />
      {days.map((day) => (
        <strong key={day}>{day.slice(0, 3)}</strong>
      ))}
      {times.slice(0, 7).map((time) => (
        <Fragment key={time}>
          <span>{time}</span>
          {days.map((day) => {
            const slotKey = `${day}-${time}`;
            const isAvailable = slots.has(slotKey);
            return (
              <button
                aria-label={`${day} ${time}`}
                className={isAvailable ? "available" : ""}
                onClick={() => onToggleSlot(slotKey)}
                key={slotKey}
              >
                {isAvailable && <Check size={14} />}
              </button>
            );
          })}
        </Fragment>
      ))}
    </div>
  );
}
