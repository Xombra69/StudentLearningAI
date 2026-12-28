function link(page: string, topic: string | null, subjectId: number | null) {
  const query = new URLSearchParams();
  if (topic) query.set("topic", topic);
  if (subjectId) query.set("subject", String(subjectId));
  return query.size ? `${page}?${query}` : page;
}

/** The Quiz page with the topic and subject already filled in. */
export function quizLink(topic: string | null, subjectId: number | null = null) {
  return link("/quiz", topic, subjectId);
}

/** The Notes page with the topic and subject already filled in. */
export function notesLink(topic: string, subjectId: number | null = null) {
  return link("/notes", topic, subjectId);
}
