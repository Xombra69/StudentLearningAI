/** One person from an imported list. `problem` says why they cannot be added. */
export type Row = {
  line: number;
  name: string;
  email: string;
  roll_number: string;
  programme: string;
  year: number | null;
  department: string;
  problem: string;
};

export const MOST_ROWS = 150; // Firebase's free plan sends this many password emails a day

type Column = Exclude<keyof Row, "line" | "problem">;

const COLUMNS: Record<string, Column | undefined> = {
  name: "name",
  "full name": "name",
  "student name": "name",
  email: "email",
  "e-mail": "email",
  "email address": "email",
  "roll number": "roll_number",
  "roll no": "roll_number",
  roll: "roll_number",
  programme: "programme",
  program: "programme",
  course: "programme",
  year: "year",
  department: "department",
};
const TEXT_LIMIT = 100;

/** Rows and boxes of a list copied from a spreadsheet or saved as CSV. */
export function cells(text: string) {
  const firstLine = text.split("\n", 1)[0];
  const comma = ["\t", ";", ","].find((mark) => firstLine.includes(mark)) ?? ",";
  const rows: string[][] = [[]];
  let value = "";
  let quoted = false;
  const endCell = () => {
    rows[rows.length - 1].push(value.trim());
    value = "";
  };
  for (let i = 0; i < text.length; i++) {
    const letter = text[i];
    if (quoted) {
      if (letter !== '"') value += letter;
      else if (text[i + 1] === '"') value += text[++i];
      else quoted = false;
    } else if (letter === '"' && value.trim() === "") {
      value = "";
      quoted = true;
    } else if (letter === comma) {
      endCell();
    } else if (letter === "\n") {
      endCell();
      rows.push([]);
    } else if (letter !== "\r") {
      value += letter;
    }
  }
  endCell();
  return rows;
}

/** Read a list whose first line names the columns. Throws a message that is safe to show. */
export function readPeople(text: string): Row[] {
  const [head, ...rest] = cells(text.replace(/^\uFEFF/, "").trim());
  const columns = head.map((title) => COLUMNS[title.toLowerCase().replace(/[\s_]+/g, " ").replace(/\.$/, "")]);
  if (!columns.includes("name") || !columns.includes("email")) {
    throw new Error("The first line must name the columns, with at least Name and Email.");
  }
  const seen = new Set<string>();
  const rolls = new Set<string>();
  const people = rest.flatMap((values, index) => {
    if (values.every((value) => value === "")) return [];
    const get = (name: Column) => values[columns.indexOf(name)] ?? "";
    const email = get("email").toLowerCase();
    const year = get("year");
    const row: Row = {
      line: index + 2,
      name: get("name"),
      email,
      roll_number: get("roll_number"),
      programme: get("programme"),
      year: year === "" ? null : Number(year),
      department: get("department"),
      problem: "",
    };
    if (!row.name) row.problem = "The name is missing.";
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@.]+$/.test(email)) row.problem = "This is not an email address.";
    else if (seen.has(email)) row.problem = "This address is in the list twice.";
    else if (row.roll_number && rolls.has(row.roll_number)) {
      row.problem = "This roll number is in the list twice.";
    } else if (year && !(Number.isInteger(row.year) && row.year! >= 1 && row.year! <= 10)) {
      row.problem = "The year must be a number from 1 to 10.";
    } else if (
      [row.name, row.roll_number, row.programme, row.department].some((v) => v.length > TEXT_LIMIT)
    ) {
      row.problem = `Keep every box under ${TEXT_LIMIT} characters.`;
    }
    seen.add(email);
    if (row.roll_number) rolls.add(row.roll_number);
    return [row];
  });
  if (people.length === 0) throw new Error("There is nobody in this list yet.");
  if (people.length > MOST_ROWS) {
    throw new Error(`This list has ${people.length} people. Add at most ${MOST_ROWS} at a time.`);
  }
  return people;
}

/** The text of a CSV file. Older versions of Excel do not save it as UTF-8. */
export async function textOf(file: File) {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}
