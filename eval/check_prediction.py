"""Test the prediction path end to end (Sections 4 and 5): data, model, graph facts, explanation, and the view itself.

Run from the repository root (needs .env for Neo4j; Groq only without --no-llm):

    python eval/check_prediction.py              # everything, one real explanation call per UI case (about 6 calls)
    python eval/check_prediction.py --no-llm     # explanation replaced by its fallback wording: no model calls
    python eval/check_prediction.py --model qwen2.5-3b-local    # which model writes the explanations
    python eval/check_prediction.py --only ui    # one part: data, validation, facts, explain, ui

Parts
  data        the exported feature table is the notebook's (saved model reproduces the stored test metrics), the
              pre-fill equals the stored row, the "driver not entered" path matches the notebook on random rows,
              every stored value lies inside the form's valid range, SHAP adds up to the model's raw score
  validation  the form's rules: required, out of range, not a number, not whole, optional empty -> missing (NaN)
  facts       every pre-race Cypher template is restricted to earlier races, and the restriction works: the scored
              race is excluded on its own date and included the day after; the graph agrees with the feature table
  explain     the context holds the top contributions and the zero-weight list; the metrics catch what they should
              (a missing top feature, a causal word, an invented number, a zero-weight feature)
  ui          the real Streamlit app (AppTest): chat pre-fill, Predict, actual finish, plot, explanation, facts,
              refusals, a grid edit, manual mode, the start-from-data picker

Exit code 0 = every check passed; a summary per part is printed at the end.
"""
import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

results: list = []
PART = ["setup"]
TIMEOUT = 180

# Known cases (ids from the Ergast tables the graph and the notebook share)
HAMILTON, VERSTAPPEN = 1, 830
SPA_2023, INTERLAGOS_2024 = 1110, 1141


def check(label: str, ok, detail="") -> bool:
    results.append((PART[0], label, bool(ok), "" if ok else str(detail)))
    print(("  OK   " if ok else "  FAIL ") + label + ("" if ok else f"   [{str(detail)[:200]}]"))
    return bool(ok)


def part(name: str) -> None:
    PART[0] = name
    print(f"\n== {name}")


