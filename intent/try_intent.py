"""Check script for intent/: single questions and the follow-up conversations of the brief (Section 1b).

Run from the repository root:  python intent/try_intent.py [rules|embedding] [--graph]
With --graph, each in-domain turn is also run through retrieval.graph.run_template (needs .env).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intent.classifier import classify, update_cache  # noqa: E402

METHOD = next((a for a in sys.argv[1:] if a in ("rules", "embedding")), "rules")
RUN_GRAPH = "--graph" in sys.argv

CONVERSATIONS = [
    ["How many podiums did Leclerc get in 2022?", "And in 2020?", "What about Norris?",
     "What is the weather like in Monaco?", "2021?", "How many points did he score in 2019?"],
    ["Who won the 2019 German Grand Prix?", "And in 2018?", "What about at Monza?"],
    ["How reliable was Williams between 2014 and 2021?", "And Ferrari?", "What about 2010 to 2013?"],
    ["How many wins did Michael Schumacher have at Spa?", "And Schumacher in 2005?"],
    ["Schumacher wins in 2005", "Ralf", "How many wins did Hamilton have at Silverstone before 2020?", "Lewis"],
    ["Who finished ahead more often, Norris or Ricciardo at McLaren?", "Verstappen vs Hamilton in 2021"],
    ["Which driver gained the most places from the grid at Monza in 2021?", "How many poles did Verstappen get in 2023?",
     "And in 2022?"],
    ["What was the fastest pit stop at the 2023 Qatar Grand Prix?", "How many stops per race did Hamilton make in 2021?"],
    ["Who led the championship points in 2021?", "Which drivers changed teams between 2020 and 2021?", "Who led the championship?"],
    ["Predict Norris at the 2024 Miami Grand Prix", "Will Leclerc finish on the podium at Monaco 2024 if he starts on pole?"],
    ["Where is Monza and how many races were held there?", "What tyres did Hamilton use at Monza in 2021?",
     "What is the capital of France?", "Lewis Hamilton", "How many wins?"],
]


def show(entities: dict) -> dict:
    return {k: (v["name"] if isinstance(v, dict) and "name" in v else v) for k, v in entities.items()
            if v is not None and not k.startswith("_") and k not in ("intent", "template")}


for conversation in CONVERSATIONS:
    cache: dict = {}
    print("\n" + "=" * 100)
    for message in conversation:
        result = classify(message, cache, method=METHOD)
        cache = update_cache(cache, result)
        flags = " follow-up" if result["follow_up"] else ""
        print(f"\nUSER  {message}")
        print(f"  intent={result['intent']} ({result['method']}, {result['confidence']}){flags} template={result['template']}")
        print(f"  entities={show(result['entities'])}")
        if result["reason"]:
            print(f"  out of scope: {result['reason']}")
        if result["needs_clarification"]:
            print(f"  ASK: {result['clarification_question']}")
        elif result["params"] is not None:
            print(f"  params={ {k: v for k, v in result['params'].items() if v is not None and k != 'race'} }")
            if RUN_GRAPH and result["intent"] != "podium_prediction":
                from retrieval.graph import run_template
                rows = run_template(result["intent"], result["params"], result["template"])["rows"]
                print(f"  rows: {rows[:2] if rows else 'NO ROWS: the knowledge graph has no data for that question'}")
        print(f"  cache={show(cache)} | intent={cache.get('intent')} template={cache.get('template')}")
