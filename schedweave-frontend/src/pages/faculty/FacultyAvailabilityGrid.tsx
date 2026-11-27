import { Fragment } from "react";
import { Check } from "lucide-react";
import { TEACHING_TIME_SLOTS, WEEKDAYS } from "@/config/calendar";

type FacultyAvailabilityGridProps = {
  slots: ReadonlySet<string>;
  unavailableSlots: ReadonlySet<string>;
  onToggleSlot: (slotKey: string) => void;
};

export function FacultyAvailabilityGrid({
  slots,
  unavailableSlots,
  onToggleSlot,
}: FacultyAvailabilityGridProps) {
  return (
    <div className="availability-grid">
      <div />
      {WEEKDAYS.map((day) => (
        <strong key={day}>{day.slice(0, 3)}</strong>
      ))}
      {TEACHING_TIME_SLOTS.slice(0, 7).map((time) => (
        <Fragment key={time}>
          <span>{time}</span>
          {WEEKDAYS.map((day) => {
            const slotKey = `${day}-${time}`;
            const isAvailable = slots.has(slotKey);
            const isUnavailable = !isAvailable && unavailableSlots.has(slotKey);
            return (
              <button
                type="button"
                aria-label={`${day} ${time}`}
                className={
                  isAvailable ? "available" : isUnavailable ? "unavailable" : ""
                }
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