# ---- data and model ------------------------------------------------------------------------------------------------
def check_data() -> None:
    import joblib
    from sklearn.metrics import average_precision_score, roc_auc_score

    from prediction.feature_spec import FEATURE_SPEC
    from prediction.features import _constructor_form, _driver_form, feature_table, prefill
    from prediction.predictor import get_predictor

    part("data: feature table, pre-fill, model")
    table = feature_table()
    predictor = get_predictor()
    features = predictor.features
    check(f"feature table loaded ({len(table):,} rows, {table['year'].min()}-{table['year'].max()})",
          len(table) > 20000 and set(features) <= set(table.columns), list(table.columns)[:5])

    model = joblib.load(ROOT / "artifacts" / "podium_model.joblib")
    test = table[table["year"] >= 2022]
    score = model.predict_proba(test[features].astype(float))[:, 1]
    pr, roc = average_precision_score(test["podium"], score), roc_auc_score(test["podium"], score)
    saved = predictor.meta["metrics"]
    check(f"saved model on the exported test rows reproduces Milestone 1 (PR-AUC {pr:.4f}, ROC-AUC {roc:.4f})",
          abs(pr - saved["PR-AUC"]) < 1e-6 and abs(roc - saved["ROC-AUC"]) < 1e-6, (saved["PR-AUC"], saved["ROC-AUC"]))

    info = prefill(HAMILTON, SPA_2023)
    row = table[(table["raceId"] == SPA_2023) & (table["driverId"] == HAMILTON)].iloc[0]
    same = all((math.isnan(row[f]) and f not in info["values"]) or abs(info["values"].get(f, np.nan) - row[f]) < 1e-9
               for f in features)
    check("pre-fill (no grid given) equals the stored row of that driver in that race", same,
          {f: (info["values"].get(f), row[f]) for f in features if f in info["values"] and abs(info["values"][f] - row[f]) > 1e-9})
    check("actual finish looked up (Hamilton, Spa 2023: P4, no podium)",
          info["actual"] == {"position": 4, "position_order": 4, "podium": 0}, info["actual"])

    with_grid = prefill(HAMILTON, SPA_2023, grid=1)
    check("a grid from the chat replaces the stored one and its derived features follow (P1: front row, gap -7)",
          with_grid["values"]["grid"] == 1 and with_grid["values"]["front_row"] == 1
          and with_grid["values"]["teammate_grid_diff"] == -7 and with_grid["source"]["grid"] == "chat",
          {k: with_grid["values"].get(k) for k in ("grid", "front_row", "teammate_grid_diff")})
    pit = prefill(HAMILTON, SPA_2023, grid=0)
    check("grid 0 = pit-lane start: pit_start 1, slot behind the last car",
          pit["values"]["pit_start"] == 1 and pit["values"]["grid"] >= 20, {k: pit["values"].get(k) for k in ("grid", "pit_start")})

    rng = np.random.default_rng(7)
    compared, bad = 0, []
    for i in rng.choice(len(table), 100, replace=False):
        r = table.iloc[i]
        history = table[table["date"] < r["date"]]
        got = {**_driver_form(history, r["driverId"], r["circuitId"]), **_constructor_form(history, r["constructorId"])}
        for name, value in got.items():
            compared += 1
            if pd.isna(r[name]) or abs(r[name] - value) > 1e-9:
                bad.append((int(r["raceId"]), int(r["driverId"]), name))
    check(f"driver-not-entered path recomputes the notebook's form features ({compared} values on 100 random rows)",
          not bad, bad[:3])

    outside = []
    for spec in FEATURE_SPEC:
        column = table[spec["name"]].dropna()
        if (column < spec["min"]).any() or (column > spec["max"]).any():
            outside.append(spec["name"])
    check("every stored value lies inside the form's valid range (no real race is refused)", not outside, outside)

    result = predictor.predict(info["values"])
    raw = result.base_value + sum(result.shap_values.values())
    check("SHAP adds up: base + contributions = the model's raw score", abs(1 / (1 + math.exp(-raw)) - result.score) < 1e-6,
          (raw, result.score))
    check("SHAP base value is Milestone 1's", abs(result.base_value - predictor.explainer_config["shap"]["base_value"]) < 1e-6,
          result.base_value)
    check("class decided on the raw score with the Milestone 1 threshold",
          result.label == int(result.score >= predictor.meta["threshold"]), (result.score, result.label))


# ---- form validation -------------------------------------------------------------------------------------------
def check_validation() -> None:
    from prediction.feature_spec import defaults, derive, validate

    part("validation: the form's rules")
    base = defaults()
    clean, errors = validate(derive(base))
    check("the defaults are valid", not errors, errors)
    cases = [("grid", 40, "between 1 and 34"), ("grid", "", "is required"), ("grid", "abc", "must be a number"),
             ("grid", 2.5, "whole number"), ("driver_rolling_podium_rate_5", 1.5, "between 0.0 and 1.0"),
             ("round", 0, "between 1 and 24")]
    for name, value, expected in cases:
        _, errors = validate(derive({**base, name: value}))
        check(f"{name} = {value!r} refused ({expected})", any(expected in e for e in errors), errors)
    clean, errors = validate(derive({**base, "gap_to_pole": ""}))
    check("an optional field left empty is passed as missing (NaN), not refused",
          not errors and math.isnan(clean["gap_to_pole"]), (errors, clean.get("gap_to_pole")))
    clean, _ = validate(derive({**base, "grid": 2, "quali_position": ""}))
    check("derived fields follow their inputs (grid 2 -> front row; no qualifying -> flag 1)",
          clean["front_row"] == 1 and clean["missing_quali_flag"] == 1, (clean["front_row"], clean["missing_quali_flag"]))


