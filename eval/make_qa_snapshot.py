"""Freeze the question-answering test set (Section 6, "Test sets"): pipeline output and gold rows for every item.

Run from the repository root (needs .env with the Neo4j credentials):  python eval/make_qa_snapshot.py
Writes eval/qa_snapshot.json. Every model and prompt style is then scored on exactly these rows, and the
LLM evaluation (eval/eval_llm.py) runs without the graph.

For each item of eval/qa_set.csv:
  * pipeline: the turns go through intent.classifier.classify / update_cache like in the chat, and the last
    turn's template is run with retrieval.graph.run_template. The outcome is one of
    answer (rows found), no_data (no rows), refused (out of scope), clarify (still asking), rephrase, prediction.
  * gold: the correct template run with the gold parameters of the CSV (names resolved to ids here). The brief
    asks for gold facts taken from the correct template at evaluation time, not hand-written numbers.
  * stage: where the pipeline went wrong before any language model: intent (wrong intent or template, or an
    unexpected refusal / clarification), entity (right template, different parameters, so different rows) or
    query (right template and the same parameters as the gold run, yet different rows). "ok" otherwise.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from intent.classifier import classify, update_cache  # noqa: E402
from intent.entities import fold  # noqa: E402
from llm.answer import NO_DATA, refusal  # noqa: E402
from retrieval.graph import run_template  # noqa: E402
from retrieval.templates import TEMPLATES  # noqa: E402

QA_SET = ROOT / "eval" / "qa_set.csv"
SNAPSHOT = ROOT / "eval" / "qa_snapshot.json"
TURN_SEPARATOR = " || "


def load_items() -> pd.DataFrame:
    items = pd.read_csv(QA_SET, dtype={"template": str, "gold_params": str, "ask": str}, keep_default_na=False)
    assert len(items) >= 30 and items["id"].is_unique
    for category in ("ambiguous", "follow_up", "out_of_scope", "empty"):
        assert (items["category"] == category).any(), f"the brief asks for {category} items"
    return items


def _lookups() -> dict:
    return json.loads((ROOT / "state" / "lookups.json").read_text())


def resolve(params: dict) -> dict:
    """Gold parameters written with names ("Charles Leclerc", "Monza") -> the ids the templates take."""
    lookups = _lookups()
    tables = {
        "driver": [(r["id"], f"{r['forename']} {r['surname']}") for r in lookups["drivers"]],
        "constructor": [(r["id"], r["name"]) for r in lookups["constructors"]],
        "circuit": [(r["id"], r["name"]) for r in lookups["circuits"]]
                   + [(r["id"], r["location"]) for r in lookups["circuits"]],
    }
    slot_kind = {"driver_id": "driver", "driver_a": "driver", "driver_b": "driver",
                 "constructor_id": "constructor", "circuit_id": "circuit"}
    resolved = {}
    for key, value in params.items():
        if key in slot_kind and isinstance(value, str):
            wanted = fold(value)
            exact = {i for i, name in tables[slot_kind[key]] if fold(name) == wanted}
            partial = {i for i, name in tables[slot_kind[key]] if wanted in fold(name)}
            matches = exact or partial
            assert len(matches) == 1, f"gold {key}={value!r} matches {sorted(matches)}"
            value = matches.pop()
        resolved[key] = value
    return resolved


def readable(entities: dict) -> dict:
    return {k: (v["name"] if isinstance(v, dict) and "name" in v else v) for k, v in entities.items()
            if v is not None and not k.startswith("_") and k not in ("intent", "template")}


def slim(retrieval: dict) -> dict:
    """The retrieval fields the LLM and the scorer use (nodes and edges are only for the UI drawing)."""
    return {key: retrieval.get(key) for key in ("template", "cypher", "params", "rows", "scope", "missing")} | {
        "is_graph": retrieval.get("is_graph", False), "n_nodes": len(retrieval.get("nodes", [])),
        "n_edges": len(retrieval.get("edges", []))}


def run_pipeline(turns: list) -> dict:
    cache: dict = {}
    for turn in turns:
        result = classify(turn, cache)
        cache = update_cache(cache, result)
    out = {"intent": result["intent"], "template": result["template"], "method": result["method"],
           "follow_up": result["follow_up"], "entities": readable(result["entities"]), "params": result["params"],
           "reason": result["reason"], "clarification_question": result["clarification_question"],
           "cache": cache, "retrieval": None, "fixed_answer": None}
    if result["intent"] == "out_of_scope":
        out.update(outcome="refused", fixed_answer=refusal(result["reason"]))
    elif result["needs_clarification"]:
        out.update(outcome="clarify", fixed_answer=result["clarification_question"])
    elif result["intent"] is None:
        out.update(outcome="rephrase")
    elif result["intent"] == "podium_prediction":
        out.update(outcome="prediction")
    else:
        retrieval = slim(run_template(result["intent"], result["params"], result["template"]))
        out["retrieval"] = retrieval
        if retrieval["rows"]:
            out["outcome"] = "answer"
        else:
            out.update(outcome="no_data", fixed_answer=NO_DATA)
    return out


def same_rows(a: list, b: list) -> bool:
    dump = lambda rows: json.dumps(rows, sort_keys=True, ensure_ascii=False, default=str)  # noqa: E731
    return dump(a) == dump(b)


def pipeline_stage(item: dict, pipeline: dict, gold: dict | None) -> str:
    if item["intent"] == "out_of_scope":
        return "ok" if pipeline["outcome"] == "refused" else "intent"
    if pipeline["outcome"] in ("refused", "rephrase", "prediction", "clarify") or pipeline["intent"] != item["intent"]:
        return "intent"
    if pipeline["retrieval"]["template"] != item["template"]:
        return "intent"
    if same_rows(pipeline["retrieval"]["rows"], gold["rows"]):
        return "ok"
    # different rows: a different parameter set means the wrong entity or year was extracted; the same parameters
    # with different rows means the template itself returned the wrong thing (the brief's "query" stage)
    return "query" if pipeline["retrieval"]["params"] == gold["params"] else "entity"


def main() -> None:
    items = load_items()
    snapshot = []
    for row in items.to_dict("records"):
        turns = row["turns"].split(TURN_SEPARATOR)
        gold = None
        if row["intent"] in TEMPLATES:
            params = resolve(json.loads(row["gold_params"]))
            gold = slim(run_template(row["intent"], params, row["template"]))
            assert gold["template"] == row["template"], f"item {row['id']}: gold ran {gold['template']}, expected {row['template']}"
            assert bool(gold["rows"]) == (row["category"] != "empty"), f"item {row['id']}: gold has {len(gold['rows'])} rows"
        pipeline = run_pipeline(turns)
        stage = pipeline_stage(row, pipeline, gold)
        snapshot.append({"id": row["id"], "category": row["category"], "turns": turns, "question": turns[-1],
                         "intent": row["intent"], "template": row["template"] or None, "ask": row["ask"],
                         "rate": int(row["rate"]), "gold": gold, "pipeline": pipeline, "pipeline_stage": stage})
        rows = len(pipeline["retrieval"]["rows"]) if pipeline["retrieval"] else "-"
        print(f"{row['id']:>3} {row['category']:<12} {pipeline['outcome']:<9} {stage:<6} "
              f"{str(pipeline['intent']):<24} {str(pipeline['template']):<25} rows={rows:<3} | {' || '.join(turns)}")

    SNAPSHOT.write_text(json.dumps(snapshot, indent=1, ensure_ascii=False, default=str))
    stages = pd.Series([s["pipeline_stage"] for s in snapshot]).value_counts().to_dict()
    print(f"\n{len(snapshot)} items, pipeline stages: {stages}\nWrote {SNAPSHOT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
