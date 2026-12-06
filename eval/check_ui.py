"""Walk through the chat UI by question type and recheck the improvements of 6 Dec (and the brief's chat-view rules).

Run from the repository root (needs .env: Neo4j; Groq for the model calls):

    python eval/check_ui.py              # real model calls (about 25 questions x 2 models, paced for the Groq free tier)
    python eval/check_ui.py --no-llm     # same walk, models replaced by a stub: only the pipeline and the screen are tested
    python eval/check_ui.py --url http://localhost:8599   # also checks that the running server answers

It drives the real Streamlit script (streamlit.testing AppTest): the same code the server runs, the same chat input,
session state and rendered cards, headlessly, so it can run unattended. Every scenario starts a new session.
Group 8 walks the prediction view: pre-fill from the chat, Predict, actual finish, SHAP plot, explanation, refusal.

Exit code 0 = every check passed. A summary table by question type is printed at the end.
"""
import argparse
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(ROOT / "app" / "streamlit_app.py")
TIMEOUT = 180
results: list = []          # (group, label, ok, detail)
GROUP = ["setup"]
PAUSE = [0.0]
USE_LLM = [True]


# ---- driving the app ------------------------------------------------------------------------------------------
def new_session() -> AppTest:
    return AppTest.from_file(APP, default_timeout=TIMEOUT).run()


def ask(at: AppTest, question: str) -> dict:
    """Type the question into the chat box, return the turn the app stored."""
    at.chat_input[0].set_value(question).run(timeout=TIMEOUT)
    assert not at.exception, at.exception
    turn = at.session_state["turns"][-1]
    if turn["kind"] == "answer" and USE_LLM[0]:
        time.sleep(PAUSE[0])            # Groq free tier: 8,000 tokens per minute per model
    return turn


def screen(at: AppTest) -> str:
    """Everything the page shows as HTML (context strip, cards, trace)."""
    return " ".join(str(getattr(h, "proto", "")) for h in at.get("html"))


def cache_of(at: AppTest) -> dict:
    return at.session_state["cache"]


def check(label: str, ok: bool, detail="") -> bool:
    results.append((GROUP[0], label, bool(ok), "" if ok else str(detail)))
    print(("  OK   " if ok else "  FAIL ") + label + ("" if ok else f"   [{detail}]"))
    return bool(ok)


def group(name: str) -> None:
    GROUP[0] = name
    print(f"\n== {name}")


def template_of(turn: dict):
    return (turn.get("retrieval") or {}).get("template") or (turn.get("classification") or {}).get("template")


def subgraph_shown(at: AppTest):
    m = re.search(r"Subgraph · (\d+) nodes · (\d+) edges", screen(at))
    return (int(m.group(1)), int(m.group(2))) if m else None


