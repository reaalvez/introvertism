import { apiRequest } from "@/lib/apiClient";

export type ApiScheduleEvent = {
  id: number;
  version_id: number;
  offering_id: number | null;
  course_code: string;
  title: string;
  section: string;
  faculty_id: number | null;
  faculty_name: string | null;
  room_id: number | null;
  room_code: string | null;
  day_index: number | null;
  start_time: string | null;
  end_time: string | null;
  is_pinned: boolean;
  is_unassigned: boolean;
  color: "blue" | "gold" | "teal" | "violet";
};

export function fetchActiveScheduleEvents(): Promise<ApiScheduleEvent[]> {
  return apiRequest<ApiScheduleEvent[]>("/schedules/active");
}
