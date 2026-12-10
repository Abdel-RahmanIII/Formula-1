"""Check script for app/: drives the real chat view headlessly (Streamlit AppTest) through the brief's flows.

Run from the repository root (needs .env, live Neo4j and GROQ_API_KEY):  python app/try_app.py
Flows: answer with two models + trace, follow-up using the cache, ambiguous driver with clarification buttons,
out-of-scope refusal without trace, empty result without model call, graph result with subgraph, failed model call
(API connection error + rows read directly), prediction routing with pre-fill, new session.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(ROOT / "app" / "streamlit_app.py")
TIMEOUT = 180


def ask(at: AppTest, question: str) -> AppTest:
    at.chat_input[0].set_value(question).run(timeout=TIMEOUT)
    assert not at.exception, at.exception
    return at


def last(at: AppTest) -> dict:
    return at.session_state["turns"][-1]


def html_text(at: AppTest) -> str:
    return " ".join(str(getattr(h, "proto", "")) for h in at.get("html"))


def check(label: str, condition: bool, detail="") -> None:
    print(("OK   " if condition else "FAIL ") + label + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        check.failures += 1


check.failures = 0

at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
check("app starts without exception", not at.exception, at.exception)
check("model pickers default to DEFAULT_MODELS", at.session_state["model_a"] == "gpt-oss-120b")

# 1. answer, two models side by side, trace with Cypher and rows
ask(at, "How many podiums did Charles Leclerc get in 2022?")
turn = last(at)
check("answer turn from two models", turn["kind"] == "answer" and len(turn["answers"]) == 2, turn["kind"])
check("both models answered without error", all(not a["error"] for a in turn["answers"]),
      [a["error"] for a in turn["answers"]])
check("answers mention 11 podiums", all("11" in a["answer"] for a in turn["answers"]))
check("trace shows the Cypher", any("MATCH" in c.value for c in at.code))
check("trace shows the rows table", len(at.dataframe) >= 1)
check("entity cache holds the driver", at.session_state["cache"]["driver"]["name"] == "Charles Leclerc")

# 2. follow-up uses the cached driver
ask(at, "And in 2020?")
turn = last(at)
check("follow-up keeps intent and driver", turn["kind"] == "answer" and turn["classification"]["follow_up"]
      and turn["retrieval"]["params"]["season"] == 2020, turn["classification"])

# 3. ambiguous name: clarification card with one button per candidate, click resolves
ask(at, "How many wins did Hamilton have at Silverstone before 2020?")
turn = last(at)
check("ambiguous name asks to clarify", turn["kind"] == "clarify" and len(turn["candidates"]) >= 2, turn["kind"])
buttons = [b for b in at.button if b.key and b.key.startswith(f"cand-{len(at.session_state['turns']) - 1}-")]
check("one button per candidate", len(buttons) == len(turn["candidates"]))
lewis = next(b for b in buttons if "Lewis" in b.label)
lewis.click().run(timeout=TIMEOUT)
turn = last(at)
check("clicking a candidate answers the original question", turn["kind"] == "answer"
      and turn["classification"]["intent"] == "driver_circuit_record", turn["kind"])

# 4. out of scope: refusal, no retrieval, no trace
ask(at, "What is the capital of France?")
turn = last(at)
check("out-of-scope refused", turn["kind"] == "refused" and turn["retrieval"] is None)
check("no retrieval trace for the refusal", not any("MATCH" in c.value for c in at.code))

# 5. empty result: fixed text, no model call
ask(at, "How many points did Lando Norris score in 2015?")
turn = last(at)
check("empty result -> no data, no model call", turn["kind"] == "no_data" and not turn["answers"])

# 6. graph result: subgraph tables
ask(at, "Who won the 2019 German Grand Prix?")
turn = last(at)
check("race podium is a graph result", turn["retrieval"]["is_graph"] and len(turn["retrieval"]["nodes"]) > 0)
check("subgraph node + edge tables shown", len(at.dataframe) >= 3, len(at.dataframe))

# 7. failed model call: API connection error + direct reading, in the affected column only
import llm.client as client  # noqa: E402
real = client.PROVIDERS["groq"]["url"]
client.PROVIDERS["groq"]["url"] = "http://127.0.0.1:9/unreachable"
try:
    ask(at, "How reliable was Williams between 2014 and 2021?")
finally:
    client.PROVIDERS["groq"]["url"] = real
turn = last(at)
check("failed call -> API connection error in both columns",
      all(a["error"] == "API connection error" for a in turn["answers"]), [a["error"] for a in turn["answers"]])
check("fallback reads the rows", all("finish rate pct" in a["answer"] for a in turn["answers"]))
check("debug detail never stored for the UI", all("debug" not in a for a in turn["answers"]))

# 8. prediction routing: switches view and pre-fills the grid
ask(at, "Will Leclerc finish on the podium at Monaco 2024 if he starts on pole?")
check("prediction intent switches to the predictor", at.session_state["view"] == "Predictor", at.session_state["view"])
check("grid pre-filled from the message", (at.session_state["prefill_request"] or {}).get("grid") == 1,
      at.session_state["prefill_request"])
check("predictor form rendered", any("Starting grid" in t.label for t in at.text_input))

# 9. new session clears turns and cache
at.session_state["view"] = "Chat"
at.run(timeout=TIMEOUT)
next(b for b in at.button if b.label == "New session").click().run(timeout=TIMEOUT)
check("new session clears turns and cache", not at.session_state["turns"] and not at.session_state["cache"])

print(f"\n{'ALL CHECKS PASSED' if not check.failures else f'{check.failures} CHECK(S) FAILED'}")
sys.exit(1 if check.failures else 0)
