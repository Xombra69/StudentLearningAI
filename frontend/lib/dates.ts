// The backend sends India time without a zone, so it is shown exactly as it arrives.
// The times of finished quizzes, notes and chat messages are in UTC instead: use fromUtc.

const DAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short" });
const LONG_DAY = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long" });
const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const UTC_MOMENT = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Asia/Kolkata",
});
const TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });

/** "Tuesday 6 January", or "Today" */
export function dayName(value: string) {
  const day = new Date(value);
  return day.toDateString() === new Date().toDateString() ? "Today" : LONG_DAY.format(day).replace(",", "");
}

export function timeOf(value: string) {
  return TIME.format(new Date(value));
}

/** "6 Jan 2026" from "2026-01-06" */
export function dateOf(value: string) {
  return DATE.format(new Date(`${value}T00:00:00`));
}

/** "2026-01-06T18:00", as a box for a date and time wants it */
export function inputTime(moment: Date) {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${moment.getFullYear()}-${two(moment.getMonth() + 1)}-${two(moment.getDate())}T${two(moment.getHours())}:${two(moment.getMinutes())}`;
}

/** Today as "2026-01-06", for the limits of a date box */
export function today() {
  const now = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** "Tue 6 Jan, 18:00" from "2026-01-06T18:00:00" */
export function dayAndTime(value: string) {
  const moment = new Date(value);
  return `${DAY.format(moment).replace(",", "")}, ${TIME.format(moment)}`;
}

/** "6 Jan 2026, 18:00" in India time from "2026-01-06 12:30:00", which is in UTC */
export function fromUtc(value: string) {
  return UTC_MOMENT.format(new Date(`${value.replace(" ", "T")}Z`));
}

export function plural(count: number, word: string, many = `${word}s`) {
  return `${count} ${count === 1 ? word : many}`;
}

/** Rounded down, so that 74.9% never looks like the 75% a college may ask for */
export function attendancePercent({ attended, held }: { attended: number; held: number }) {
  return held === 0 ? null : Math.floor((100 * attended) / held);
}
