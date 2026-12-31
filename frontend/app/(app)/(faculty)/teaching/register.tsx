import type { ReactNode } from "react";
import admin from "@/components/admin.module.css";
import Confirm from "@/components/confirm";
import ui from "@/components/ui.module.css";
import { plural } from "@/lib/dates";
import { useUnsaved } from "@/lib/unsaved";
import type { useRegister } from "@/lib/use-register";

type Props = { item: { recorded: number; published: number }; students: number };

/** How far the results of an exam or assignment are. */
export function Recorded({ item, students }: Props) {
  if (item.recorded === 0) return <span className={ui.badge}>Nothing recorded</span>;
  const all = item.published === item.recorded;
  return (
    <span className={`${ui.badge} ${all ? ui.good : ""}`}>
      {item.recorded} of {students} recorded ·{" "}
      {all ? "published" : item.published > 0 ? `${item.published} published` : "not published"}
    </span>
  );
}

type FormProps = {
  register: Omit<ReturnType<typeof useRegister>, "students" | "editOf" | "edit" | "saveAll" | "replace"> & {
    students: unknown[];
  };
  recorded: number;
  what: string;
  rows?: boolean; // the rows open their own page, so there is nothing to save here
  children: ReactNode;
};

/** The rows of a register, with saving and publishing below them. */
export function RegisterForm({ register, recorded, what, rows = false, children }: FormProps) {
  const { busy, changed, error, loaded, message, published } = register;
  useUnsaved(changed > 0);
  if (!loaded) return <p role="status">{error || "Loading the students…"}</p>;
  if (register.students.length === 0) {
    return <p>This subject has no students yet. An administrator adds them.</p>;
  }
  const hidden = recorded - published;
  return (
    <form
      className={admin.form}
      onSubmit={(event) => {
        event.preventDefault();
        register.save();
      }}
    >
      {children}
      <div className={ui.row}>
        {!rows && (
          <button type="submit" className={ui.primary} disabled={busy || changed === 0}>
            {busy ? "Saving…" : changed > 0 ? `Save ${plural(changed, "change")}` : "Nothing to save"}
          </button>
        )}
        {changed === 0 && hidden > 0 && (
          <Confirm
            key={`publish${hidden}`}
            label={`Publish ${plural(hidden, "result")}`}
            question={`Show ${what} to the students? Each student sees only their own result.`}
            yes="Publish"
            busy={busy}
            onYes={() => register.publish(true)}
          />
        )}
        {changed === 0 && published > 0 && (
          <Confirm
            key={`hide${published}`}
            label="Hide from students"
            question={`Hide ${what} from the students again? Nothing is deleted.`}
            yes="Hide"
            busy={busy}
            onYes={() => register.publish(false)}
          />
        )}
      </div>
      {published > 0 && (
        <p className={ui.small}>
          {plural(published, "result")} already published. If you change one of them, the student sees
          the new result as soon as you save.
        </p>
      )}
      <p role={message.ok ? "status" : "alert"} className={message.ok ? ui.success : ui.problem}>
        {message.text}
      </p>
    </form>
  );
}
