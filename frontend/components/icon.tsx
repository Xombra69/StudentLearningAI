const SHAPES = {
  today: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4M9 15l2 2 4-4",
  subjects: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
  study: "M12 4 2 9l10 5 10-5zM6 11.5V17c0 1.5 3 3 6 3s6-1.5 6-3v-5.5M22 9v6",
  notes: "M4 20h4L19 9l-4-4L4 16zM13 7l4 4M13 20h7",
  chat: "M4 5h16v11H10l-5 4v-4H4zM8 9h8M8 12h5",
  quiz: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .8-1 1.7M12 16.5v.5",
  progress: "M3 17l6-6 4 4 8-8M15 7h6v6",
  assignments: "M9 4h6v3H9zM9 5H5v16h14V5h-4M9 12h6M9 16h4",
  leaderboard: "M8 4h8v6a4 4 0 0 1-8 0zM8 5H4v2a3 3 0 0 0 4 3M16 5h4v2a3 3 0 0 1-4 3M12 14v4M8 20h8M10 18h4",
  marks: "M6 3h9l4 4v14H6zM9 13l2 2 4-4M9 8h3",
  people:
    "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.5a6.5 6.5 0 0 1 3.5 5.5",
  announcements: "M4 10v5h3l8 4V6L7 10zM7 15v5h3v-3.5M18.5 10a3.5 3.5 0 0 1 0 5",
  menu: "M4 7h16M4 12h16M4 17h16",
  close: "M6 6l12 12M18 6L6 18",
};

export type IconName = keyof typeof SHAPES;

export default function Icon({ name }: { name: IconName }) {
  return (
    <svg
      aria-hidden="true"
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={SHAPES[name]} />
    </svg>
  );
}
