import type { User } from "firebase/auth";
import { API_URL } from "./config";

export type Account = {
  id: number;
  name: string;
  role: "student" | "faculty" | "admin";
};

/** A problem with a message that is safe to show. Status 0 means there was no answer. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

const NO_ANSWER = "The study server can't be reached. Check your connection and try again.";

/** Ask the backend something as the signed-in person. */
export async function api<T>(user: User, path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    // Firebase renews the token by itself when it is about to expire.
    // The time limit leaves room for a sleeping server to wake up.
    const token = await user.getIdToken();
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${token}`);
    response = await fetch(API_URL + path, {
      ...options,
      headers,
      cache: "no-store",
      signal: options.signal ?? AbortSignal.timeout(90_000),
    });
  } catch (error) {
    const code = (error as { code?: string }).code ?? "";
    // Firebase refuses to renew the token of an account that was switched off or changed
    if (code.startsWith("auth/") && code !== "auth/network-request-failed") {
      throw new ApiError(401, "Sign in again");
    }
    throw new ApiError(0, NO_ANSWER);
  }
  if (response.ok) {
    return response.status === 204 ? (undefined as T) : await response.json();
  }
  const detail = await response.json().then(
    (body) => body?.detail,
    () => null,
  );
  throw new ApiError(
    response.status,
    typeof detail === "string" ? detail : "Something went wrong. Try again.",
  );
}

// ---- What the backend answers ----

export type Job<Result> = {
  id: string;
  kind: string;
  status: "waiting" | "running" | "finished" | "failed";
  step: number | null;
  steps: number | null;
  error: string | null;
  result: Result | null;
};

export type Today = {
  studied: number;
  limit: number;
  reached: boolean;
  due_soon: number;
  quizzes: number;
  average: number | null;
  reminders: string[];
};

export type NextActivity = {
  action: "Practice" | "Revision" | "Explanation" | "Progression";
  topic: string | null;
  reason: string;
  subject: string | null;
  break_notice: string | null;
  log: string[];
  answer: string | null;
  quiz_id: string | null;
  mistakes: { question: string; correct_answer: string }[];
};

export type Subject = {
  id: number;
  name: string;
  exam_date: string | null;
  exam: {
    state: "none" | "passed" | "today" | "ahead";
    days: number | null;
    urgency: "high" | "medium" | "low" | null;
  };
  topics_total: number;
  topics_mastered: number;
  quizzes: number;
  quiz_average: number | null;
  pending_tasks: number;
  next_session: string | null;
  course_id?: number | null; // see questions_asked
  course?: string | null; // the code of the course it is shared with
};

export type SubjectDetail = Subject & {
  topics: {
    topic: string;
    task: string;
    status: "Not started" | "Studied" | "Quizzed" | "Mastered";
    percent: number | null;
  }[];
};

export type PlanResult = {
  messages: { kind: "success" | "info" | "warning"; text: string }[];
};

export type Profile = {
  id: number;
  name: string;
  course: string;
  avatar: string;
  daily_limit: number;
};

export type Task = {
  id: number;
  title: string;
  subject_id: number | null;
  deadline: string;
  due: { state: "overdue" | "today" | "soon" | "later"; days: number };
  minutes: number;
  remaining: number;
};

export type StudySession = {
  id: number;
  task_id: number;
  title: string;
  topic: string | null;
  study_topic: string;
  subject_id: number | null;
  start_time: string;
  minutes: number;
  state: "done" | "missed" | "planned";
};

export type Schedule = { unscheduled: { title: string; minutes: number }[] };

export type Quiz = {
  id: string;
  topic: string;
  subject_id: number | null;
  asked: number;
  submitted: boolean;
  questions: { question: string; options: string[] }[];
  review: {
    score: number;
    total: number;
    percent: number;
    verdict: string;
    questions: {
      question: string;
      answer: string;
      explanation: string;
      given: string | null;
      correct: boolean;
    }[];
  } | null;
};

export type UnfinishedQuiz = {
  id: string;
  topic: string;
  subject_id: number | null;
  questions: number;
  created_at: string;
};

export type QuizResult = {
  topic: string;
  subject_id: number | null;
  score: number;
  total: number;
  taken_at: string;
};

export type NoteSummary = { id: number; title: string; created_at: string };

export type Highlight = {
  start: number;
  end: number;
  style: "yellow" | "green" | "pink" | "underline";
};

export type Note = NoteSummary & { content: string; highlights: Highlight[] };

export type NotesDraft = { title: string; content: string; truncated: boolean };

export type ChatMessage = { id: number; role: "user" | "assistant"; message: string };

export type Progress = {
  average: number | null;
  questions_asked?: number; // missing for a moment if the website is updated before the backend
  topics: {
    topic: string;
    correct: number;
    total: number;
    percent: number;
    level: "Weak" | "Developing" | "Strong";
    attempts: { score: number; total: number; taken_at: string }[];
  }[];
  recurring: string[];
  revise: string[];
  sessions_total: number;
  sessions_done: number;
  plan: {
    id: number;
    title: string;
    deadline: string;
    due?: Task["due"]; // see questions_asked
    finished: boolean;
    minutes: number;
    done_minutes: number;
    fraction: number;
    sessions_done: number;
    sessions: StudySession[];
  }[];
};

export type Advice = {
  action: "Practice" | "Revision" | "Explanation" | "Progression";
  topic: string | null;
  reason: string;
  source: string | null;
};

export type FilesAdded = { files: { name: string; added: boolean; message: string }[] };

export type LibraryFile = { name: string; kind: string; size: number; subject_id: number };

export type Announcement = {
  id: number;
  course_id: number | null;
  course: string | null; // null for the whole college
  title: string;
  body: string;
  author: string;
  created_at: string;
};

export type Notifications = {
  unread: number;
  items: {
    id: number;
    kind: string;
    title: string;
    body: string;
    link: string | null;
    created_at: string;
    read: boolean;
  }[];
};

// ---- For administrators ----

export type Person = {
  id: number;
  name: string;
  email: string;
  role: Account["role"];
  active: boolean;
  can_sign_in: boolean;
  programme: string;
  year: number | null;
  roll_number: string | null;
  department: string;
  erase_on: string | null; // when a departed student's study data will be deleted
  erased_on: string | null;
};

export type NewPerson = Person & { email_sent: boolean };

export type Course = {
  id: number;
  code: string;
  name: string;
  term: string;
  students: number;
  faculty: number;
};

export type Exam = {
  id: number;
  name: string;
  type: string;
  exam_date: string | null;
  max_marks: number;
};

export type CourseMember = Pick<Person, "id" | "name" | "email" | "role" | "active" | "roll_number">;

export type CourseDetail = Course & { people: CourseMember[]; exams: Exam[] };

export type CoursePeopleAdded = {
  course: CourseDetail;
  problems: { email: string; message: string }[];
};

/** Averages in percent. Null when too few students have results. */
export type GroupTotals = {
  exams: number | null;
  assignments: number | null;
  quizzes: number | null;
  support: number | null;
};

export type Overview = {
  smallest_group: number;
  students: number;
  faculty: number;
  totals: GroupTotals;
  study: { students: number; minutes: number; quizzes: number } | null;
  departments: (GroupTotals & { name: string; courses: number; students: number })[];
  courses: (GroupTotals & CourseName & { students: number })[];
};

export type ActivityLog = {
  entries: {
    id: number;
    created_at: string;
    actor: string | null;
    about: string;
    changes: string[];
  }[];
  more: boolean;
};

// ---- Marks and assignments ----

export type CourseName = Pick<Course, "id" | "code" | "name" | "term">;

export type Assignment = {
  id: number;
  title: string;
  instructions: string;
  due_at: string;
  max_marks: number | null;
};

type Counts = { recorded: number; published: number };

export type TaughtExam = Exam & Counts;
export type TaughtAssignment = Assignment & Counts;

export type TaughtCourse = CourseName & {
  students: number;
  exams: TaughtExam[];
  assignments: TaughtAssignment[];
  quizzes?: TaughtQuizSummary[]; // see questions_asked
  support: { id: number; name: string; roll_number: string | null; reasons: string[] }[];
};

/** What one student shares with a course. The numbers are of the last 7 days, the topics of all time. */
export type SharedStudy = {
  id: number;
  name: string;
  roll_number: string | null;
  minutes: number;
  days: number;
  missed: number;
  quizzes: number;
  topics: { topic: string; percent: number; level: "Weak" | "Developing" | "Strong"; quizzes: number }[];
};

export type ClassQuizName = {
  id: string;
  topic: string;
  state: "draft" | "scheduled" | "open" | "closed" | "released";
  opens_at: string | null;
  closes_at: string | null;
};

export type TaughtQuizSummary = ClassQuizName & { questions: number; handed_in: number };

export type TaughtQuiz = ClassQuizName & {
  questions: {
    question: string;
    options: string[];
    answer: string;
    explanation: string;
    right: number;
  }[];
  students: {
    id: number;
    name: string;
    roll_number: string | null;
    score: number | null;
    handed_in_at: string | null;
  }[];
};

export type ClassQuiz = ClassQuizName &
  Pick<Quiz, "questions" | "review"> & { course: string; handed_in_at: string | null };

export type MyClassQuiz = ClassQuizName & {
  handed_in_at: string | null;
  score: number | null;
  total: number | null;
};

type InRegister = { id: number; name: string; roll_number: string | null; published: boolean };

export type StudentMark = InRegister & { marks: number | null; absent: boolean };
export type ExamRegister = Exam & { students: StudentMark[] };

export type StudentHandIn = InRegister & {
  handed_in: boolean | null;
  marks: number | null;
  feedback: string;
};
export type HandInRegister = Assignment & { students: StudentHandIn[] };

export type MyCourse = CourseName & {
  exams: (Exam & { marks: number | null; absent: boolean; published: boolean })[];
  assignments: (Assignment & {
    past: boolean;
    handed_in: boolean | null;
    marks: number | null;
    feedback: string;
    published: boolean;
  })[];
  quizzes?: MyClassQuiz[]; // see questions_asked
};
