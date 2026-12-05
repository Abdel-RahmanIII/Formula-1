"""Run a list of questions through the chatbot, exactly as the chat view does, and save the answers.

Run from the repository root (needs .env with the Neo4j and Groq credentials):

    python eval/ask_bot.py eval/questions_1960_2022.csv
    python eval/ask_bot.py eval/results/rating_sheet_baseline.csv --models gpt-oss-120b qwen3.8-27b
    python eval/ask_bot.py eval/questions_1960_2022.csv --no-llm        # pipeline only: intent, template, rows

Input: any CSV with a `question` (or `turns`) column; turns of one conversation are joined by " || ".
Optional columns `id`, `intent` (the expected intent) and `pattern` / `category` are copied to the output.
Repeated questions (the rating sheet has one row per model) are asked once.

Each conversation starts with an empty entity cache; the turns go through classify -> update_cache, the last
turn's template runs on the graph, and every chosen model answers from the same rows. Refusals, clarifications
and empty results get the chat's fixed text without a model call.

Writes eval/results/bot_answers_<input name>.csv (one row per question, one answer column per model) and
a readable .md next to it.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from intent.classifier import classify, update_cache  # noqa: E402
from llm.answer import NO_DATA, answer_many, refusal  # noqa: E402
from llm.client import DEFAULT_MODELS, MODELS  # noqa: E402
from retrieval.graph import run_template  # noqa: E402

TURN_SEPARATOR = " || "
RESULTS = ROOT / "eval" / "results"


def load_questions(path: Path) -> pd.DataFrame:
    table = pd.read_csv(path, keep_default_na=False)
    column = "question" if "question" in table.columns else "turns" if "turns" in table.columns else None
    if column is None:
        sys.exit(f"{path} has no 'question' or 'turns' column (columns: {list(table.columns)})")
    table = table.rename(columns={column: "question", "category": "pattern"})
    if "id" not in table.columns:
        table["id"] = range(1, len(table) + 1)
    keep = [c for c in ("id", "intent", "pattern", "question") if c in table.columns]
    return table[keep].drop_duplicates(subset=["id", "question"]).reset_index(drop=True)


def readable(entities: dict) -> str:
    shown = {k: (v["name"] if isinstance(v, dict) and "name" in v else v) for k, v in entities.items()
             if v is not None and not k.startswith("_") and k not in ("intent", "template")}
    return json.dumps(shown, ensure_ascii=False)


def ask(turns: list, models: list, few_shot: bool, use_llm: bool) -> dict:
    """One conversation through the pipeline; returns the output row (without the input columns)."""
    cache: dict = {}
    for turn in turns:
        result = classify(turn, cache)
        cache = update_cache(cache, result)
    out = {"bot_intent": result["intent"], "template": result["template"], "follow_up": result["follow_up"],
           "entities": readable(cache), "rows": None, "fixed_answer": None}

    if result["intent"] == "out_of_scope":
        out.update(outcome="refused", fixed_answer=refusal(result["reason"]))
    elif result["needs_clarification"]:
        out.update(outcome="clarify", fixed_answer=result["clarification_question"])
    elif result["intent"] is None:
        out.update(outcome="rephrase", fixed_answer="Could you rephrase that question?")
    elif result["intent"] == "podium_prediction":
        out.update(outcome="prediction", fixed_answer="(sent to the podium predictor view)")
    else:
        try:
            retrieval = run_template(result["intent"], result["params"], result["template"])
        except Exception as error:   # noqa: BLE001  a failed query is a result too
            out.update(outcome="graph_error", fixed_answer=f"Graph query failed: {type(error).__name__}")
            retrieval = None
        if retrieval is not None:
            out["rows"] = len(retrieval["rows"])
            out["template"] = retrieval["template"]
            if not retrieval["rows"]:
                out.update(outcome="no_data", fixed_answer=NO_DATA)
            else:
                out["outcome"] = "answer"
                if use_llm:
                    for reply in answer_many(turns[-1], result["intent"], cache, retrieval, models, few_shot):
                        m = reply["model"]
                        out[f"answer_{m}"] = reply["answer"]
                        out[f"latency_{m}"] = round(reply["latency_s"], 2)
                        out[f"tokens_{m}"] = reply["input_tokens"] + reply["output_tokens"]
                        out[f"error_{m}"] = reply["debug"] or reply["error"] or ""
                    return out

    for m in models:   # fixed text: the same for every model, no call made
        out[f"answer_{m}"] = out["fixed_answer"] if out["fixed_answer"] else "(not sent to a model: --no-llm)"
    return out


def write_markdown(path: Path, table: pd.DataFrame, models: list) -> None:
    lines = [f"# Chatbot answers: {path.stem}", ""]
    for row in table.to_dict("records"):
        expected = row.get("intent", "")
        mark = "" if not expected else (" ✓" if row["intent_ok"] else f" ✗ (expected {expected})")
        lines += [f"## {row['id']}. {row['question']}", "",
                  f"`{row['outcome']}` · intent `{row['bot_intent']}`{mark} · template `{row['template']}` · "
                  f"rows {row['rows'] if row['rows'] is not None else '-'}", ""]
        for m in models:
            error = row.get(f"error_{m}") or ""
            lines += [f"**{m}**{' (API error, fallback shown)' if error else ''}:", "",
                      str(row.get(f"answer_{m}", "")).strip(), ""]
    path.write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("questions", type=Path, help="CSV with a question (or turns) column")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS, choices=list(MODELS))
    parser.add_argument("--zero-shot", action="store_true", help="prompt without the few-shot examples")
    parser.add_argument("--no-llm", action="store_true", help="pipeline only, no model calls")
    parser.add_argument("--limit", type=int, help="only the first N questions")
    parser.add_argument("--pause", type=float, default=6.0,
                        help="seconds between questions that call the models (Groq free tier: 8,000 tokens/min)")
    parser.add_argument("--out", type=Path, help="output CSV (default eval/results/bot_answers_<input>.csv)")
    args = parser.parse_args()

    questions = load_questions(args.questions)
    if args.limit:
        questions = questions.head(args.limit)
    out_path = (args.out or RESULTS / f"bot_answers_{args.questions.stem}.csv").resolve()
    print(f"{len(questions)} questions from {args.questions} · models: {', '.join(args.models)}"
          f" · {'zero' if args.zero_shot else 'few'}-shot{' · no LLM' if args.no_llm else ''}\n")

    rows = []
    for i, q in enumerate(questions.to_dict("records")):
        turns = [t.strip() for t in str(q["question"]).split(TURN_SEPARATOR)]
        started = time.time()
        out = ask(turns, args.models, not args.zero_shot, not args.no_llm)
        expected = q.get("intent") or ""
        out["intent_ok"] = (out["bot_intent"] == expected) if expected else None
        rows.append(q | out)
        flag = "" if out["intent_ok"] is not False else f"  <-- expected {expected}"
        print(f"{q['id']:>4} {out['outcome']:<10} {str(out['bot_intent']):<24} {str(out['template']):<25} "
              f"rows={str(out['rows']):<4} {time.time() - started:5.1f}s | {q['question']}{flag}")
        if out["outcome"] == "answer" and not args.no_llm and i < len(questions) - 1:
            time.sleep(args.pause)

    table = pd.DataFrame(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_path, index=False)
    write_markdown(out_path.with_suffix(".md"), table, args.models)

    print(f"\nOutcomes: {table['outcome'].value_counts().to_dict()}")
    if table["intent_ok"].notna().any():
        checked = table[table["intent_ok"].notna()]
        print(f"Intent matches the expected one: {int(checked['intent_ok'].sum())}/{len(checked)}")
    errors = sum((table.get(f"error_{m}", pd.Series(dtype=str)).fillna("") != "").sum() for m in args.models)
    if errors:
        print(f"Model calls that failed (fallback text saved): {errors}")
    print(f"Wrote {out_path.relative_to(ROOT)} and {out_path.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
