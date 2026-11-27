import {
  BarChart3,
  BookOpen,
  Building2,
  CalendarDays,
  CircleHelp,
  FlaskConical,
  Grid3X3,
  LayoutDashboard,
  SlidersHorizontal,
  UserRound,
  Users,
  Wrench,
  Zap,
} from "lucide-react";
import type { NavGroup } from "@/types/navigation";

export const NAV_GROUPS: readonly NavGroup[] = [
  {
    section: "Overview",
    items: [{ id: "dashboard", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    section: "Academic setup",
    items: [
      { id: "terms", label: "Academic terms", icon: CalendarDays },
      { id: "catalog", label: "Programs & courses", icon: BookOpen },
      { id: "faculty", label: "Faculty", icon: Users },
      { id: "rooms", label: "Rooms", icon: Building2 },
      { id: "constraints", label: "Constraints", icon: SlidersHorizontal },
    ],
  },
  {
    section: "Scheduling",
    items: [
      { id: "generate", label: "Generation console", icon: Zap },
      { id: "workspace", label: "Timetable workspace", icon: Grid3X3 },
      { id: "repair", label: "Repair center", icon: Wrench },
      { id: "diagnostics", label: "Infeasibility", icon: CircleHelp },
    ],
  },
  {
    section: "Insights",
    items: [
      { id: "analytics", label: "Analytics", icon: BarChart3 },
      { id: "benchmarks", label: "Benchmark lab", icon: FlaskConical },
      { id: "portal", label: "Faculty portal", icon: UserRound },
    ],
  },
];
