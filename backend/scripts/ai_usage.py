"""Show how much AI the background jobs have used, and roughly what it costs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import postgres  # noqa: E402

# US$ per million tokens for gemini-3.5-flash-lite, checked 2026-12-28
INPUT_PRICE, OUTPUT_PRICE = 0.30, 2.50


def cost(input_tokens, output_tokens):
    return (input_tokens * INPUT_PRICE + output_tokens * OUTPUT_PRICE) / 1_000_000


def main():
    with postgres.connect("DATABASE_URL") as conn:
        rows = conn.execute(
            "SELECT kind, count(*) AS runs, avg(seconds) AS seconds, sum(input_tokens) AS tokens_in, "
            "sum(output_tokens) AS tokens_out FROM app.agent_runs WHERE calls > 0 "
            "GROUP BY kind ORDER BY kind").fetchall()
    if not rows:
        print("No AI use recorded yet.")
        return
    print(f"{'Job':<15}{'Runs':>5}{'Seconds':>9}{'Tokens in':>11}{'Tokens out':>12}{'US$ each':>10}")
    for r in rows:
        print(f"{r['kind']:<15}{r['runs']:>5}{r['seconds']:>9.1f}{r['tokens_in'] / r['runs']:>11.0f}"
              f"{r['tokens_out'] / r['runs']:>12.0f}"
              f"{cost(r['tokens_in'], r['tokens_out']) / r['runs']:>10.4f}")
    print(f"Total so far: about US$ {sum(cost(r['tokens_in'], r['tokens_out']) for r in rows):.4f}")


if __name__ == "__main__":
    main()
