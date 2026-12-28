import RoleOnly from "@/components/role-only";

export default function FacultyLayout({ children }: { children: React.ReactNode }) {
  return <RoleOnly role="faculty">{children}</RoleOnly>;
}
