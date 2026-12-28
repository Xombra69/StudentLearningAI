// The backend sends India time without a zone, so it is shown exactly as it arrives.

const DAY = new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short" });
const TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });

/** "Tue 6 Jan, 18:00" from "2026-01-06T18:00:00" */
export function dayAndTime(value: string) {
  const moment = new Date(value);
  return `${DAY.format(moment).replace(",", "")}, ${TIME.format(moment)}`;
}

export function plural(count: number, word: string) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}
