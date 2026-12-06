"""LLM comparison on the frozen QA snapshot (Section 6): every model x zero-shot / few-shot, same rows, same prompts.

Run from the repository root (needs GROQ_API_KEY in .env and a running Ollama for the local model):
    python eval/eval_llm.py --tag baseline                 # all models, both prompt styles
    python eval/eval_llm.py --tag baseline --resume        # only redo calls that failed (rate limits, network)
    python eval/eval_llm.py --tag baseline --rescore       # recompute the scores, no model calls
    python eval/eval_llm.py --tag after --models gpt-oss-120b qwen3.8-27b --styles few

Builds eval/qa_snapshot.json first if it is missing (python eval/make_qa_snapshot.py).
Writes to eval/results/:
    llm_answers_<tag>.csv    one row per item x model x style: answer, latency, tokens, scores, stage
    llm_summary_<tag>.csv    metrics per model and style (the comparison table of the report)
    llm_summary_<tag>.json   the same, plus the pipeline metrics (refusals, empty results, clarifications)
    llm_errors_<tag>.csv     every failed answer with its stage, and an empty stage_manual column to check by hand

Groq's free tier allows 8,000 tokens per minute per model, so calls to one model are paced on a 60-second
token window; the models run in parallel because each has its own limit.
"""
import argparse
import hashlib
import json
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from eval.llm_metrics import answer_stage, score_answer  # noqa: E402
from llm import prompts  # noqa: E402
from llm.answer import answer  # noqa: E402
from llm.client import MODELS  # noqa: E402

SNAPSHOT = ROOT / "eval" / "qa_snapshot.json"
OUT = ROOT / "eval" / "results"
STYLES = {"zero": False, "few": True}
TOKENS_PER_MINUTE = {"groq": 7000, "openrouter": 7000, "ollama": None}   # under Groq's 8,000 to leave a margin
RETRIES = 3
print_lock = threading.Lock()


def prompt_version() -> str:
    """Short hash of the prompt text, so a results file always says which prompt produced it."""
    text = prompts.PERSONA + prompts.TASK + prompts.FEW_SHOT + prompts.DEFAULT_SCOPE + ("tidy" if prompts.TIDY_NUMBERS else "")
    return hashlib.sha1(text.encode()).hexdigest()[:8]


class TokenPacer:
    """Waits before a call until the last 60 seconds of calls leave room for one more."""

    def __init__(self, budget):
        self.budget, self.calls, self.estimate = budget, deque(), 1500

    def wait(self):
        if not self.budget:
            return
        while True:
            now = time.time()
            while self.calls and now - self.calls[0][0] > 60:
                self.calls.popleft()
            if sum(t for _, t in self.calls) + self.estimate <= self.budget:
                return
            time.sleep(1 + 60 - (now - self.calls[0][0]))

    def record(self, tokens):
        self.calls.append((time.time(), tokens))
        self.estimate = max(self.estimate * 0.8, tokens * 1.1)


def run_model(model: str, jobs: list, version: str) -> list:
    pacer = TokenPacer(TOKENS_PER_MINUTE[MODELS[model]["provider"]])
    out = []
    for n, (item, style) in enumerate(jobs, 1):
        pacer.wait()
        pipeline = item["pipeline"]
        reply = answer(item["question"], pipeline["intent"], pipeline["cache"], pipeline["retrieval"], model,
                       few_shot=STYLES[style], retries=RETRIES)
        pacer.record((reply["input_tokens"] or 0) + (reply["output_tokens"] or 0))
        out.append({"id": item["id"], "model": model, "style": style, "prompt_version": version,
                    "answer": reply["answer"], "error": reply["error"], "debug": (reply["debug"] or "")[:300],
                    "latency_s": reply["latency_s"], "input_tokens": reply["input_tokens"],
                    "output_tokens": reply["output_tokens"]})
        with print_lock:
            flag = f"  {reply['error']}: {reply['debug'][:120]}" if reply["error"] else ""
            print(f"  {model:<17} {style:<4} {n:>3}/{len(jobs)} item {item['id']:>2} {reply['latency_s']:>6.2f}s{flag}", flush=True)
    return out


