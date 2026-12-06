"""Sensitivity of the embedding classifier to its two thresholds (Section 1a: minimum score and margin).

    python eval/sweep_embedding.py

For every (MIN_SCORE, MARGIN) pair, the accuracy on the graph and prediction questions of eval/intent_set.csv
(out-of-scope is decided by rules, never by similarity, so those rows are left out), split into right, wrong and
"please rephrase" (declined). A wrong answer is worse than a declined one. Writes eval/results/embedding_sweep.csv.
Use it to choose the thresholds on one set and confirm on the held-out set; do not tune on the held-out set.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from intent.embedding import classify_embedding  # noqa: E402

items = pd.read_csv(ROOT / "eval" / "intent_set.csv")
items = items[items["intent"] != "out_of_scope"].reset_index(drop=True)
scores = [classify_embedding(q, min_score=0.0, margin=0.0) for q in items["question"]]   # best intent + all similarities

rows = []
for min_score in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70):
    for margin in (0.0, 0.01, 0.02, 0.03, 0.05, 0.08, 0.10):
        right = wrong = declined = 0
        for (best, _, sims), truth in zip(scores, items["intent"]):
            ranked = sorted(sims.values(), reverse=True)
            if ranked[0] < min_score or (len(ranked) > 1 and ranked[0] - ranked[1] < margin):
                declined += 1
            elif best == truth:
                right += 1
            else:
                wrong += 1
        rows.append({"min_score": min_score, "margin": margin, "right": right, "wrong": wrong, "declined": declined,
                     "accuracy_pct": round(100 * right / len(items), 1), "n": len(items)})
table = pd.DataFrame(rows)
out = ROOT / "eval" / "results" / "embedding_sweep.csv"
table.to_csv(out, index=False)
pivot = table.pivot(index="min_score", columns="margin", values="accuracy_pct")
print(f"{len(items)} questions (graph + prediction intents)\n\naccuracy % by min_score (rows) and margin (columns):\n{pivot.to_string()}")
wrong = table.pivot(index="min_score", columns="margin", values="wrong")
print(f"\nwrong labels (not declined):\n{wrong.to_string()}")
best = table.sort_values(["wrong", "accuracy_pct"], ascending=[True, False]).iloc[0]
current = table[(table.min_score == 0.55) & (table.margin == 0.03)].iloc[0]
print(f"\ncurrent (0.55, 0.03): {current.right} right, {current.wrong} wrong, {current.declined} declined")
print(f"fewest wrong, then most right: ({best.min_score}, {best.margin}): {best.right} right, {best.wrong} wrong, {best.declined} declined")
print(f"Wrote {out.relative_to(ROOT)}")
