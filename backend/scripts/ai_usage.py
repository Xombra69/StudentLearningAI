"""Show how much AI the background jobs have used, and roughly what it costs."""
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[1] / "data" / "student_learning.db"
# US$ per million tokens for gemini-3.5-flash-lite, checked 2026-12-28
INPUT_PRICE, OUTPUT_PRICE = 0.30, 2.50


def cost(input_tokens, output_tokens):
    return (input_tokens * INPUT_PRICE + output_tokens * OUTPUT_PRICE) / 1_000_000


def main(database=DATABASE):
    conn = sqlite3.connect(f"{Path(database).resolve().as_uri()}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT kind, COUNT(*), AVG(seconds), SUM(input_tokens), SUM(output_tokens) "
            "FROM agent_runs WHERE calls > 0 GROUP BY kind ORDER BY kind").fetchall()
    finally:
        conn.close()
    if not rows:
        print("No AI use recorded yet.")
        return
    print(f"{'Job':<15}{'Runs':>5}{'Seconds':>9}{'Tokens in':>11}{'Tokens out':>12}{'US$ each':>10}")
    for kind, runs, seconds, tokens_in, tokens_out in rows:
        print(f"{kind:<15}{runs:>5}{seconds:>9.1f}{tokens_in / runs:>11.0f}"
              f"{tokens_out / runs:>12.0f}{cost(tokens_in, tokens_out) / runs:>10.4f}")
    print(f"Total so far: about US$ {sum(cost(r[3], r[4]) for r in rows):.4f}")


if __name__ == "__main__":
    main()
