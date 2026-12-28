import admin from "@/components/admin.module.css";
import ui from "@/components/ui.module.css";
import type { Account, Person } from "@/lib/api";

/** The boxes that belong to one role. Administrators have none. */
export function RoleFields({ role, person }: { role: Account["role"]; person?: Person }) {
  if (role === "admin") return null;
  return (
    <div className={admin.fields}>
      {role === "faculty" ? (
        <label className={ui.field}>
          Department (optional)
          <input name="department" maxLength={100} defaultValue={person?.department} />
        </label>
      ) : (
        <>
          <label className={ui.field}>
            Roll number (optional)
            <input name="roll_number" maxLength={100} defaultValue={person?.roll_number ?? ""} />
          </label>
          <label className={ui.field}>
            Programme (optional)
            <input name="programme" maxLength={100} defaultValue={person?.programme} />
          </label>
          <label className={ui.field}>
            Year (optional)
            <input name="year" type="number" min={1} max={10} defaultValue={person?.year ?? ""} />
          </label>
        </>
      )}
    </div>
  );
}

/** What was typed in those boxes, in the form the backend expects. */
export function roleDetails(role: Account["role"], data: FormData) {
  const text = (name: string) => String(data.get(name) ?? "").trim();
  if (role === "faculty") return { department: text("department") };
  if (role === "admin") return {};
  return {
    roll_number: text("roll_number"),
    programme: text("programme"),
    year: text("year") ? Number(text("year")) : null,
  };
}
