"""Qualitative sheet (Section 6): 1-5 fluency by two raters and a causal-language flag, 4 questions per intent.

Run from the repository root after eval/eval_llm.py:
    python eval/rating_sheet.py --tag baseline               # prints the items, writes the blank sheet
    python eval/rating_sheet.py --tag baseline --score       # after both raters filled it in: the results

The items are the questions marked rate=1 in eval/qa_set.csv (4 per intent; out of scope included), with the
answer of every compared model in one prompt style. Models are shown as letters A-D in a random order per
question, so the raters do not know which model wrote what; the key is in rating_key_<tag>.csv.
The 4 podium_prediction items are added with --prediction <csv> once the prediction explainer exists
(columns: id, question, model, answer).

Rubric (fluency, 1-5):
    5 natural, clear and well ordered; reads like a knowledgeable person
    4 clear, small awkwardness (repetition, stiff wording)
    3 understandable but clumsy, or padded with needless text
    2 hard to follow, badly ordered or partly ungrammatical
    1 unreadable or not an answer to the question
Causal flag (Y/N): the answer presents a statistic or a model feature as the cause of a result
("he won because of his pole positions", "the grid slot makes a podium likely").
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

OUT = ROOT / "eval" / "results"
RATER_COLUMNS = ["rater1_fluency", "rater2_fluency", "rater1_causal", "rater2_causal", "notes"]


def build(tag: str, style: str, prediction: str | None) -> None:
    answers = pd.read_csv(OUT / f"llm_answers_{tag}.csv", keep_default_na=False)
    items = {i["id"]: i for i in json.loads((ROOT / "eval" / "qa_snapshot.json").read_text())}
    rated = [i for i in items.values() if i["rate"] == 1]
    per_intent = pd.Series([i["intent"] for i in rated]).value_counts()
    assert (per_intent == 4).all(), f"rate=1 must mark 4 items per intent: {per_intent.to_dict()}"

    sheet = answers[answers["id"].isin([i["id"] for i in rated]) & (answers["style"] == style)]
    sheet = sheet[["id", "intent", "question", "model", "answer"]]
    if prediction:
        sheet = pd.concat([sheet, pd.read_csv(prediction).assign(intent="podium_prediction")], ignore_index=True)

    rng = random.Random(903)
    rows, key = [], []
    for item_id, group in sheet.groupby("id", sort=True):
        models = list(group["model"])
        rng.shuffle(models)
        for letter, model in zip("ABCDEFGH", models):
            row = group[group["model"] == model].iloc[0]
            rows.append({"id": item_id, "intent": row["intent"], "question": row["question"], "system": letter,
                         "answer": row["answer"], **{c: "" for c in RATER_COLUMNS}})
            key.append({"id": item_id, "system": letter, "model": model})
    pd.DataFrame(rows).to_csv(OUT / f"rating_sheet_{tag}.csv", index=False)
    pd.DataFrame(key).to_csv(OUT / f"rating_key_{tag}.csv", index=False)

    for item_id, group in pd.DataFrame(rows).groupby("id", sort=True):
        print(f"\n[{item_id}] ({group['intent'].iloc[0]}) {group['question'].iloc[0]}")
        for row in group.to_dict("records"):
            print(f"  {row['system']}: {row['answer']}")
    n_questions = sheet["id"].nunique()
    print(f"\n{n_questions} questions x {sheet['model'].nunique()} models ({style}-shot) -> "
          f"{(OUT / f'rating_sheet_{tag}.csv').relative_to(ROOT)}"
          + ("" if prediction else "\nAdd the 4 podium_prediction items with --prediction once the explainer exists."))


def score(tag: str) -> None:
    sheet = pd.read_csv(OUT / f"rating_sheet_{tag}.csv")
    sheet = sheet.merge(pd.read_csv(OUT / f"rating_key_{tag}.csv"), on=["id", "system"])
    for column in ("rater1_fluency", "rater2_fluency"):
        assert sheet[column].between(1, 5).all(), f"{column} must be filled with 1-5 on every row"
    for column in ("rater1_causal", "rater2_causal"):
        sheet[column] = sheet[column].astype(str).str.upper().str.startswith("Y")
    sheet["fluency"] = sheet[["rater1_fluency", "rater2_fluency"]].mean(axis=1)
    sheet["causal_any"] = sheet["rater1_causal"] | sheet["rater2_causal"]
    table = sheet.groupby("model").agg(answers=("id", "size"), fluency_mean=("fluency", "mean"),
                                       rater1=("rater1_fluency", "mean"), rater2=("rater2_fluency", "mean"),
                                       causal_flags=("causal_any", "sum")).round(2)
    gap = (sheet["rater1_fluency"] - sheet["rater2_fluency"]).abs()
    agreement = {"exact": round(float((gap == 0).mean()), 3), "within_1": round(float((gap <= 1).mean()), 3),
                 "spearman": round(float(sheet["rater1_fluency"].corr(sheet["rater2_fluency"], method="spearman")), 3),
                 "causal_flag_agreement": round(float((sheet["rater1_causal"] == sheet["rater2_causal"]).mean()), 3)}
    print(table.to_string())
    print("\nrater agreement:", agreement)
    table.to_csv(OUT / f"rating_results_{tag}.csv")
    (OUT / f"rating_agreement_{tag}.json").write_text(json.dumps(agreement, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    parser.add_argument("--style", default="few", choices=["zero", "few"])
    parser.add_argument("--prediction", help="CSV with the podium_prediction answers (id, question, model, answer)")
    parser.add_argument("--score", action="store_true", help="summarise a filled-in sheet")
    args = parser.parse_args()
    score(args.tag) if args.score else build(args.tag, args.style, args.prediction)


if __name__ == "__main__":
    main()
