"""Intent classification: accuracy and confusion matrix of both approaches on eval/intent_set.csv (Section 1a).

Run from the repository root:  python eval/eval_intent.py [--tag before]
Writes to eval/results/: intent_predictions[_tag].csv, intent_confusion_<method>[_tag].csv/.png, intent_summary[_tag].json

Each question is classified on its own, with an empty cache. A question the classifier declines to label
("please rephrase") is counted as wrong and shown in the (no label) column of the confusion matrix.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from intent.classifier import classify  # noqa: E402
from retrieval.templates import ALL_INTENTS  # noqa: E402

METHODS = ["rules", "embedding"]
NO_LABEL = "(no label)"
OUT = ROOT / "eval" / "results"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="", help="suffix for the output files, e.g. 'before' or 'heldout'")
    parser.add_argument("--set", dest="dataset", default=str(ROOT / "eval" / "intent_set.csv"),
                        help="labelled CSV to evaluate (default: eval/intent_set.csv)")
    args = parser.parse_args()
    suffix = f"_{args.tag}" if args.tag else ""
    OUT.mkdir(parents=True, exist_ok=True)

    data = pd.read_csv(args.dataset)
    counts = data["intent"].value_counts()
    assert len(data) >= 50 and counts.min() >= 4 and set(counts.index) == set(ALL_INTENTS), counts.to_dict()

    for method in METHODS:
        data[method] = [classify(q, {}, method=method)["intent"] or NO_LABEL for q in data["question"]]
    data.to_csv(OUT / f"intent_predictions{suffix}.csv", index=False)

    summary = {"questions": len(data), "per_intent": counts.to_dict()}
    labels = ALL_INTENTS + [NO_LABEL]
    for method in METHODS:
        correct = data[method] == data["intent"]
        matrix = pd.crosstab(pd.Categorical(data["intent"], categories=ALL_INTENTS),
                             pd.Categorical(data[method], categories=labels), dropna=False)
        matrix.index.name, matrix.columns.name = "true", "predicted"
        matrix.to_csv(OUT / f"intent_confusion_{method}{suffix}.csv")
        per_intent = data.assign(correct=correct).groupby("intent")["correct"].mean().round(3).to_dict()
        summary[method] = {"accuracy": round(float(correct.mean()), 4), "correct": int(correct.sum()),
                           "declined": int((data[method] == NO_LABEL).sum()), "per_intent_accuracy": per_intent}

        fig, ax = plt.subplots(figsize=(10, 8))
        ax.imshow(matrix.to_numpy(), cmap="Blues")
        ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
        ax.set_yticks(range(len(ALL_INTENTS)), ALL_INTENTS)
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                value = matrix.iat[i, j]
                if value:
                    ax.text(j, i, value, ha="center", va="center", color="white" if value > 3 else "black")
        ax.set(title=f"Intent confusion matrix: {method} (accuracy {correct.mean():.1%}, n={len(data)})",
               xlabel="Predicted", ylabel="True")
        fig.tight_layout()
        fig.savefig(OUT / f"intent_confusion_{method}{suffix}.png", dpi=150)
        plt.close(fig)

        print(f"\n{method}: accuracy {correct.mean():.1%} ({int(correct.sum())}/{len(data)}), declined {summary[method]['declined']}")
        print(matrix.to_string())
        wrong = data.loc[~correct, ["id", "question", "intent", method]]
        if len(wrong):
            print("\nMisclassified:")
            print(wrong.to_string(index=False))

    (OUT / f"intent_summary{suffix}.json").write_text(json.dumps(summary, indent=2))
    print(f"\nWrote results to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
