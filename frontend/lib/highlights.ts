import type { Highlight } from "./api";

export type Tool = Highlight["style"] | "clear";

/** What is left of the marks when the characters from start up to end are taken out. */
function cut(marks: Highlight[], start: number, end: number) {
  return marks.flatMap((mark) => {
    if (mark.end <= start || mark.start >= end) return [mark];
    return [
      { ...mark, end: start },
      { ...mark, start: end },
    ].filter((piece) => piece.end > piece.start);
  });
}

/** Text has at most one colour, and can be underlined as well. */
export function mark(marks: Highlight[], tool: Tool, start: number, end: number): Highlight[] {
  if (tool === "clear") return cut(marks, start, end);
  const underline = marks.filter((old) => old.style === "underline");
  const colours = marks.filter((old) => old.style !== "underline");
  const [layer, others] = tool === "underline" ? [underline, colours] : [colours, underline];
  // Marks of the same style that touch become one
  let whole = { start, end, style: tool };
  const rest = cut(layer, start, end).filter((old) => {
    if (old.style !== tool || (old.end !== start && old.start !== end)) return true;
    whole = { ...whole, start: Math.min(whole.start, old.start), end: Math.max(whole.end, old.end) };
    return false;
  });
  return [...others, ...rest, whole];
}

type Node = {
  type: string;
  tagName?: string;
  value?: string;
  properties?: Record<string, unknown>;
  children?: Node[];
};

const TABLE = new Set(["table", "thead", "tbody", "tfoot", "tr"]);

/** A rehype plugin that puts the marks into the page. Positions count the characters of the text
 * as the browser shows it, so the text here must be exactly the text on the page. */
export function showMarks({ marks, classes }: { marks: Highlight[]; classes: Record<string, string> }) {
  return (tree: unknown) => {
    let position = 0;

    function pieces(text: string): Node[] {
      const start = position;
      position += text.length;
      const mine = marks.filter((m) => m.start < position && m.end > start);
      // Line breaks between blocks are not visible, and a mark is not allowed there
      if (mine.length === 0 || (text.includes("\n") && !text.trim())) {
        return [{ type: "text", value: text }];
      }
      const edges = [start, position, ...mine.flatMap((m) => [m.start, m.end])]
        .filter((edge) => edge >= start && edge <= position)
        .sort((a, b) => a - b);
      return edges.slice(1).flatMap((end, index): Node[] => {
        const from = edges[index];
        if (from === end) return [];
        const styles = mine.filter((m) => m.start <= from && m.end >= end).map((m) => m.style);
        const node: Node = { type: "text", value: text.slice(from - start, end - start) };
        if (styles.length === 0) return [node];
        return [
          {
            type: "element",
            tagName: styles.some((style) => style !== "underline") ? "mark" : "u",
            properties: { className: styles.map((style) => classes[style]) },
            children: [node],
          },
        ];
      });
    }

    function visit(node: Node) {
      node.children = node.children?.flatMap((child) => {
        if (child.type === "text" || child.type === "raw") {
          const text = child.value ?? "";
          // React leaves these out of tables
          if (TABLE.has(node.tagName ?? "") && !text.trim()) return [];
          return pieces(text);
        }
        visit(child);
        return [child];
      });
    }

    visit(tree as Node);
  };
}
