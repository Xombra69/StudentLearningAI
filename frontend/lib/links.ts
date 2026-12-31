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

/** A subject's page, ready to study the topic. */
export function notesLink(topic: string, subjectId: number) {
  return link("/notes", topic, subjectId);
}
