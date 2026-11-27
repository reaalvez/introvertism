import { Check } from "lucide-react";
import { REPAIR_STEP_LABELS } from "@/config/calendar";
import { cn } from "@/utils/cn";

type RepairStepperProps = {
  currentStep: number;
};

export function RepairStepper({ currentStep }: RepairStepperProps) {
  return (
    <div className="repair-steps">
      {REPAIR_STEP_LABELS.map((label, index) => {
        const stepNumber = index + 1;
        return (
          <div className={cn(stepNumber <= currentStep && "active")} key={label}>
            <span>
              {stepNumber < currentStep ? <Check size={14} /> : stepNumber}
            </span>
            <strong>{label}</strong>
          </div>
        );
      })}
    </div>
  );
}
