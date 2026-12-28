import StudentOnly from "./student-only";

export default function StudentLayout({ children }: { children: React.ReactNode }) {
  return <StudentOnly>{children}</StudentOnly>;
}
