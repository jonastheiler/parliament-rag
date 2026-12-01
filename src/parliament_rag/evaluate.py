"""Compare keyword, vector and hybrid retrieval on the hand-written questions.

    python -m parliament_rag.evaluate            # all modes
    python -m parliament_rag.evaluate keyword    # only some

A question counts as found at rank r when one of its gold businesses is the r-th distinct
business in the results. Questions without an answer in the corpus are left out here; they
test the generation step in M3.
"""

import json
import sys
from pathlib import Path

from parliament_rag.retrieve import MODES, search

QUESTIONS_PATH = Path("eval/questions.jsonl")
K = 10


def load_questions(path: Path = QUESTIONS_PATH) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def first_hit(numbers: list[str], gold: list[str]) -> int | None:
    """Rank (1-based) of the first gold business among distinct businesses, or None."""
    distinct = list(dict.fromkeys(numbers))  # one business can have several chunks
    for rank, number in enumerate(distinct, start=1):
        if number in gold:
            return rank
    return None


def scores(ranks: list[int | None]) -> dict[str, float]:
    n = len(ranks)
    return {
        "hit@1": sum(r == 1 for r in ranks if r) / n,
        "hit@5": sum(r <= 5 for r in ranks if r) / n,
        # Mean reciprocal rank: 1 for rank 1, 1/2 for rank 2, ..., 0 if not in the top K.
        "MRR": sum(1 / r for r in ranks if r) / n,
    }


def main(modes: list[str]) -> None:
    questions = [q for q in load_questions() if q["numbers"]]
    print(f"{len(questions)} questions, top {K} chunks\n")
    print("| mode | hit@1 | hit@5 | MRR |\n|---|---|---|---|")
    for mode in modes:
        ranks = []
        for q in questions:
            numbers = [r["number"] for r in search(q["question"], mode, K)]
            ranks.append(first_hit(numbers, q["numbers"]))
        s = scores(ranks)
        print(f"| {mode} | {s['hit@1']:.2f} | {s['hit@5']:.2f} | {s['MRR']:.2f} |")


if __name__ == "__main__":
    main(sys.argv[1:] or MODES)
