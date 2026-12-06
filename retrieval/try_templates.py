"""Run every template on example questions and print the rows.

Run from the repository root:  python retrieval/try_templates.py
Names are resolved to ids through the lookup queries, so no ids are hard-coded.
A template that prints "NO ROWS" needs checking (property type or name mismatch).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from retrieval.graph import run_lookup, run_template  # noqa: E402

drivers = run_lookup("drivers")
constructors = run_lookup("constructors")
circuits = run_lookup("circuits")


def driver(surname, forename=None):
    hits = [d for d in drivers if d["surname"] == surname and (forename is None or d["forename"] == forename)]
    assert len(hits) == 1, f"{surname}: {len(hits)} matches {[h['forename'] for h in hits]}"
    return hits[0]["id"]


def constructor(name):
    return next(c["id"] for c in constructors if c["name"] == name)


def circuit(name_part):
    return next(c["id"] for c in circuits if name_part.lower() in c["name"].lower())


CASES = [
    ("How many podiums did Leclerc get in 2022?", "driver_season_stats",
     {"driver_id": driver("Leclerc", "Charles"), "season": 2022}),
    ("How many wins did Hamilton have at Silverstone before 2020?", "driver_circuit_record",
     {"driver_id": driver("Hamilton", "Lewis"), "circuit_id": circuit("Silverstone"), "end_year": 2019}),
    ("How reliable was Williams between 2014 and 2021?", "constructor_performance",
     {"constructor_id": constructor("Williams"), "start_year": 2014, "end_year": 2021}),
    ("Who finished ahead more often, Norris or Ricciardo at McLaren?", "head_to_head",
     {"driver_a": driver("Norris", "Lando"), "driver_b": driver("Ricciardo", "Daniel"), "constructor_id": constructor("McLaren")}),
    ("Who won the 2019 German Grand Prix?", "race_circuit_facts",
     {"race_name": "German Grand Prix", "year": 2019}),
    ("Where is Monza and how many races were held there?", "race_circuit_facts",
     {"circuit_id": circuit("Monza")}),
    ("Which driver gained the most places from the grid at Monza in 2021?", "qualifying_grid",
     {"circuit_id": circuit("Monza"), "year": 2021}),
    ("How many poles did Verstappen get in 2023?", "qualifying_grid",
     {"driver_id": driver("Verstappen", "Max"), "start_year": 2023, "end_year": 2023}),
    ("What was the fastest pit stop at the 2023 Qatar Grand Prix?", "pit_stops",
     {"race_name": "Qatar Grand Prix", "year": 2023}),
    ("Who led the championship points in 2021?", "season_history", {"season": 2021}),
    ("Which drivers changed teams between 2020 and 2021?", "season_history",
     {"start_year": 2020, "end_year": 2021}),
    # variants and parameter combinations not covered above
    ("Verstappen or Hamilton, who finished ahead more often in 2021? (not teammates)", "head_to_head",
     {"driver_a": driver("Verstappen", "Max"), "driver_b": driver("Hamilton", "Lewis"), "start_year": 2021, "end_year": 2021}),
    ("Who was on the podium at Monza in 2020? (race by circuit)", "race_circuit_facts",
     {"circuit_id": circuit("Monza"), "year": 2020}),
    ("How many stops per race did Hamilton make in 2021?", "pit_stops",
     {"driver_id": driver("Hamilton", "Lewis"), "year": 2021}),
    ("Empty result check: Leclerc in 1990", "driver_season_stats",
     {"driver_id": driver("Leclerc", "Charles"), "season": 1990}),
    ("Empty result check: pit stops at the 1990 Italian Grand Prix (before 2011)", "pit_stops",
     {"race_name": "Italian Grand Prix", "year": 1990}),
    ("Missing-slot check: points leaders without a season", "season_history", {}),
    ("How many career podiums does Lewis Hamilton have?", "driver_season_stats",
     {"driver_id": driver("Hamilton", "Lewis")}, "driver_career_stats"),
    ("How many wins did Alonso have before 2010?", "driver_season_stats",
     {"driver_id": driver("Alonso", "Fernando"), "start_year": 1950, "end_year": 2009}, "driver_career_stats"),
    ("Which drivers raced in the 2021 season?", "season_history", {"season": 2021}, "season_drivers"),
    ("Who drove for McLaren in 2020?", "season_history", {"season": 2020, "constructor_id": constructor("McLaren")},
     "season_drivers"),
    ("How many races did Hamilton not finish in 2021?", "retirements",
     {"driver_id": driver("Hamilton", "Lewis"), "start_year": 2021, "end_year": 2021}, "driver_finish_record"),
    ("Who retired from the 2021 British Grand Prix?", "retirements",
     {"race_name": "British Grand Prix", "year": 2021}, "race_retirements"),
]

for question, intent, params, *template in CASES:
    result = run_template(intent, params, template[0] if template else None)
    print(f"\n=== {question}\n    intent={intent} template={result['template']} graph={result['is_graph']}")
    if result["missing"]:
        print("    MISSING:", result["missing"])
    elif not result["rows"]:
        print("    NO ROWS")
    for row in result["rows"]:
        print("   ", row)
    if result["is_graph"]:
        print(f"    subgraph: {len(result['nodes'])} nodes, {len(result['edges'])} edges, e.g. {result['edges'][0]['statement']}")