# ---- pre-race graph facts --------------------------------------------------------------------------------------
def check_facts() -> None:
    from prediction.features import feature_table, races
    from retrieval.graph import run_prediction_facts
    from retrieval.templates import PREDICTION_FACTS

    part("facts: pre-race Cypher, restricted to earlier races")
    check("every fact template filters on ra.date < $before_date",
          all("toString(ra.date) < $before_date" in spec["cypher"] for spec in PREDICTION_FACTS.values()),
          [n for n, s in PREDICTION_FACTS.items() if "< $before_date" not in s["cypher"]])
    check("user values only as $parameters (no string building in the templates)",
          all("+ $" not in spec["cypher"] and "{" + "driver" not in spec["cypher"].replace("{driverId: $", "")
              for spec in PREDICTION_FACTS.values()), "")

    race = races()[SPA_2023]
    params = {"driver_id": VERSTAPPEN, "constructor_id": 9, "circuit_id": race["circuit_id"], "season": race["year"]}
    on_the_day = {f["name"]: f for f in run_prediction_facts({**params, "before_date": race["date"]})}
    day_after = {f["name"]: f for f in run_prediction_facts({**params, "before_date": "2023-07-31"})}
    check("all 3 fact queries return rows", len(on_the_day) == 3 and all(f["rows"] for f in on_the_day.values()),
          {n: (f.get("error"), len(f["rows"])) for n, f in on_the_day.items()})
    wins_before = on_the_day["driver_at_circuit_before"]["rows"][0]["wins"]
    wins_after = day_after["driver_at_circuit_before"]["rows"][0]["wins"]
    check(f"the scored race is excluded: Verstappen's Spa wins {wins_before} before 30 Jul 2023, {wins_after} a day later",
          wins_after == wins_before + 1, (wins_before, wins_after))
    season_before = on_the_day["driver_season_before"]["rows"][0]["races_so_far"]
    check("season so far counts only the 11 rounds before Spa (round 12)", season_before == 11, season_before)

    table = feature_table()
    earlier = table[(table["driverId"] == VERSTAPPEN) & (table["circuitId"] == race["circuit_id"])
                    & (table["date"] < pd.Timestamp(race["date"]))]
    graph_podiums = on_the_day["driver_at_circuit_before"]["rows"][0]["podiums"]
    check(f"graph and feature table agree on Verstappen's earlier Spa podiums ({graph_podiums})",
          graph_podiums == int(earlier["podium"].sum()), (graph_podiums, int(earlier["podium"].sum())))


# ---- explanation context and metrics ----------------------------------------------------------------------------
def check_explain() -> None:
    from prediction.explain import build_context, fallback_text, label, score_explanation
    from prediction.features import prefill, races
    from prediction.predictor import get_predictor
    from retrieval.graph import run_prediction_facts

    part("explain: context and metrics")
    predictor = get_predictor()
    info = prefill(HAMILTON, SPA_2023, grid=3)
    result = predictor.predict(info["values"])
    race = races()[SPA_2023]
    facts = run_prediction_facts({"driver_id": HAMILTON, "constructor_id": info["constructor_id"],
                                  "circuit_id": race["circuit_id"], "season": race["year"], "before_date": race["date"]})
    ctx = build_context(result, info, facts, predictor)
    text = ctx["text"]
    check("context: probability, class, every feature value, top up/down, global importance, zero-weight list, facts",
          f"{result.probability:.0%}" in text and result.label_text in text and all(f"\"{label(f)}\" =" in text
          for f in predictor.features) and "Pushed up" in text and "Zero weight" in text and "graph facts" in text, "")
    check("strongest contribution pushes the right way (grid P3 pushes up)", ctx["top_up"][:1] == ["grid"], ctx["top_up"])
    signs = all((ctx["effects"][f] > 0) == (result.shap_values[f] > 0) for f in ctx["top_up"] + ctx["top_down"])
    check("percentage-point effects have the sign of their contributions", signs, ctx["effects"])
    check("the 4 zero-weight features are listed as never-a-reason",
          set(ctx["zero_weight"]) == {"pit_start", "missing_quali_flag", "is_home_race", "circuit_historical_podium_rate"},
          ctx["zero_weight"])

    good = fallback_text(ctx)
    scores = score_explanation(good, ctx)
    check("fallback wording: fidelity 100%, no unsupported numbers, no causal words",
          scores["fidelity_recall"] == 1 and scores["fidelity_precision"] == 1 and not scores["unsupported_numbers"]
          and not scores["causal_words"], scores)
    first = ctx["top_up"][0]
    partial = f"The model counts \"{label(first)}\" in favour."
    check("a missing top feature lowers fidelity recall",
          score_explanation(partial, ctx)["fidelity_recall"] < 1, score_explanation(partial, ctx))
    check("causal wording is flagged", score_explanation("Starting third leads to a podium.", ctx)["causal_words"], "")
    check("an invented number is flagged", 77.0 in score_explanation("He has 77 career wins.", ctx)["unsupported_numbers"], "")
    tricky = f"The model counts \u201c{label(first)}\u201d in favour.".replace(" ", "\u202f").replace("-", "\u2011")
    check("a label written with curly quotes, narrow no-break spaces or non-breaking hyphens is still found",
          first in score_explanation(tricky, ctx)["named"], score_explanation(tricky, ctx)["named"])
    check("saying the model ignores a zero-weight feature is not citing it",
          not score_explanation("The model does not consider \"Home race\" at all.", ctx)["zero_weight_cited"],
          score_explanation("The model does not consider \"Home race\" at all.", ctx))
    check("a zero-weight feature named is flagged",
          score_explanation("The model counts \"Home race\" in favour.", ctx)["zero_weight_cited"] == ["is_home_race"], "")


