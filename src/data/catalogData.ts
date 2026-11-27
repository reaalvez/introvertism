import type { BadgeTone } from "@/components/ui/Badge";

export type CatalogTab = "Programs" | "Courses" | "Sections";

export type ProgramRow = {
  name: string;
  code: string;
  department: string;
  offerings: string;
  sections: string;
  readinessLabel: string;
  readinessTone: BadgeTone;
};

export type SectionRow = {
  name: string;
  program: string;
  yearLevel: string;
  students: string;
  offerings: string;
  statusLabel: string;
  statusTone: BadgeTone;
};

export const CATALOG_TABS: readonly CatalogTab[] = [
  "Programs",
  "Courses",
  "Sections",
];

export const CATALOG_TAB_COUNTS: Record<CatalogTab, number> = {
  Programs: 4,
  Courses: 52,
  Sections: 18,
};

export const CATALOG_PROGRAMS: readonly ProgramRow[] = [
  {
    name: "Bachelor of Science in Information Technology",
    code: "BSIT",
    department: "College of Communication & Information Technology",
    offerings: "28",
    sections: "8",
    readinessLabel: "100%",
    readinessTone: "success",
  },
  {
    name: "Bachelor of Science in Computer Science",
    code: "BSCS",
    department: "College of Communication & Information Technology",
    offerings: "24",
    sections: "6",
    readinessLabel: "96%",
    readinessTone: "success",
  },
  {
    name: "Bachelor of Science in Accountancy",
    code: "BSA",
    department: "College of Accountancy & Business Administration",
    offerings: "31",
    sections: "4",
    readinessLabel: "Review",
    readinessTone: "warning",
  },
];

export const CATALOG_SECTIONS: readonly SectionRow[] = [
  {
    name: "BSIT 1A",
    program: "BSIT",
    yearLevel: "1st year",
    students: "38",
    offerings: "9",
    statusLabel: "Complete",
    statusTone: "success",
  },
  {
    name: "BSIT 2A",
    program: "BSIT",
    yearLevel: "2nd year",
    students: "35",
    offerings: "10",
    statusLabel: "Complete",
    statusTone: "success",
  },
  {
    name: "BSCS 2A",
    program: "BSCS",
    yearLevel: "2nd year",
    students: "32",
    offerings: "9",
    statusLabel: "1 issue",
    statusTone: "warning",
  },
  {
    name: "BSIT 4A",
    program: "BSIT",
    yearLevel: "4th year",
    students: "29",
    offerings: "8",
    statusLabel: "Complete",
    statusTone: "success",
  },
];
