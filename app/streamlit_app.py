"""Milestone 3 Streamlit app "PIT WALL": chat view + Podium Predictor (Section 5). Design: docs/chatview.html.

Run from the repository root:
    streamlit run app/streamlit_app.py
Needs .env (Neo4j credentials, GROQ_API_KEY) and, for the local model, a running Ollama.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

st.set_page_config(page_title="PIT WALL · F1 Knowledge Assistant", layout="wide", initial_sidebar_state="collapsed")

from app import chat_view, prediction_view, theme  # noqa: E402
from llm.turn_log import LOG_PATH  # noqa: E402
from retrieval.graph import run_lookup  # noqa: E402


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


theme.inject()
chat_view.init_state()
header()
if st.session_state.view == "Chat":
    chat_view.render()
else:
    prediction_view.render()