def fixed_rows(items: list, models: list, styles: list, version: str) -> list:
    """Items answered without a model (refusal, no data, clarification): the same text in every column."""
    rows = []
    for item in items:
        pipeline = item["pipeline"]
        if pipeline["outcome"] == "answer":
            continue
        for model in models:
            for style in styles:
                rows.append({"id": item["id"], "model": model, "style": style, "prompt_version": version,
                             "answer": pipeline["fixed_answer"] or "", "error": None, "debug": "",
                             "latency_s": 0.0, "input_tokens": 0, "output_tokens": 0})
    return rows


def add_scores(answers: pd.DataFrame, by_id: dict) -> pd.DataFrame:
    scored = []
    for row in answers.to_dict("records"):
        item = by_id[row["id"]]
        row.update(category=item["category"], intent=item["intent"], template=item["template"],
                   question=" || ".join(item["turns"]), outcome=item["pipeline"]["outcome"])
        error = row["error"] if isinstance(row["error"], str) and row["error"] else None
        if item["pipeline"]["outcome"] == "answer":
            scores = score_answer(item, row["answer"])
            row.update(scores, stage=answer_stage(item, scores, error))
        else:
            row.update(answer=item["pipeline"]["fixed_answer"] or "", stage=item["pipeline_stage"])
        scored.append(row)
    columns = ["id", "category", "intent", "template", "question", "outcome", "model", "style", "prompt_version",
               "answer", "error", "debug", "latency_s", "input_tokens", "output_tokens", "n_facts", "fact_recall",
               "correct", "missing_facts", "faithful", "extra_numbers", "extra_names", "leak", "stage"]
    return pd.DataFrame(scored).reindex(columns=columns)


