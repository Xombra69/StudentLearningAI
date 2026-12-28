export const AVATARS: Record<string, { picture: string; name: string }> = {
  fox: { picture: "🦊", name: "Fox" },
  panda: { picture: "🐼", name: "Panda" },
  rocket: { picture: "🚀", name: "Rocket" },
  moon: { picture: "🌙", name: "Moon" },
  owl: { picture: "🦉", name: "Owl" },
};

/** Sent when the student changes their picture, so that the menu shows the new one. */
export const PROFILE_CHANGED = "profile-changed";
