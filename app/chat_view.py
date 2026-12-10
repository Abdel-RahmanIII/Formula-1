"""Chat view (Section 5): conversation with two models side by side, entity cache, retrieval trace.

One turn:  classify(message, cache) -> update_cache -> run_template -> answer_many(two models) -> log_turn.
  * out of scope            -> fixed refusal, no retrieval, no trace
  * clarification           -> question card (ambiguous driver: one button per candidate)
  * podium_prediction       -> prediction form pre-filled, view switches to the Podium Predictor
  * no rows                 -> fixed "no data" answer, no model call
  * failed model call       -> "API connection error" + a direct reading of the rows, in that column only
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import List, Optional

import pandas as pd
import streamlit as st

from app import subgraph
from app.theme import COLORS, esc, md_safe
from intent.classifier import classify, update_cache
from llm.answer import NO_DATA, answer_many, refusal
from llm.client import DEFAULT_MODELS, MODELS, PROVIDERS
from llm.prompts import readable_entities
from llm.turn_log import log_turn
from prediction.features import career_problem
from retrieval.graph import run_template

QUICK_PROMPTS = {
    ":material/person_search: Driver stats": "How many podiums did Charles Leclerc get in 2022?",
    ":material/compare_arrows: Head to head": "Who finished ahead more often, Norris or Ricciardo at McLaren?",
    ":material/flag: Race results": "Who won the 2019 German Grand Prix?",
    ":material/route: Circuit record": "How many wins did Hamilton have at Silverstone before 2020?",
    ":material/groups: Team": "How reliable was Williams between 2014 and 2021?",
    ":material/timer: Qualifying": "How many pole positions did Max Verstappen get in 2023?",
    ":material/build: Pit stops": "What was the fastest pit stop at the 2023 Qatar Grand Prix?",
    ":material/history: Season history": "Which drivers changed teams between 2020 and 2021?",
    ":material/emoji_events: Predict podium": "Will Leclerc finish on the podium at Monaco 2024 if he starts on pole?",
}
GRAPH_ERROR = "The knowledge graph could not be reached, so there is nothing to answer from. Please try again in a moment."


# ---- state ------------------------------------------------------------------------------------------------
def init_state() -> None:
    ss = st.session_state
    ss.setdefault("turns", [])            # one dict per user message, see run_turn()
    ss.setdefault("cache", {})            # the entity cache (intent.classifier.update_cache)
    ss.setdefault("queued", None)         # a question sent by a chip or a clarification button
    ss.setdefault("trace_turn", None)     # index of the turn shown in the trace panel (None = latest)
    ss.setdefault("model_a", DEFAULT_MODELS[0])
    ss.setdefault("model_b", DEFAULT_MODELS[1] if len(DEFAULT_MODELS) > 1 else DEFAULT_MODELS[0])
    ss.setdefault("prompt_style", "Few-shot")
    ss.setdefault("method", "rules")
    ss.setdefault("prefill_request", None)   # {driver_id, race_id, grid, constructor_id} from a podium_prediction turn
    ss.setdefault("prefill_context", None)   # the same, as display names for the "From chat" strip
    ss.setdefault("prefill_version", 0)


def reset_session() -> None:
    for key in ("turns", "cache", "queued", "trace_turn", "prefill_request", "prefill_context", "prediction"):
        st.session_state.pop(key, None)
    init_state()


def queue(question: str) -> None:
    st.session_state.queued = question


def _plain(value):
    """JSON-safe copy (Neo4j dates and other objects become strings) for the session and the tables."""
    return json.loads(json.dumps(value, default=str, ensure_ascii=False))


# ---- one turn ----------------------------------------------------------------------------------------------
def run_turn(question: str) -> dict:
    ss = st.session_state
    models = [ss.model_a, ss.model_b]
    turn = {"question": question, "kind": None, "text": None, "candidates": [], "classification": None,
            "cache": None, "retrieval": None, "answers": [], "models": models,
            "few_shot": ss.prompt_style == "Few-shot", "time": time.strftime("%H:%M:%S")}
    classification = classify(question, ss.cache, method=ss.method)
    cache = update_cache(ss.cache, classification)
    turn["classification"] = _plain({k: v for k, v in classification.items() if k != "entities"} |
                                    {"entities": readable_entities(classification["entities"])})
    turn["cache"] = _plain(readable_entities(cache))
    intent = classification["intent"]

    if intent == "out_of_scope":
        turn.update(kind="refused", text=refusal(classification["reason"]))
        log_turn(question, classification, cache, None, {"answer": turn["text"]})
    elif classification["needs_clarification"]:
        pending = classification.get("pending") or {}
        turn.update(kind="clarify", text=classification["clarification_question"],
                    candidates=_plain(pending.get("candidates") or []))
        log_turn(question, classification, cache)
    elif intent == "podium_prediction" and career_problem((classification["params"] or {}).get("driver_id"),
                                                       (classification["params"] or {}).get("race")):
        params = classification["params"] or {}
        turn.update(kind="prediction_refused", text=career_problem(params.get("driver_id"), params.get("race")))
        log_turn(question, classification, cache, None, {"answer": turn["text"]})
    elif intent == "podium_prediction":
        params = classification["params"] or {}
        request = {"driver_id": params.get("driver_id"), "race_id": params.get("race_id"),
                   "grid": None if params.get("grid") is None else int(params["grid"]),
                   "constructor_id": params.get("constructor_id")}
        context = {}
        if cache.get("driver"):
            context["driver"] = cache["driver"]["name"]
        if params.get("race"):
            context["race"] = f"{params['race']['year']} {params['race']['name']}"
        if request["grid"] is not None:
            context["grid"] = "pit lane" if request["grid"] == 0 else f"P{request['grid']}"
        ss.prefill_request, ss.prefill_context = request, context
        ss.prefill_version = ss.get("prefill_version", 0) + 1       # new widget keys: the form shows the new values
        described = ", ".join(f"{k} {v}" for k, v in context.items())
        win_note = ("The model predicts a podium (top three), not a win, so that is what it will score. "
                    if re.search(r"\bwin\b", question, re.I) else "")
        turn.update(kind="prediction", text=win_note + f"Opening the Podium Predictor with {described or 'default values'}. "
                                            "Fields filled from your message and the race data are shown normally; "
                                            "the rest start at defaults (shown in gray). Edit any value, then press Predict.")
        log_turn(question, classification, cache, None, {"answer": turn["text"]})
        ss.view = "Predictor"
    else:
        try:
            retrieval = run_template(intent, classification["params"], classification["template"])
        except Exception as error:                                 # Neo4j paused, network, credentials
            turn.update(kind="graph_error", text=GRAPH_ERROR, debug=f"{type(error).__name__}: {error}")
            log_turn(question, classification, cache, None, {"answer": GRAPH_ERROR, "error": "graph unavailable"})
        else:
            turn["retrieval"] = _plain(retrieval)
            if not retrieval["rows"]:
                turn.update(kind="no_data", text=NO_DATA)
                log_turn(question, classification, cache, retrieval, {"answer": NO_DATA})
            else:
                answers = answer_many(question, intent, cache, retrieval, models, turn["few_shot"])
                for reply in answers:
                    log_turn(question, classification, cache, retrieval, reply)
                turn.update(kind="answer", answers=[{k: v for k, v in a.items() if k != "debug"} for a in answers])
    ss.cache = cache
    ss.trace_turn = None
    return turn


# ---- header pieces ----------------------------------------------------------------------------------------
def context_strip() -> None:
    cache = st.session_state.cache
    slots = []

    def slot(tag: str, value: Optional[str], icon: str) -> None:
        empty = value is None
        slots.append(f"<div class='pw-slot{' empty' if empty else ''}'><div class='ring'>{'—' if empty else icon}</div>"
                     f"<div class='cap' title='{esc(value or '')}'>{esc(tag)} · {esc(value or '—')}</div></div>")

    slot("DRV", (cache.get("driver") or {}).get("name"), "<span style='color:#64C4FF'>◉</span>")
    if cache.get("driver_b"):
        slot("DRV B", cache["driver_b"]["name"], "<span style='color:#64C4FF'>◎</span>")
    slot("TEAM", (cache.get("constructor") or {}).get("name"), "<span style='color:#FF8000'>▰</span>")
    slot("CIR", (cache.get("circuit") or {}).get("name"), "<span style='color:#27F4D2'>⟳</span>")
    race = cache.get("race")
    slot("RACE", f"{race.get('year') or ''} {race['gp']}".strip() if race else None, "<span style='color:#FFB800'>⚑</span>")
    years = cache.get("year_range")
    if years:
        when = f"≤{years[1]}" if years[0] <= 1950 else (f"≥{years[0]}" if years[1] >= 2024 else f"{years[0]}–{years[1]}")
        slot("YRS", when, "<span style='color:#FFB800'>▦</span>")
    else:
        slot("SEA", str(cache["season"]) if cache.get("season") else None, "<span style='color:#FFB800'>▦</span>")

    intent = cache.get("intent")
    chips = (f"<span class='pw-chip'>INTENT: {esc(intent)}</span>" if intent else "<span class='pw-chip muted'>INTENT: —</span>")
    if cache.get("_pending"):
        chips += " <span class='pw-chip amber'>WAITING FOR CLARIFICATION</span>"
    style = st.session_state.prompt_style.lower()
    chips += (f" <span class='pw-chip muted'>A: {esc(st.session_state.model_a)} · B: {esc(st.session_state.model_b)}"
              f" · {esc(style)}</span>")
    st.html(f"<div class='pw-strip'><div class='left'><div class='pw-ctx'><b>Session context ›</b><span>entity cache</span></div>"
            f"{''.join(slots)}</div><div>{chips}</div></div>")


def quick_prompts() -> None:
    def picked() -> None:
        label = st.session_state.chip_pick
        if label:
            queue(QUICK_PROMPTS[label])
        st.session_state.chip_pick = None

    with st.container(key="chips"):
        st.pills("Quick questions", list(QUICK_PROMPTS), key="chip_pick", on_change=picked, label_visibility="collapsed")


# ---- conversation -----------------------------------------------------------------------------------------
def _user_bubble(text: str) -> None:
    st.html(f"<div class='pw-user'><div>{esc(text)}</div></div>")


def model_label(model: str) -> str:
    """The model id the provider serves ("openai/gpt-oss-120b", "qwen2.5:3b"), as the brief asks for each answer."""
    spec = MODELS.get(model)
    return f"{spec['id']} ({spec['provider']})" if spec else model


def _model_card(index: int, slot: str, reply: dict) -> None:
    failed = bool(reply.get("error"))
    with st.container(key=f"{'errcard' if failed else 'card'}-{index}-{slot}"):
        tokens = f"{reply['input_tokens']}→{reply['output_tokens']} tok" if reply.get("input_tokens") else "no call"
        model_id = model_label(reply["model"])
        if failed:
            head = (f"<span class='err'>ERR · {esc(reply['error'])}</span>"
                    f"<span>MODEL {slot} · {esc(model_id)}</span>")
        else:
            head = (f"<span>MODEL {slot} · <span class='tag'>{esc(model_id)}</span></span>"
                    f"<span>{reply['latency_s']:.2f}s · {tokens}</span>")
        st.html(f"<div class='pw-cardhead'>{head}</div>")
        st.markdown(md_safe(reply["answer"]))


def _state_card(index: int, label: str, right: str, text: str, right_class: str = "") -> None:
    with st.container(key=f"state-{index}"):
        st.html(f"<div class='pw-statehead'><span>{esc(label)}</span><span class='mono {right_class}'>{esc(right)}</span></div>")
        st.markdown(md_safe(text))


def _trace_button(index: int) -> None:
    if st.session_state.turns[index].get("retrieval"):
        st.button("Show trace", key=f"trace-btn-{index}", icon=":material/terminal:", type="tertiary",
                  on_click=lambda: st.session_state.update(trace_turn=index))


def render_turn(index: int, turn: dict) -> None:
    _user_bubble(turn["question"])
    kind = turn["kind"]
    if kind == "answer":
        columns = st.columns(2, gap="small")
        for column, slot, reply in zip(columns, "AB", turn["answers"]):
            with column:
                _model_card(index, slot, reply)
        _trace_button(index)
    elif kind == "clarify":
        with st.container(key=f"clarify-{index}"):
            st.html("<div class='pw-statehead'><span class='pw-amber'>CLARIFY</span></div>")
            st.markdown(md_safe(turn["text"]))
            if turn["candidates"] and index == len(st.session_state.turns) - 1:
                columns = st.columns(min(len(turn["candidates"]), 4))
                for k, candidate in enumerate(turn["candidates"]):
                    years = candidate.get("years") or ["", ""]
                    columns[k % len(columns)].button(f"{candidate['name']} ({years[0]}–{years[1]})", key=f"cand-{index}-{k}",
                                                     on_click=queue, args=(candidate["name"],))
    elif kind == "refused":
        _state_card(index, "STATE · OUT-OF-SCOPE", "— no retrieval —", turn["text"])
    elif kind == "no_data":
        _state_card(index, "STATE · EMPTY RESULT", "rows: 0", turn["text"], "pw-amber")
        _trace_button(index)
    elif kind == "prediction":
        _state_card(index, "STATE · PODIUM PREDICTION", "→ predictor", turn["text"], "pw-cyan")
        st.button("Open the Podium Predictor", key=f"open-pred-{index}", icon=":material/emoji_events:",
                  on_click=lambda: st.session_state.update(view="Predictor"))
    elif kind == "prediction_refused":
        _state_card(index, "STATE · PODIUM PREDICTION", "not in their career", turn["text"], "pw-amber")
    elif kind == "graph_error":
        _state_card(index, "STATE · KNOWLEDGE GRAPH UNAVAILABLE", "neo4j", turn["text"], "pw-red")


def _scroll_to_bottom(turns: int) -> None:
    """Scroll the thread to the newest turn. The turn count makes the iframe new on every turn (an identical
    iframe is not re-mounted, so its script would not run again); it retries while the thread is still rendering."""
    st.iframe(f"""<script>/* turn {turns} */
      let tries = 0;
      const timer = setInterval(() => {{
        const box = window.parent.document.querySelector('.st-key-thread');
        if (box) {{ [box, ...box.querySelectorAll('div')].forEach(el => {{
          if (el.scrollHeight > el.clientHeight + 4 && getComputedStyle(el).overflowY !== 'visible') el.scrollTop = el.scrollHeight; }}); }}
        if (++tries > 12) clearInterval(timer);
      }}, 150);
    </script>""", height=1)


def conversation() -> None:
    ss = st.session_state
    with st.container(key="convo"):
        thread = st.container(height=640, border=False, key="thread")
        typed = st.chat_input("Ask about drivers, teams, circuits, races, pit stops…")
        question = typed or ss.queued
        ss.queued = None
        with thread:
            if not ss.turns and not question:
                st.html("<div class='pw-empty-trace'>&gt; Ask a question below, or pick one of the quick questions above."
                        "<br>&gt; Two models answer side by side from the same knowledge-graph rows.</div>")
            for index, turn in enumerate(ss.turns):
                render_turn(index, turn)
            if question:
                _user_bubble(question)
                with st.spinner("Classifying, querying the graph and asking both models…"):
                    turn = run_turn(question)
                ss.turns.append(turn)
                st.rerun()
        if ss.turns:
            _scroll_to_bottom(len(ss.turns))


# ---- retrieval trace ----------------------------------------------------------------------------------------
def _show(value) -> str:
    """An entity value in words: a race dict -> "2019 German Grand Prix", a year range -> "1950–2019"."""
    if isinstance(value, dict) and "gp" in value:
        return f"{value.get('year') or ''} {value['gp']}".strip()
    if isinstance(value, list) and len(value) == 2:
        return f"{value[0]}–{value[1]}"
    return str(value)


def _kv(rows: List[tuple], wide_first: bool = True) -> str:
    cells = []
    for k, (key, value, cls) in enumerate(rows):
        css = " class='wide'" if wide_first and k == 0 else ""
        cells.append(f"<div{css}><span>{esc(key)}</span><span class='{cls}'>{esc(value)}</span></div>")
    return "<div class='pw-kv'>" + "".join(cells) + "</div>"


def trace_panel() -> None:
    ss = st.session_state
    turns = ss.turns
    index = ss.trace_turn if ss.trace_turn is not None else len(turns) - 1
    turn = turns[index] if turns else None
    with st.container(key="trace", height=760):
        label = f"turn {index + 1}/{len(turns)}" if turn else "idle"
        st.html("<div class='pw-term'><div><span class='lights'><span style='background:#E10600'></span>"
                "<span style='background:#FFB800'></span><span style='background:#3DDC84'></span></span>"
                f"<span class='title'>Retrieval trace</span></div><div><span class='uri'>trace://{esc(label)}</span>"
                "<span class='pw-cursor'></span></div></div>")
        if turn is None:
            st.html("<div class='pw-empty-trace'>&gt; waiting for a question_</div>")
            return
        if turn["kind"] == "refused":
            st.html("<div class='pw-empty-trace'>&gt; out of scope: no retrieval was run for this question.</div>")
            return

        c = turn["classification"]
        st.html("<div class='pw-label'>Intent &amp; entities</div>")
        rows = [("intent", c["intent"] or "—", "pw-cyan"),
                ("conf", f"{c['confidence']:.2f} ({c['method']})", "pw-green"),
                ("follow-up", "yes" if c["follow_up"] else "no", ""),
                ("template", c["template"] or "—", "")]
        rows += [(f"msg · {slot}", _show(value), "") for slot, value in c["entities"].items() if value is not None]
        rows += [(f"cache · {slot}", _show(value), "pw-amber") for slot, value in turn["cache"].items()
                 if slot not in c["entities"] or c["entities"].get(slot) is None]
        st.html(_kv(rows))

        retrieval = turn.get("retrieval")
        if not retrieval:
            reason = {"clarify": "waiting for the clarification: no query run yet",
                      "prediction": "routed to the Podium Predictor",
                      "graph_error": "the knowledge graph could not be reached"}.get(turn["kind"], "no query")
            st.html(f"<div class='pw-empty-trace'>&gt; {esc(reason)}</div>")
            return

        st.html("<div class='pw-label'>Cypher</div>")
        st.code(retrieval["cypher"], language="cypher", wrap_lines=True)
        st.html("<div class='pw-label'>Parameters</div>")
        params = {k: v for k, v in retrieval["params"].items()}
        st.html(_kv([(k, "null" if v is None else v, "pw-amber" if v is not None else "") for k, v in params.items()],
                    wide_first=False))

        rows = retrieval["rows"]
        st.html(f"<div class='pw-label'>Result rows · {len(rows)}</div>")
        if rows:
            table = pd.DataFrame([{k: (", ".join(map(str, v)) if isinstance(v, list) else v) for k, v in r.items()}
                                  for r in rows])
            st.dataframe(table, hide_index=True, width="stretch")
        else:
            st.html(f"<div class='pw-empty-trace'>&gt; {esc(NO_DATA)}</div>")

        if retrieval.get("is_graph") and retrieval.get("nodes"):
            st.html(f"<div class='pw-label'>Subgraph · {len(retrieval['nodes'])} nodes · {len(retrieval['edges'])} edges</div>")
            subgraph.show(retrieval["nodes"], retrieval["edges"])
        elif rows:
            st.html("<div class='pw-label'>Subgraph</div><div class='pw-empty-trace' style='padding:4px 0'>&gt; not a graph result "
                    "(aggregated values): the value is in the rows above.</div>")

        if retrieval.get("scope"):
            st.html(f"<div class='pw-label'>Scope note</div><div class='pw-empty-trace' style='padding:0'>{esc(retrieval['scope'])}</div>")
        prompts = [a.get("prompt") for a in turn.get("answers", []) if a.get("prompt")]
        if prompts:
            with st.expander("Prompt sent to both models"):
                st.code(prompts[0], language=None, wrap_lines=True)


# ---- settings ---------------------------------------------------------------------------------------------
def settings_popover() -> None:
    ss = st.session_state
    names = list(MODELS)
    with st.popover("Settings", icon=":material/tune:"):
        st.selectbox("Model A (left column)", names, key="model_a")
        st.selectbox("Model B (right column)", names, key="model_b")
        st.radio("Answer prompt", ["Few-shot", "Zero-shot"], key="prompt_style", horizontal=True,
                 help="Few-shot adds two worked example answers to the prompt (see the evaluation report).")
        st.radio("Intent classifier", ["rules", "embedding"], key="method", horizontal=True,
                 help="Rules is the deployed classifier; out-of-scope is always decided by rules.")
        missing = [PROVIDERS[MODELS[m]["provider"]]["key_env"] for m in (ss.model_a, ss.model_b)
                   if PROVIDERS[MODELS[m]["provider"]]["key_env"] and not os.getenv(PROVIDERS[MODELS[m]["provider"]]["key_env"])]
        if missing:
            st.warning("No API key for a chosen model: its column will show the rows read directly.")
        if any(MODELS[m]["provider"] == "ollama" for m in (ss.model_a, ss.model_b)):
            st.caption("The local model needs Ollama running on this computer (`ollama serve`).")


def render() -> None:
    init_state()
    context_strip()
    quick_prompts()
    left, right = st.columns([3, 2], gap="medium")
    with left:
        conversation()
    with right:
        trace_panel()
