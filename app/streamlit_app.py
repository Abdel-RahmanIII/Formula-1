"""Milestone 3 Streamlit app "PIT WALL": chat view + Podium Predictor (Section 5). Design: docs/chatview.html.

Run from the repository root:
    streamlit run app/streamlit_app.py
Needs .env (Neo4j credentials, GROQ_API_KEY) and, for the local model, a running Ollama.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

st.set_page_config(page_title="PIT WALL · F1 Knowledge Assistant", layout="wide", initial_sidebar_state="collapsed")

from app import chat_view, theme  # noqa: E402
from llm.turn_log import LOG_PATH  # noqa: E402
from prediction.feature_spec import FEATURE_SPEC, defaults, derive, validate  # noqa: E402
from prediction.predictor import PodiumPredictor  # noqa: E402
from retrieval.graph import run_lookup  # noqa: E402


@st.cache_resource
def load_predictor() -> PodiumPredictor:
    return PodiumPredictor()


@st.cache_data(ttl=60, show_spinner=False)
def graph_status() -> tuple:
    """(connected, result count). Rechecked at most once a minute."""
    try:
        return True, run_lookup("graph_status")[0]["results"]
    except Exception:
        return False, 0


# ---- header ------------------------------------------------------------------------------------------------
def header() -> None:
    ss = st.session_state
    ss.setdefault("view", "Chat")
    brand, settings, log, new = st.columns([6.2, 1.5, 1.1, 1.6], vertical_alignment="center")
    brand.html("<div class='pw-brand'><span class='mark'></span><span class='word'>PIT WALL</span>"
               "<span class='sub'>F1 knowledge-graph assistant</span></div>")
    with settings:
        chat_view.settings_popover()
    with log:
        data = LOG_PATH.read_bytes() if LOG_PATH.exists() else b""
        st.download_button("Log", data=data, file_name="turns.jsonl", icon=":material/download:",
                           disabled=not data, help="Every turn: message, intent, entities, Cypher, rows, prompt, answers.")
    new.button("New session", type="primary", icon=":material/restart_alt:", on_click=chat_view.reset_session,
               width="stretch")

    active = "nav_chat" if ss.view == "Chat" else "nav_pred"
    st.html(f"<style>.st-key-{active} button{{color:#fff!important;border-bottom:3px solid #E10600!important}}</style>")
    connected, results = graph_status()
    with st.container(key="navbar"):
        chat_tab, pred_tab, _, status = st.columns([1, 2.2, 4, 3.5], vertical_alignment="center")
        chat_tab.button("Chat", key="nav_chat", on_click=lambda: ss.update(view="Chat"))
        pred_tab.button("Podium Predictor", key="nav_pred", on_click=lambda: ss.update(view="Predictor"))
        dot = "#3DDC84" if connected else "#E10600"
        text = f"NEO4J CONNECTED · {results:,} RESULTS" if connected else "NEO4J UNREACHABLE"
        status.html(f"<div class='pw-pill'><span class='pw-dot' style='background:{dot}'></span>{text}</div>")


# ---- prediction view ---------------------------------------------------------------------------------------
def prediction_view() -> None:
    predictor = load_predictor()
    prefill = st.session_state.get("prefill", {})
    context = st.session_state.get("prefill_context") or {}
    base = defaults()
    st.subheader("Podium prediction")
    if context:
        st.html("<div class='pw-strip'><div class='left'><div class='pw-ctx'><b>From chat ›</b><span>pre-filled</span></div>"
                + "".join(f"<span class='pw-chip'>{theme.esc(k.upper())}: {theme.esc(v)}</span>" for k, v in context.items())
                + "</div></div>")
    st.caption("Values taken from your chat message are shown normally; defaults are shown in gray. "
               "Leave optional fields empty if unknown.")

    values = {}
    with st.form("features"):
        cols = st.columns(3)
        shown = [spec for spec in FEATURE_SPEC if spec["name"] not in ("front_row", "missing_quali_flag")]  # derived
        for i, spec in enumerate(shown):
            from_chat = spec["name"] in prefill
            start = prefill.get(spec["name"], base[spec["name"]])
            text = spec["label"] + (f" ({spec['unit']})" if spec["unit"] else "")
            label = text if from_chat else f":gray[{text} · default]"
            with cols[i % 3]:
                if spec["kind"] == "bool":
                    values[spec["name"]] = int(st.checkbox(label, value=bool(start), help=spec["help"]))
                else:
                    raw = st.text_input(label, value="" if start is None else str(start),
                                        help=spec["help"] + f" Valid range: {spec['min']}–{spec['max']}.")
                    values[spec["name"]] = raw.strip()
        submitted = st.form_submit_button("Predict", type="primary")

    if not submitted:
        return
    clean, errors = validate(derive(values))
    if errors:
        for error in errors:
            st.error(error)
        return

    result = predictor.predict({k: v for k, v in clean.items() if not (isinstance(v, float) and math.isnan(v))})
    c1, c2, c3 = st.columns(3)
    c1.metric("Podium probability", f"{result.probability:.0%}")
    c2.metric("Prediction", result.label_text)
    c3.metric("Actual finish", "—")  # TODO (prediction/features.py): look up when the race is known

    left, right = st.columns(2)
    with left:
        st.subheader("Local explanation (SHAP)")
        shap_series = pd.Series(result.shap_values)
        top = shap_series.reindex(shap_series.abs().sort_values(ascending=False).index[:8])[::-1]
        fig, ax = plt.subplots(figsize=(6, 4))
        fig.patch.set_facecolor(theme.COLORS["panel"])
        ax.set_facecolor(theme.COLORS["panel"])
        ax.barh(top.index, top.values, color=[theme.COLORS["green"] if v > 0 else theme.COLORS["primary"] for v in top.values])
        ax.axvline(0, color=theme.COLORS["text2"], linewidth=0.8)
        ax.set_xlabel("Contribution (log-odds of the model score)", color=theme.COLORS["text2"])
        ax.tick_params(colors=theme.COLORS["text2"])
        for side in ax.spines.values():
            side.set_color(theme.COLORS["outline"])
        st.pyplot(fig)
    with right:
        st.subheader("Explanation")
        st.write("TODO (Member 2 + 3): LLM explanation from the top contributions, the global SHAP findings "
                 "and pre-race graph facts.")
        st.write("Pushed up:", ", ".join(f"{n} ({v:+.2f})" for n, v in result.top_positive) or "—")
        st.write("Pushed down:", ", ".join(f"{n} ({v:+.2f})" for n, v in result.top_negative) or "—")


theme.inject()
chat_view.init_state()
header()
if st.session_state.view == "Chat":
    chat_view.render()
else:
    prediction_view()
