export type Point = [number, number];

const MOST_POINTS = 500; // of one line, as the server allows

/** Leaves out the points that nobody would miss, to keep a line small. The Ramer-Douglas-Peucker way. */
function simpler(line: Point[], tolerance: number): Point[] {
  const keep = new Set([0, line.length - 1]);
  const parts = [[0, line.length - 1]];
  while (parts.length > 0) {
    const [start, end] = parts.pop()!;
    const [x, y] = line[start];
    const [dx, dy] = [line[end][0] - x, line[end][1] - y];
    const length = dx * dx + dy * dy;
    let farthest = 0;
    let most = tolerance;
    for (let i = start + 1; i < end; i++) {
      const [px, py] = [line[i][0] - x, line[i][1] - y];
      const along = length === 0 ? 0 : Math.min(1, Math.max(0, (px * dx + py * dy) / length));
      const distance = Math.hypot(px - along * dx, py - along * dy);
      if (distance > most) [farthest, most] = [i, distance];
    }
    if (farthest > 0) {
      keep.add(farthest);
      parts.push([start, farthest], [farthest, end]);
    }
  }
  return line.filter((_, index) => keep.has(index));
}

/** A line drawn in pixels, as parts of the page from 0 to 1. */
export function toPage(line: Point[], width: number, height: number): Point[] {
  let tolerance = 0.5;
  let short = simpler(line, tolerance);
  while (short.length > MOST_POINTS) short = simpler(line, (tolerance *= 2));
  const part = (value: number, whole: number) =>
    Math.round(Math.min(1, Math.max(0, value / whole)) * 10_000) / 10_000;
  return short.map(([x, y]) => [part(x, width), part(y, height)]);
}
