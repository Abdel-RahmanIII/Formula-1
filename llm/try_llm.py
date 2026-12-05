"""Check script for llm/: question -> intent -> Cypher -> every model, plus the empty and failure paths.

Run from the repository root:  python llm/try_llm.py [--zero-shot]
Needs .env (Neo4j + GROQ_API_KEY) and, for the local model, a running Ollama.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import llm.client as client  # noqa: E402
from intent.classifier import classify, update_cache  # noqa: E402
from llm.answer import API_ERROR, NO_DATA, answer  # noqa: E402
from llm.turn_log import log_turn  # noqa: E402
from retrieval.graph import run_template  # noqa: E402

FEW_SHOT = "--zero-shot" not in sys.argv
QUESTIONS = [
    "How many podiums did Leclerc get in 2022?",
    "Who won the 2019 German Grand Prix?",
    "Who finished ahead more often, Norris or Ricciardo at McLaren?",
    "How reliable was Williams between 2014 and 2021?",
    "Which drivers changed teams between 2020 and 2021?",
]

for question in QUESTIONS:
    result = classify(question, {})
    cache = update_cache({}, result)
    retrieval = run_template(result["intent"], result["params"], result["template"])
    print(f"\n=== {question}  [{result['intent']} / {retrieval['template']}, {len(retrieval['rows'])} rows]")
    for model in client.MODELS:
        reply = answer(question, result["intent"], cache, retrieval, model, few_shot=FEW_SHOT)
        log_turn(question, result, cache, retrieval, reply)
        print(f"\n--- {model}: {reply['latency_s']}s, {reply['input_tokens']} in / {reply['output_tokens']} out"
              + (f" | {reply['error']} ({reply['debug'][:200]})" if reply["error"] else ""))
        print(reply["answer"])

# empty result: no model call
empty = run_template("driver_season_stats", {"driver_id": 844, "season": 1990})
reply = answer("Leclerc in 1990?", "driver_season_stats", {}, empty, "gpt-oss-120b")
assert reply["answer"] == NO_DATA and not reply["prompt"] and reply["error"] is None
print("\nOK empty result -> no model called:", reply["answer"])

# failed call: the UI message plus a direct reading of the rows
real_url = client.PROVIDERS["groq"]["url"]
client.PROVIDERS["groq"]["url"] = "http://127.0.0.1:9/unreachable"
reply = answer("Podiums?", "driver_season_stats", {}, run_template("driver_season_stats", {"driver_id": 844, "season": 2022}), "gpt-oss-120b")
client.PROVIDERS["groq"]["url"] = real_url
assert reply["error"] == API_ERROR and "podiums: 11" in reply["answer"]
print("OK failed call ->", reply["error"], "\n" + reply["answer"])
