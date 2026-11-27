import type { ReactNode } from "react";
import { ChevronDown } from "lucide-react";

type SelectProps = {
  children: ReactNode;
  value?: string;
  onChange?: (value: string) => void;
  label?: string;
};

export function Select({ children, value, onChange, label }: SelectProps) {
  return (
    <label className="select-wrap">
      {label && <span>{label}</span>}
      <select value={value} onChange={(e) => onChange?.(e.target.value)}>
        {children}
      </select>
      <ChevronDown size={14} />
    </label>
  );
}