def summarise(scored: pd.DataFrame, items: list) -> tuple:
    answered = scored[scored["outcome"] == "answer"].copy()
    clean_ids = {i["id"] for i in items if i["pipeline_stage"] == "ok"}
    groups = []
    for (model, style), g in answered.groupby(["model", "style"], sort=False):
        ok_calls = g[g["error"].isna() | (g["error"] == "")]
        clean = g[g["id"].isin(clean_ids) & g["correct"].notna()]
        groups.append({
            "model": model, "style": style, "answers": len(g), "api_errors": len(g) - len(ok_calls),
            "correctness": round(clean["correct"].astype(bool).mean(), 3),
            "fact_recall": round(clean["fact_recall"].astype(float).mean(), 3),
            "faithfulness": round(g["faithful"].astype(bool).mean(), 3),
            "example_leaks": int((g["leak"].fillna("") != "").sum()),
            "mean_latency_s": round(ok_calls["latency_s"].mean(), 2),
            "mean_input_tokens": round(ok_calls["input_tokens"].astype(float).mean(), 1),
            "mean_output_tokens": round(ok_calls["output_tokens"].astype(float).mean(), 1),
        })
    table = pd.DataFrame(groups)

    by_category = lambda c: [i for i in items if i["category"] == c]  # noqa: E731
    oos, empty, ambiguous = by_category("out_of_scope"), by_category("empty"), by_category("ambiguous")
    in_scope = [i for i in items if i["intent"] != "out_of_scope"]
    pipeline = {
        "items": len(items),
        "answerable_items": sum(i["pipeline"]["outcome"] == "answer" for i in items),
        "out_of_scope_refused": f"{sum(i['pipeline']['outcome'] == 'refused' for i in oos)}/{len(oos)}",
        "false_refusals": [i["id"] for i in in_scope if i["pipeline"]["outcome"] == "refused"],
        "empty_results_answered_no_data": f"{sum(i['pipeline']['outcome'] == 'no_data' for i in empty)}/{len(empty)}",
        "ambiguous_resolved": f"{sum(i['pipeline_stage'] == 'ok' for i in ambiguous)}/{len(ambiguous)}",
        "retrieval_matches_gold": f"{len(clean_ids)}/{len(items)}",
        "pipeline_failures": {i["id"]: i["pipeline_stage"] for i in items if i["pipeline_stage"] != "ok"},
    }
    return table, pipeline


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True, help="results suffix, e.g. baseline or after")
    parser.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    parser.add_argument("--styles", nargs="+", default=list(STYLES), choices=list(STYLES))
    parser.add_argument("--resume", action="store_true", help="keep earlier successful calls, redo the rest")
    parser.add_argument("--rescore", action="store_true", help="only recompute the scores of an existing run")
    parser.add_argument("--prompts", choices=["current", "baseline"], default="current",
                        help="baseline = the frozen first prompt (llm/prompts_baseline.py), for the 'before' of before/after")
    args = parser.parse_args()
    if args.prompts == "baseline":
        from llm import prompts_baseline
        prompts.PERSONA, prompts.TASK, prompts.FEW_SHOT = prompts_baseline.PERSONA, prompts_baseline.TASK, prompts_baseline.FEW_SHOT
        prompts.TIDY_NUMBERS = False
    OUT.mkdir(parents=True, exist_ok=True)
    answers_file = OUT / f"llm_answers_{args.tag}.csv"

    if not SNAPSHOT.exists():
        sys.exit("eval/qa_snapshot.json is missing: run python eval/make_qa_snapshot.py first")
    items = json.loads(SNAPSHOT.read_text())
    by_id = {i["id"]: i for i in items}
    version = prompt_version()

    if args.rescore:
        answers = pd.read_csv(answers_file, keep_default_na=False, na_values={"error": [""]})
    else:
        done = pd.DataFrame()
        if args.resume and answers_file.exists():
            done = pd.read_csv(answers_file, keep_default_na=False, na_values={"error": [""]})
            done = done[(done["error"].isna()) & (done["prompt_version"] == version)]
            done = done[[by_id.get(i, {}).get("pipeline", {}).get("outcome") == o for i, o in zip(done["id"], done["outcome"])]]
        done_keys = set(zip(done.get("id", []), done.get("model", []), done.get("style", [])))
        answerable = [i for i in items if i["pipeline"]["outcome"] == "answer"]
        jobs = {m: [(i, s) for i in answerable for s in args.styles if (i["id"], m, s) not in done_keys]
                for m in args.models}
        total = sum(len(j) for j in jobs.values())
        print(f"prompt {version}: {total} model calls ({len(answerable)} answerable items x "
              f"{len(args.models)} models x {len(args.styles)} styles, minus {len(done_keys)} kept)")
        with ThreadPoolExecutor(max_workers=len(args.models)) as pool:
            results = list(pool.map(lambda m: run_model(m, jobs[m], version), args.models))
        new = pd.DataFrame([r for rs in results for r in rs] + fixed_rows(items, args.models, args.styles, version))
        if len(done):
            new = new[~new.set_index(["id", "model", "style"]).index.isin(done.set_index(["id", "model", "style"]).index)]
        answers = pd.concat([done, new], ignore_index=True)
        answers = answers.drop(columns=[c for c in answers.columns if c not in new.columns])

    scored = add_scores(answers, by_id).sort_values(["model", "style", "id"])
    scored.to_csv(answers_file, index=False)
    table, pipeline = summarise(scored, items)
    table.to_csv(OUT / f"llm_summary_{args.tag}.csv", index=False)
    (OUT / f"llm_summary_{args.tag}.json").write_text(json.dumps(
        {"tag": args.tag, "prompt_version": version, "models": table.to_dict("records"), "pipeline": pipeline},
        indent=2, default=str))
    errors = scored[scored["stage"].fillna("ok") != "ok"].assign(stage_manual="")
    errors.to_csv(OUT / f"llm_errors_{args.tag}.csv", index=False)

    print("\n" + table.to_string(index=False))
    print("\npipeline:", json.dumps(pipeline, indent=1, default=str))
    print("\nstages per model and style:")
    answered = scored[scored["outcome"] == "answer"]
    print(pd.crosstab([answered["model"], answered["style"]], answered["stage"]).to_string())
    print(f"\nWrote {answers_file.relative_to(ROOT)} and the summary / errors files")


if __name__ == "__main__":
    main()
