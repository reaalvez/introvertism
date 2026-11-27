export type ScheduleEvent = {
  id: number;
  code: string;
  title: string;
  section: string;
  faculty: string;
  room: string;
  day: string;
  time: string;
  color: "blue" | "gold" | "teal" | "violet";
};

export const scheduleEvents: ScheduleEvent[] = [
  { id: 1, code: "IT 311", title: "Systems Analysis", section: "BSIT 3A", faculty: "Dr. M. Santos", room: "ICT 204", day: "Monday", time: "08:00", color: "blue" },
  { id: 2, code: "CS 214", title: "Data Structures", section: "BSCS 2A", faculty: "Prof. A. Reyes", room: "ICT Lab 2", day: "Monday", time: "10:00", color: "teal" },
  { id: 3, code: "IT 325", title: "Web Systems", section: "BSIT 3A", faculty: "Prof. L. Cruz", room: "ICT Lab 1", day: "Tuesday", time: "09:00", color: "violet" },
  { id: 4, code: "GE 108", title: "Ethics", section: "BSIT 2A", faculty: "Dr. J. Ramos", room: "ACAD 302", day: "Wednesday", time: "08:00", color: "gold" },
  { id: 5, code: "CS 221", title: "Information Management", section: "BSCS 2A", faculty: "Dr. M. Santos", room: "ICT 203", day: "Wednesday", time: "11:00", color: "blue" },
  { id: 6, code: "IT 412", title: "Capstone Project 1", section: "BSIT 4A", faculty: "Prof. A. Reyes", room: "Innovation Hub", day: "Thursday", time: "13:00", color: "teal" },
  { id: 7, code: "IT 213", title: "Platform Technologies", section: "BSIT 2A", faculty: "Prof. L. Cruz", room: "ICT Lab 2", day: "Friday", time: "10:00", color: "violet" },
];

export const faculty = [
  { name: "Dr. Maria Santos", initials: "MS", department: "Information Technology", load: 18, max: 21, availability: 94, status: "Available" },
  { name: "Prof. Angelo Reyes", initials: "AR", department: "Computer Science", load: 17, max: 18, availability: 88, status: "Available" },
  { name: "Prof. Liza Cruz", initials: "LC", department: "Information Technology", load: 15, max: 18, availability: 81, status: "Limited" },
  { name: "Dr. Jose Ramos", initials: "JR", department: "General Education", load: 12, max: 18, availability: 97, status: "Available" },
];

export const rooms = [
  { room: "ICT Lab 1", type: "Computer Laboratory", capacity: 40, building: "ICT Building", utilization: 84, features: "40 PCs, Projector" },
  { room: "ICT Lab 2", type: "Computer Laboratory", capacity: 35, building: "ICT Building", utilization: 91, features: "35 PCs, Smart board" },
  { room: "ICT 203", type: "Lecture Room", capacity: 45, building: "ICT Building", utilization: 72, features: "Projector, AC" },
  { room: "ACAD 302", type: "Lecture Room", capacity: 50, building: "Academic Building", utilization: 66, features: "Projector" },
  { room: "Innovation Hub", type: "Flexible Space", capacity: 30, building: "Research Building", utilization: 58, features: "Collaboration pods" },
];

export const courses = [
  { code: "IT 311", title: "Systems Analysis and Design", program: "BSIT", units: 3, hours: "2L / 3Lab", room: "Computer Lab" },
  { code: "CS 214", title: "Data Structures and Algorithms", program: "BSCS", units: 3, hours: "2L / 3Lab", room: "Computer Lab" },
  { code: "IT 325", title: "Web Systems and Technologies", program: "BSIT", units: 3, hours: "2L / 3Lab", room: "Computer Lab" },
  { code: "GE 108", title: "Ethics", program: "All Programs", units: 3, hours: "3L", room: "Lecture Room" },
  { code: "IT 412", title: "Capstone Project 1", program: "BSIT", units: 3, hours: "3Lab", room: "Flexible Space" },
];

export const constraints = [
  { code: "H01", name: "Mandatory meeting assignment", type: "Hard", scope: "All offerings", detail: "Each mandatory meeting is assigned exactly once.", locked: true },
  { code: "H03", name: "Faculty time conflict", type: "Hard", scope: "All faculty", detail: "No faculty member may have simultaneous assignments.", locked: true },
  { code: "H05", name: "Room suitability", type: "Hard", scope: "Physical meetings", detail: "Capacity, type, equipment, and modality must suit the event.", locked: true },
  { code: "S02", name: "Faculty preferences", type: "Soft", scope: "Submitted preferences", detail: "Minimize assignments outside ranked preferred windows.", weight: 75 },
  { code: "S04", name: "Idle-time gaps", type: "Soft", scope: "Faculty and sections", detail: "Reduce idle periods longer than 90 minutes.", weight: 45 },
  { code: "S05", name: "Room movement", type: "Soft", scope: "Back-to-back classes", detail: "Reduce unnecessary building changes.", weight: 30 },
];

export const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
export const times = ["08:00", "09:00", "10:00", "11:00", "13:00", "14:00", "15:00", "16:00"];
