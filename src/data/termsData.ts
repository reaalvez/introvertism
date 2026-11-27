export type AcademicTerm = {
  label: string;
  subtitle: string;
  active: boolean;
};

export const ACADEMIC_TERMS: readonly AcademicTerm[] = [
  {
    label: "AY 2026–2027",
    subtitle: "1st Semester · Aug 10–Dec 18",
    active: true,
  },
  {
    label: "AY 2025–2026",
    subtitle: "Archived term",
    active: false,
  },
  {
    label: "Summer 2026",
    subtitle: "Archived term",
    active: false,
  },
];
