/** The Quiz page with the topic and subject already filled in. */
export function quizLink(topic: string | null, subjectId: number | null = null) {
  const query = new URLSearchParams();
  if (topic) query.set("topic", topic);
  if (subjectId) query.set("subject", String(subjectId));
  return query.size ? `/quiz?${query}` : "/quiz";
}