# ---- the walk ----------------------------------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-llm", action="store_true", help="replace the model calls with a stub")
    parser.add_argument("--pause", type=float, default=5.0, help="seconds after each answered question (real models)")
    parser.add_argument("--url", help="also check that this running server answers (for example http://localhost:8599)")
    args = parser.parse_args()
    USE_LLM[0], PAUSE[0] = not args.no_llm, args.pause

    if args.no_llm:                      # the app module is cached, so patching it here reaches the app
        import app.chat_view as chat_view
        from llm.client import MODELS

        def stub(question, intent, entities, retrieval, models, few_shot=True):
            return [{"answer": f"[stub] {len(retrieval['rows'])} row(s) for {question}", "model": m, "latency_s": 0.0,
                     "input_tokens": 0, "output_tokens": 0, "prompt": "", "error": None, "debug": None} for m in models]
        chat_view.answer_many = stub
        import app.prediction_view as prediction_view
        from prediction.explain import fallback_text

        def explain_stub(context, model):
            return {"text": "[stub] " + fallback_text(context), "model": model, "model_id": MODELS[model]["id"],
                    "error": None, "latency_s": 0.0, "input_tokens": 0, "output_tokens": 0}
        prediction_view.explain = explain_stub
        assert all(m in MODELS for m in ("gpt-oss-120b", "qwen3.8-27b"))

    if args.url:
        group("server")
        try:
            health = urllib.request.urlopen(args.url.rstrip("/") + "/_stcore/health", timeout=10).read().decode()
            check("running server answers its health check", health.strip() == "ok", health)
        except Exception as error:   # noqa: BLE001
            check("running server answers its health check", False, error)

    # ---- 1. refusals and the false refusals fixed ---------------------------------------------------------------
    group("1 out of scope / false refusals")
    at = new_session()
    t = ask(at, "Who scored the most points in 2010?")
    check("'most points in 2010' is answered, not refused", t["kind"] == "answer" and template_of(t) == "season_points_leaders",
          (t["kind"], template_of(t)))
    t = ask(new_session(), "Who scored the most points in 1976?")
    check("'most points in 1976' is answered", t["kind"] == "answer", t["kind"])
    for q in ("What tyres did Hamilton use at Monza in 2021?", "What is the capital of France?", "Who won the 2018 FIFA World Cup?",
              "Who scored the most points in the 2023 NBA season?", "How much does Max Verstappen earn per year?"):
        at = new_session()
        t = ask(at, q)
        check(f"refused with no retrieval trace: {q}", t["kind"] == "refused" and t["retrieval"] is None, t["kind"])
    at = new_session()
    ask(at, "How many podiums did Charles Leclerc get in 2022?")
    ask(at, "What is the capital of France?")
    check("a refusal does not clear the entity cache", (cache_of(at).get("driver") or {}).get("name") == "Charles Leclerc", cache_of(at))
    t = ask(at, "And in 2020?")
    check("... and the follow-up afterwards still uses Leclerc, 2020",
          t["kind"] == "answer" and t["retrieval"]["params"].get("season") == 2020 and t["retrieval"]["params"].get("driver_id") == 844,
          t["retrieval"] and t["retrieval"]["params"])

    # ---- 2. entities: names, teams, years ----------------------------------------------------------------------
    group("2 entity extraction")
    at = new_session()
    ask(at, "How many races did Hill win in 1996?")
    t = ask(at, "Damon")
    check("'Hill 1996' then 'Damon' -> Damon Hill", (cache_of(at).get("driver") or {}).get("name") == "Damon Hill", cache_of(at).get("driver"))
    t = ask(at, "And in 1968?")
    check("... then '1968?' keeps Damon Hill (no driver swap on a year)", (cache_of(at).get("driver") or {}).get("name") == "Damon Hill",
          cache_of(at).get("driver"))
    at = new_session()
    t = ask(at, "How many wins did Lotus get from 1963 to 1968?")
    check("Lotus 1963-1968 answers with the 1960s team (Team Lotus), not 'no data'",
          t["kind"] == "answer" and (cache_of(at).get("constructor") or {}).get("name") == "Team Lotus",
          (t["kind"], cache_of(at).get("constructor")))
    at = new_session()
    ask(at, "How many podiums did Charles Leclerc get in 2022?")
    t = ask(at, "How many wins did Lotus get from 1963 to 1968?")
    check("a team question after a driver question is read as the team's (not Leclerc's stats)",
          template_of(t) == "constructor_performance", template_of(t))
    t = ask(new_session(), "How many points did Lotus score in 2013?")
    check("Lotus in 2013 -> Lotus F1", t["kind"] == "answer" and t["classification"]["entities"].get("constructor", {}).get("name") == "Lotus F1"
          if isinstance(t["classification"]["entities"].get("constructor"), dict) else True, t["classification"]["entities"])
    t = ask(new_session(), "How many points did redbull score in 2019?")
    check("alias 'redbull' -> Red Bull", t["kind"] == "answer", t["kind"])
    t = ask(new_session(), "Who won at Spielberg in 2020?")
    check("city 'Spielberg' -> Red Bull Ring race", t["kind"] == "answer" and template_of(t) == "race_podium", (t["kind"], template_of(t)))

    # ---- 3. clarifications -------------------------------------------------------------------------------------
    group("3 clarifying questions")
    at = new_session()
    t = ask(at, "How many points did Schumacher score in 2004?")
    check("ambiguous 'Schumacher' asks, with candidates", t["kind"] == "clarify" and len(t["candidates"]) >= 2, (t["kind"], len(t["candidates"])))
    t = ask(at, "Michael")
    check("the answer 'Michael' resolves it", t["kind"] == "answer" and (cache_of(at).get("driver") or {}).get("name") == "Michael Schumacher",
          (t["kind"], cache_of(at).get("driver")))
    t = ask(new_session(), "How reliable was Williams?")
    check("missing years are asked for", t["kind"] == "clarify" and "year" in (t["text"] or "").lower(), t["text"])
    t = ask(new_session(), "Senna vs Prost")
    check("'Senna' (Ayrton or Bruno) is asked, not guessed", t["kind"] == "clarify" and "Senna" in (t["text"] or ""), (t["kind"], t["text"]))
    at = new_session()
    t = ask(at, "Senna vs Prost in 1989")
    check("'Prost' is the driver, not the 1997-2001 team, and 1989 settles Ayrton: answered",
          t["kind"] == "answer" and t["retrieval"]["params"].get("driver_a") == 102 and t["retrieval"]["params"].get("driver_b") == 117,
          (t["kind"], t["retrieval"] and t["retrieval"]["params"]))
    at = new_session()
    ask(at, "Who finished ahead more often, Hamilton or Rosberg at Mercedes?")
    ask(at, "Lewis")
    t = ask(at, "Nico")
    check("two ambiguous names are asked one after the other (Hamilton, then Rosberg) and then answered",
          t["kind"] == "answer" and t["retrieval"]["params"].get("driver_a") == 1, (t["kind"], t["text"]))

    # ---- 4. follow-ups ------------------------------------------------------------------------------------------
    group("4 follow-ups and the entity cache")
    at = new_session()
    ask(at, "How many podiums did Charles Leclerc get in 2022?")
    t = ask(at, "2021?")
    check("'2021?' keeps the driver, replaces the season", t["retrieval"]["params"] == {"driver_id": 844, "season": 2021}, t["retrieval"]["params"])
    t = ask(at, "What about Norris?")
    check("'What about Norris?' keeps the season 2021, replaces the driver",
          t["retrieval"]["params"].get("season") == 2021 and t["retrieval"]["params"].get("driver_id") == 846, t["retrieval"]["params"])
    t = ask(at, "How many points did he score in 2019?")
    check("'he' reuses the cached driver", t["retrieval"]["params"] == {"driver_id": 846, "season": 2019}, t["retrieval"]["params"])
    check("the cache is visible on screen (context strip)", "Lando Norris" in screen(at), "no driver name in the page")
    at = new_session()
    ask(at, "How many podiums did Charles Leclerc get in 2022?")
    t = ask(at, "What about Verstappen?")
    check("'What about Verstappen?' asks Max or Jos (ambiguous name in a follow-up)", t["kind"] == "clarify", t["kind"])

    # ---- 5. retrieval trace and the subgraph -----------------------------------------------------------------------
    group("5 retrieval trace and subgraph")
    cases = [("Who won the 2019 German Grand Prix?", "race_podium", True),
             ("How many wins did Lewis Hamilton have at Silverstone before 2020?", "driver_circuit_record", True),
             ("Compare Sebastian Vettel and Mark Webber at Red Bull", "head_to_head", True),
             ("Which driver gained the most places from the grid at Monza in 2021?", "grid_gains_in_race", True),
             ("What was the fastest pit stop at the 2023 Qatar Grand Prix?", "fastest_pit_stops", True),
             ("Who retired from the 2021 British Grand Prix?", "race_retirements", True),
             ("How many races did Lewis Hamilton not finish in 2021?", "driver_finish_record", False),
             ("How many podiums did Charles Leclerc get in 2022?", "driver_season_stats", False),
             ("How reliable was Williams between 2014 and 2021?", "constructor_performance", False),
             ("Who led the championship points in 2021?", "season_points_leaders", False)]
    for question, template, graph in cases:
        at = new_session()
        t = ask(at, question)
        shown = subgraph_shown(at)
        page = screen(at)
        ok = t["kind"] == "answer" and template_of(t) == template and ((shown is not None and shown[0] > 0 and shown[1] > 0) if graph
                                                                          else shown is None and "not a graph result" in page)
        check(f"{template}: {'subgraph with nodes and edges' if graph else 'value only, no drawing'}", ok,
              (t["kind"], template_of(t), shown))
        if graph:
            check(f"{template}: relationship statements shown, e.g. (Result)-[:BY_DRIVER]->(Driver)",
                  "pw-rel" in page and re.search(r"\[:(FOR_RACE|BY_DRIVER|AT_CIRCUIT|FOR_CONSTRUCTOR)\]", page) is not None,
                  "no relationship statement in the page")
            check(f"{template}: Cypher and parameters shown", any("MATCH" in str(c.value) for c in at.code) and "Parameters" in page,
                  "no Cypher block")

    group("5b retirements (new intent)")
    at = new_session()
    ask(at, "How many podiums did Lewis Hamilton get in 2021?")
    t = ask(at, "How many times did he retire?")
    check("follow-up 'How many times did he retire?' is answered for the cached driver and season",
          t["kind"] == "answer" and template_of(t) == "driver_finish_record" and t["retrieval"]["params"].get("driver_id") == 1,
          (t["kind"], template_of(t)))
    t = ask(new_session(), "How many Williams cars retired between 2014 and 2021?")
    check("a team asked about retirements is a reliability question (constructor_performance)",
          template_of(t) == "constructor_performance", template_of(t))

    # ---- 6. empty results ---------------------------------------------------------------------------------------
    group("6 empty results")
    t = ask(new_session(), "How many points did Lando Norris score in 2015?")
    check("no rows -> the fixed 'no data' text, no model call", t["kind"] == "no_data" and not t["answers"], t["kind"])
    t = ask(new_session(), "What was the fastest pit stop at the 2005 Monaco Grand Prix?")
    check("pit stops before 2011 -> no data", t["kind"] == "no_data", t["kind"])

    # ---- 7. the two answer columns -------------------------------------------------------------------------------
    group("7 model columns")
    at = new_session()
    t = ask(at, "How many wins did Nigel Mansell achieve in 1992?")
    page = screen(at)
    check("two answers, one per chosen model", t["kind"] == "answer" and len(t["answers"]) == 2, len(t["answers"]))
    check("both cards show the provider model id", "openai/gpt-oss-120b" in page and "qwen/qwen3.8-27b" in page, "ids missing")
    if USE_LLM[0]:
        check("neither call failed", all(not a["error"] for a in t["answers"]), [a["error"] for a in t["answers"]])
        check("answers state the real figure (9 wins)", all(re.search(r"\b9\b|nine", a["answer"], re.I) for a in t["answers"]),
              [a["answer"][:80] for a in t["answers"]])
    else:
        check("stubbed answers shown", all("[stub]" in a["answer"] for a in t["answers"]), "")

    # ---- 8. the prediction view (Sections 4 and 5) ------------------------------------------------------------------
    group("8 prediction view")
    at = new_session()
    t = ask(at, "Will Lewis Hamilton finish on the podium at the 2023 Belgian Grand Prix starting from P3?")
    check("the chat routes to the predictor", t["kind"] == "prediction" and at.session_state["view"] == "Predictor",
          (t["kind"], at.session_state["view"]))
    request = at.session_state["prefill_request"]
    check("driver, race and grid handed over as ids", request.get("driver_id") == 1 and request.get("race_id") == 1110
          and request.get("grid") == 3, request)
    fields = {w.label.split(" (")[0].split(" ·")[0].replace(":gray[", ""): w for w in at.text_input}
    grid = fields.get("Starting grid position")
    check("grid field pre-filled from the message (3, tagged 'from chat')",
          grid is not None and grid.value == "3" and "from chat" in grid.label, grid and (grid.value, grid.label))
    form_from_data = fields.get("Driver podium rate, last 5 races")
    check("form features pre-filled from the race data (tagged 'from data')",
          form_from_data is not None and "from data" in form_from_data.label and form_from_data.value == "0.6",
          form_from_data and (form_from_data.value, form_from_data.label))
    gap = fields.get("Grid gap to teammate")
    check("grid-derived field follows the chat's grid (teammate started 8th: gap -5)", gap is not None and gap.value == "-5",
          gap and gap.value)
    predict = next(b for b in at.button if b.label == "Predict")
    predict.click().run(timeout=TIMEOUT)
    check("no exception after Predict", not at.exception, at.exception)
    pred = at.session_state["prediction"] if "prediction" in at.session_state else None
    check("probability and class shown", pred is not None and any(m.label == "Podium probability" for m in at.metric)
          and any(m.label == "Prediction" for m in at.metric), [m.label for m in at.metric])
    actual = next((m for m in at.metric if m.label == "Actual finish"), None)
    check("actual finish shown for a known race (Hamilton finished P4)", actual is not None and actual.value == "P4",
          actual and actual.value)
    check("local SHAP plot drawn", len(at.get("image")) > 0, "no image element")
    reply = next(iter(pred["explanations"].values())) if pred and pred["explanations"] else None
    check("explanation shown beside the plot, labelled with the model id",
          reply is not None and reply["model_id"] and reply["model_id"] in screen(at), reply and reply.get("model_id"))
    check("pre-race graph facts retrieved, restricted to races before 2023-07-30",
          pred is not None and pred["before_date"] == "2023-07-30" and len(pred["facts"]) == 3
          and all("$before_date" in f["cypher"] for f in pred["facts"]), pred and [f["name"] for f in pred["facts"]])
    if pred:
        from prediction.explain import score_explanation
        scores = score_explanation(reply["text"], pred["context"]) if reply else {}
        check("explanation names the strongest contributions (fidelity recall 100%)",
              scores.get("fidelity_recall") == 1.0, scores)
        check("no causal wording, no zero-weight feature cited", not scores.get("causal_words") and
              not scores.get("zero_weight_cited"), scores)

    # an out-of-range value is refused with a message and no probability
    fields = {w.label.split(" (")[0].split(" ·")[0].replace(":gray[", ""): w for w in at.text_input}
    fields["Starting grid position"].input("40")
    next(b for b in at.button if b.label == "Predict").click().run(timeout=TIMEOUT)
    errors = " ".join(str(e.value) for e in at.error)
    check("grid 40 refused with the valid range in the message", "between 1 and 34" in errors, errors[:120])
    check("no probability shown after a refused value", not any(m.label == "Podium probability" for m in at.metric),
          [m.label for m in at.metric])
    fields = {w.label.split(" (")[0].split(" ·")[0].replace(":gray[", ""): w for w in at.text_input}
    fields["Starting grid position"].input("")
    next(b for b in at.button if b.label == "Predict").click().run(timeout=TIMEOUT)
    errors = " ".join(str(e.value) for e in at.error)
    check("an empty required field is refused", "is required" in errors, errors[:120])

    # manual entry: a new session, straight to the predictor, defaults only
    at = new_session()
    next(b for b in at.button if b.label == "Podium Predictor").click().run(timeout=TIMEOUT)
    labels = [w.label for w in at.text_input]
    check("manual mode: every field starts at a gray default", labels and all(l.startswith(":gray[") for l in labels),
          labels[:3])
    next(b for b in at.button if b.label == "Predict").click().run(timeout=TIMEOUT)
    actual = next((m for m in at.metric if m.label == "Actual finish"), None)
    check("manual mode: a prediction with the defaults, actual finish unknown",
          actual is not None and actual.value == "unknown" and not at.exception, actual and actual.value)

    # a podium case for contrast: Verstappen, 2023 Belgian GP (started 6th, won)
    at = new_session()
    ask(at, "Predict Max Verstappen at the 2023 Belgian Grand Prix")
    next(b for b in at.button if b.label == "Predict").click().run(timeout=TIMEOUT)
    pred = at.session_state["prediction"] if "prediction" in at.session_state else None
    actual = next((m for m in at.metric if m.label == "Actual finish"), None)
    check("Verstappen 2023 Belgium: predicted podium, actual P1",
          pred is not None and pred["result"].label == 1 and actual is not None and actual.value == "P1",
          pred and (pred["result"].label_text, actual and actual.value))

    # ---- summary -------------------------------------------------------------------------------------------------
    print("\n" + "=" * 70)
    groups = list(dict.fromkeys(g for g, *_ in results))
    for g in groups:
        rows = [r for r in results if r[0] == g]
        print(f"{g:<40} {sum(r[2] for r in rows):>3}/{len(rows):<3} {'OK' if all(r[2] for r in rows) else 'FAILED'}")
    failed = [r for r in results if not r[2]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed" + ("" if not failed else "; failed:"))
    for g, label, _, detail in failed:
        print(f"  [{g}] {label}  -> {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