# ---- the view ---------------------------------------------------------------------------------------------------
def check_ui(use_llm: bool, model: str, pause: float) -> None:
    from streamlit.testing.v1 import AppTest

    import app.prediction_view as prediction_view
    from llm.client import MODELS
    from prediction.explain import fallback_text, score_explanation

    part(f"ui: the prediction view ({'real model ' + model if use_llm else 'no model calls'})")
    if not use_llm:                       # the app module is cached, so patching it here reaches the app
        prediction_view.explain = lambda context, m: {
            "text": fallback_text(context), "model": m, "model_id": MODELS[m]["id"], "error": None,
            "latency_s": 0.0, "input_tokens": 0, "output_tokens": 0}

    def session():
        at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=TIMEOUT).run()
        at.session_state["model_a"] = model
        return at

    def fields(at):
        return {w.label.split(" (")[0].split(" ·")[0].replace(":gray[", ""): w for w in at.text_input}

    def metric(at, name):
        return next((m for m in at.metric if m.label == name), None)

    def predict(at):
        next(b for b in at.button if b.label == "Predict").click().run(timeout=TIMEOUT)
        if use_llm:
            time.sleep(pause)

    def explanation_ok(at, case):
        pred = at.session_state["prediction"] if "prediction" in at.session_state else None
        reply = pred["explanations"].get(model) if pred else None
        if not check(f"{case}: explanation by {MODELS[model]['id']} shown", reply is not None and not reply["error"]
                     and reply["model_id"] in " ".join(str(h.proto) for h in at.get("html")), reply and reply.get("detail")):
            return
        s = score_explanation(reply["text"], pred["context"])
        check(f"{case}: names every strongest contribution (fidelity recall {s['fidelity_recall']:.0%})",
              s["fidelity_recall"] == 1, s["named"])
        check(f"{case}: no causal wording, no zero-weight feature, no invented number",
              not s["causal_words"] and not s["zero_weight_cited"] and not s["unsupported_numbers"],
              {k: s[k] for k in ("causal_words", "zero_weight_cited", "unsupported_numbers")})

    # 1-4: from the chat
    at = session()
    at.chat_input[0].set_value("Will Lewis Hamilton finish on the podium at the 2023 Belgian Grand Prix "
                               "starting from P3?").run(timeout=TIMEOUT)
    check("chat question routes to the predictor", at.session_state["view"] == "Predictor" and not at.exception,
          at.exception or at.session_state["view"])
    f = fields(at)
    check("grid pre-filled from the message (3, 'from chat')", f["Starting grid position"].value == "3"
          and "from chat" in f["Starting grid position"].label, f["Starting grid position"].label)
    check("teammate gap follows the chat's grid (-5, 'from grid')", f["Grid gap to teammate"].value == "-5"
          and "from grid" in f["Grid gap to teammate"].label, f["Grid gap to teammate"].value)
    gray = [w.label for w in at.text_input if w.label.startswith(":gray[")]
    check("every other field filled from the race data (none left gray)", not gray, gray)
    strip = " ".join(str(h.proto) for h in at.get("html"))
    check("'From chat' strip shows driver, race, grid and team", all(t in strip for t in
          ("Lewis Hamilton", "2023 Belgian Grand Prix", "P3", "Mercedes")), "")
    predict(at)
    check("no exception after Predict", not at.exception, at.exception)
    p3 = metric(at, "Podium probability")
    check("probability and class shown (Podium)", p3 is not None and metric(at, "Prediction").value == "Podium",
          [(m.label, m.value) for m in at.metric])
    check("actual finish P4 (no podium)", metric(at, "Actual finish").value == "P4", metric(at, "Actual finish").value)
    check("SHAP plot drawn", len(at.get("image")) > 0, "no image")
    pred = at.session_state["prediction"]
    check("3 pre-race fact queries, dated before 2023-07-30", pred["before_date"] == "2023-07-30"
          and len(pred["facts"]) == 3 and all(fact["rows"] for fact in pred["facts"]), [f["name"] for f in pred["facts"]])
    explanation_ok(at, "Hamilton P3")

    # 5-7: refusals and an edit
    f = fields(at)
    f["Starting grid position"].input("40")
    predict(at)
    errors = " ".join(str(e.value) for e in at.error)
    check("grid 40 refused with the valid range, no probability", "between 1 and 34" in errors
          and metric(at, "Podium probability") is None, errors[:100])
    fields(at)["Starting grid position"].input("")
    predict(at)
    check("empty grid refused as required", "is required" in " ".join(str(e.value) for e in at.error), "")
    fields(at)["Starting grid position"].input("10")
    predict(at)
    p10 = metric(at, "Podium probability")
    gap = at.session_state["prediction"]["result"].features["teammate_grid_diff"] if p10 else None
    check(f"grid 3 -> 10 lowers the probability ({p3.value} -> {p10.value if p10 else '—'})",
          p10 is not None and int(p10.value.rstrip("%")) < int(p3.value.rstrip("%")), p10 and p10.value)
    check("teammate gap recomputed for the edited grid (10 - 8 = 2)", gap == 2, gap)

    # 8-9: a predicted podium and a predicted non-podium
    for question, case, label_expected, actual in [
            ("Predict Max Verstappen at the 2023 Belgian Grand Prix", "Verstappen Spa 2023", "Podium", "P1"),
            ("Predict Max Verstappen at the 2024 São Paulo Grand Prix", "Verstappen Interlagos 2024", "Not podium", "P1")]:
        at = session()
        at.chat_input[0].set_value(question).run(timeout=TIMEOUT)
        predict(at)
        shown = metric(at, "Prediction")
        check(f"{case}: predicted {label_expected}, actual {actual}", shown is not None and shown.value == label_expected
              and metric(at, "Actual finish").value == actual,
              shown and (shown.value, metric(at, "Actual finish").value))
        explanation_ok(at, case)

    # bug fixes, 8 Dec: "can X win ... starting from P5" is a prediction; a driver outside his career is refused
    at = session()
    at.chat_input[0].set_value("Can Charles Leclerc win the 2024 Monaco Grand Prix starting from P5?").run(timeout=TIMEOUT)
    turn = at.session_state["turns"][-1]
    request = at.session_state["prefill_request"] or {}
    check("'Can Leclerc win ... starting from P5?' opens the predictor with grid 5",
          turn["kind"] == "prediction" and at.session_state["view"] == "Predictor" and request.get("grid") == 5
          and request.get("race_id") == 1128, (turn["kind"], request))
    check("... and says the model scores a podium, not a win", "podium (top three), not a win" in turn["text"],
          turn["text"][:120])
    at = session()
    at.chat_input[0].set_value("Will Ayrton Senna finish on the podium at the 2023 Monaco Grand Prix?").run(timeout=TIMEOUT)
    turn = at.session_state["turns"][-1]
    check("Senna at the 2023 Monaco GP is refused (raced 1984-1994), the view stays on the chat",
          turn["kind"] == "prediction_refused" and "from 1984 to 1994" in turn["text"]
          and at.session_state["view"] == "Chat" and not at.session_state["prefill_request"], (turn["kind"], turn["text"][:90]))
    at = session()
    at.chat_input[0].set_value("How many wins did Schumacher get in 2004?").run(timeout=TIMEOUT)
    at.chat_input[0].set_value("Will Lewis Hamilton finish on the podium at the 2023 Belgian Grand Prix starting "
                               "from P3?").run(timeout=TIMEOUT)
    check("a prediction asked while 'Michael or Ralf?' is open is a new question, not the answer",
          at.session_state["turns"][-1]["kind"] == "prediction" and at.session_state["view"] == "Predictor",
          at.session_state["turns"][-1]["kind"])
    at = session()
    at.chat_input[0].set_value("Predict Lewis Hamilton at the 2007 Australian Grand Prix").run(timeout=TIMEOUT)
    check("a race inside the career (Hamilton 2007, his debut) is still predicted",
          at.session_state["turns"][-1]["kind"] == "prediction" and at.session_state["view"] == "Predictor",
          at.session_state["turns"][-1]["kind"])

    # 10: manual entry
    at = session()
    next(b for b in at.button if b.label == "Podium Predictor").click().run(timeout=TIMEOUT)
    labels = [w.label for w in at.text_input]
    check("manual mode: every field starts at a gray default", labels and all(x.startswith(":gray[") for x in labels),
          labels[:2])
    predict(at)
    check("manual mode: prediction with defaults, actual finish unknown",
          metric(at, "Actual finish") is not None and metric(at, "Actual finish").value == "unknown" and not at.exception,
          at.exception)

    # 11: start from a race in the data
    at = session()
    next(b for b in at.button if b.label == "Podium Predictor").click().run(timeout=TIMEOUT)
    at.selectbox(key="pick_year").set_value(2024).run(timeout=TIMEOUT)
    race = at.selectbox(key="pick_race")
    race.select_index(next(i for i, r in enumerate(race.options) if "Monaco" in str(r))).run(timeout=TIMEOUT)
    driver = at.selectbox(key="pick_driver")
    driver.select_index(next(i for i, o in enumerate(driver.options) if "Leclerc" in str(o))).run(timeout=TIMEOUT)
    next(b for b in at.button if b.label == "Load").click().run(timeout=TIMEOUT)
    request = at.session_state["prefill_request"]
    check("picker loads Leclerc, 2024 Monaco GP", request and request["driver_id"] == 844 and request["race_id"] == 1128,
          request)
    grid = fields(at).get("Starting grid position")
    check("form refilled from that row (grid 1, 'from data')", grid is not None and grid.value == "1"
          and "from data" in grid.label, grid and (grid.value, grid.label))
    predict(at)
    check("Leclerc Monaco 2024: predicted Podium, actual P1", metric(at, "Prediction").value == "Podium"
          and metric(at, "Actual finish").value == "P1", [(m.label, m.value) for m in at.metric])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-llm", action="store_true", help="no model calls: the explanation is the fallback wording")
    parser.add_argument("--model", default="gpt-oss-120b", help="model that writes the explanations in the ui part")
    parser.add_argument("--pause", type=float, default=4.0, help="seconds after each real model call (Groq free tier)")
    parser.add_argument("--only", choices=["data", "validation", "facts", "explain", "ui"])
    args = parser.parse_args()

    parts = {"data": check_data, "validation": check_validation, "facts": check_facts, "explain": check_explain,
             "ui": lambda: check_ui(not args.no_llm, args.model, args.pause)}
    for name, run in parts.items():
        if args.only and name != args.only:
            continue
        try:
            run()
        except Exception as error:   # noqa: BLE001 - one broken part must not hide the others
            check(f"{name}: ran to the end", False, f"{type(error).__name__}: {error}")

    print("\n" + "=" * 70)
    for name in dict.fromkeys(p for p, *_ in results):
        rows = [r for r in results if r[0] == name]
        print(f"{name:<55} {sum(r[2] for r in rows):>3}/{len(rows):<3} {'OK' if all(r[2] for r in rows) else 'FAILED'}")
    failed = [r for r in results if not r[2]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed" + ("; failed:" if failed else ""))
    for name, label, _, detail in failed:
        print(f"  [{name}] {label}  -> {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
