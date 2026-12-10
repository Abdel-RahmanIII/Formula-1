"""Explanation evaluation (Sections 4c and 6): driver-and-race cases through the prediction path and every model.

    python eval/eval_explain.py                    # all models
    python eval/eval_explain.py --models gpt-oss-120b --pause 2
    python eval/eval_explain.py --rescore          # rescore the saved answers (after a metric change), no model calls

For each case in eval/explain_cases.csv (driver_id, race_id, optional grid; at least one predicted podium and one
predicted non-podium): pre-race features (prediction.features.prefill), the saved model and SHAP
(prediction.predictor), the pre-race graph facts before the race date (retrieval PREDICTION_FACTS), the explanation
prompt (prediction.explain), one call per model. Scores per answer (prediction.explain.score_explanation):
    fidelity_recall     share of the strongest local contributions (top 3 up + top 3 down) the explanation names
    fidelity_precision  share of the features it names that are among those strongest contributions
    zero_weight_cited   a feature with zero global importance named (should never happen)
    unsupported_numbers numbers that are not in the context (invented or recomputed)
    causal_words        "causes", "leads to", "due to", ... (a contribution presented as a cause)
plus latency and input/output tokens. Writes eval/results/explain_results.csv, explain_summary.csv and
explain_answers.md (every case with its context and all answers, for the report and the raters).
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llm.client import MODELS  # noqa: E402
from prediction.explain import build_context, explain, score_explanation  # noqa: E402
from prediction.features import prefill  # noqa: E402
from prediction.predictor import get_predictor  # noqa: E402
from retrieval.graph import run_prediction_facts  # noqa: E402

CASES = ROOT / "eval" / "explain_cases.csv"
OUT = ROOT / "eval" / "results"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--pause", type=float, default=3.0, help="seconds between calls (Groq free tier)")
    parser.add_argument("--rescore", action="store_true", help="reuse eval/results/explain_results.csv answers")
    args = parser.parse_args()
    predictor = get_predictor()
    cases = pd.read_csv(CASES)
    rows, report = [], ["# Explanation cases\n"]
    saved = pd.read_csv(OUT / "explain_results.csv") if args.rescore else None
    for case in cases.itertuples():
        grid = None if pd.isna(case.grid) else int(case.grid)
        info = prefill(int(case.driver_id), int(case.race_id), grid)
        result = predictor.predict(info["values"])
        race = info["race"]
        facts = run_prediction_facts({"driver_id": int(case.driver_id), "constructor_id": info["constructor_id"],
                                      "circuit_id": race["circuit_id"], "season": race["year"], "before_date": race["date"]})
        context = build_context(result, info, facts, predictor)
        actual = info["actual"] or {}
        head = (f"## {case.id}. {info['driver_name']}, {race['year']} {race['name']} · {case.case}\n\n"
                f"{case.why}. Probability {result.probability:.0%}, predicted {result.label_text}, actual finish "
                f"{'P' + str(actual['position']) if actual.get('position') else 'not classified'}.\n")
        report += [head, "<details><summary>Context given to the models</summary>\n\n```\n" + context["text"]
                   + "\n```\n</details>\n"]
        print(head.splitlines()[0])
        for model in args.models:
            if saved is not None:
                old = saved[(saved["case"] == case.id) & (saved["model"] == model)].iloc[0]
                reply = {"text": old["explanation"], "error": None if pd.isna(old["error"]) else old["error"],
                         "latency_s": old["latency_s"], "input_tokens": old["input_tokens"],
                         "output_tokens": old["output_tokens"]}
            else:
                reply = explain(context, model)
            scores = score_explanation(reply["text"], context) if not reply["error"] else {}
            rows.append({"case": case.id, "driver": info["driver_name"], "race": f"{race['year']} {race['name']}",
                         "probability": round(result.probability, 3), "predicted": result.label_text,
                         "actual_position": actual.get("position"), "actual_podium": actual.get("podium"),
                         "model": model, "model_id": MODELS[model]["id"], "error": reply["error"],
                         "latency_s": reply["latency_s"], "input_tokens": reply["input_tokens"],
                         "output_tokens": reply["output_tokens"],
                         "top_contributions": ", ".join(context["top_up"] + context["top_down"]),
                         **{k: (", ".join(map(str, v)) if isinstance(v, list) else v) for k, v in scores.items()},
                         "explanation": reply["text"]})
            report.append(f"**{MODELS[model]['id']}**" + (" · API connection error" if reply["error"] else
                          f" · fidelity {scores['fidelity_recall']:.0%} / {scores['fidelity_precision']:.0%}") +
                          f"\n\n{reply['text']}\n")
            if reply["error"]:
                print(f"   {model:<18} ERROR {str(reply.get('detail'))[:60]}")
            else:
                print(f"   {model:<18} recall {scores['fidelity_recall']:.2f} precision {scores['fidelity_precision']:.2f} "
                      f"numbers {scores['unsupported_numbers']} causal {scores['causal_words']}")
            if MODELS[model]["provider"] == "groq" and saved is None:
                time.sleep(args.pause)
    table = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "explain_results.csv", index=False)
    ok = table[table["error"].isna()].copy()
    ok["has_unsupported_number"] = ok["unsupported_numbers"].fillna("").astype(str).str.len() > 0
    ok["has_causal_words"] = ok["causal_words"].fillna("").astype(str).str.len() > 0
    ok["zero_weight"] = ok["zero_weight_cited"].fillna("").astype(str).str.len() > 0
    summary = table.groupby("model").agg(answers=("case", "size"), errors=("error", lambda s: s.notna().sum())).join(
        ok.groupby("model").agg(fidelity_recall=("fidelity_recall", "mean"), fidelity_precision=("fidelity_precision", "mean"),
                                unsupported_numbers=("has_unsupported_number", "sum"), causal=("has_causal_words", "sum"),
                                zero_weight_cited=("zero_weight", "sum"), words=("words", "mean"),
                                latency_s=("latency_s", "mean"), input_tokens=("input_tokens", "mean"),
                                output_tokens=("output_tokens", "mean"))).round(3)
    summary.to_csv(OUT / "explain_summary.csv")
    (OUT / "explain_answers.md").write_text("\n".join(report), encoding="utf-8")
    print("\n" + summary.to_string())
    print(f"\nWrote {OUT.relative_to(ROOT)}/explain_results.csv, explain_summary.csv, explain_answers.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
