"""Milestone 3 Streamlit app: chat view + prediction view.

Run from the repository root:
    streamlit run app/streamlit_app.py

Status: skeleton. The prediction view already works with the saved Milestone 1 model
(manual input). The chat view shows the layout and session state; the intent classifier,
Cypher templates and LLM calls are placeholders to be replaced by the real modules.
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

from prediction.feature_spec import FEATURE_SPEC, defaults, derive, validate  # noqa: E402
from prediction.predictor import PodiumPredictor  # noqa: E402

st.set_page_config(page_title="F1 Graph-RAG Assistant", layout="wide")


@st.cache_resource
def load_predictor() -> PodiumPredictor:
    return PodiumPredictor()


# ---- session state ------------------------------------------------------------------
def init_state() -> None:
    st.session_state.setdefault("messages", [])          # [{role, content, trace?}]
    st.session_state.setdefault("entity_cache", {})      # {driver, constructor, circuit, race, season, ...}
    st.session_state.setdefault("cached_intent", None)
    st.session_state.setdefault("view", "Chat")
    st.session_state.setdefault("prefill", {})           # values extracted from chat for the prediction form


init_state()


# ---- sidebar: view switch + entity cache ------------------------------------------------
with st.sidebar:
    st.session_state.view = st.radio("View", ["Chat", "Prediction"],
                                     index=0 if st.session_state.view == "Chat" else 1)
    st.subheader("Entity cache")
    st.caption("Follow-ups reuse these values and replace only the slot they name.")
    if st.session_state.entity_cache:
        st.json(st.session_state.entity_cache)
    else:
        st.write("Empty")
    st.caption(f"Cached intent: {st.session_state.cached_intent or '—'}")


# ---- chat view ------------------------------------------------------------------------
def chat_view() -> None:
    st.title("F1 assistant")
    models = ["model-a", "model-b", "model-c"]  # TODO: real model ids from llm/
    col_a, col_b = st.columns(2)
    model_left = col_a.selectbox("Model A", models, index=0)
    model_right = col_b.selectbox("Model B", models, index=1)

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask about drivers, teams, circuits, races...")
    if not question:
        return
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    # TODO (Member 1 + 4): classify intent, extract entities, merge with the cache, ask to clarify if needed.
    # TODO (Member 2): run the Cypher template.  TODO (Member 3): call both models.
    with st.chat_message("assistant"):
        left, right = st.columns(2)
        left.markdown(f"**{model_left}**\n\n_Pipeline not connected yet._")
        right.markdown(f"**{model_right}**\n\n_Pipeline not connected yet._")
        with st.expander("Retrieval trace"):
            st.write("Intent, entities, Cypher + parameters, raw results, subgraph will appear here.")
    st.session_state.messages.append({"role": "assistant", "content": "_Pipeline not connected yet._"})


# ---- prediction view ------------------------------------------------------------------
def prediction_view() -> None:
    st.title("Podium prediction")
    predictor = load_predictor()
    prefill = st.session_state.prefill
    base = defaults()
    st.caption("Values taken from your chat message are shown normally; defaults are marked (default). "
               "Leave optional fields empty if unknown.")

    values = {}
    with st.form("features"):
        cols = st.columns(3)
        for i, spec in enumerate(FEATURE_SPEC):
            if spec["name"] in ("front_row", "missing_quali_flag"):
                continue  # derived automatically
            from_chat = spec["name"] in prefill
            start = prefill.get(spec["name"], base[spec["name"]])
            label = spec["label"] + (f" ({spec['unit']})" if spec["unit"] else "") + ("" if from_chat else " · default")
            with cols[i % 3]:
                if spec["kind"] == "bool":
                    values[spec["name"]] = int(st.checkbox(label, value=bool(start), help=spec["help"]))
                else:
                    text = st.text_input(label, value="" if start is None else str(start), help=spec["help"]
                                         + f" Valid range: {spec['min']}–{spec['max']}.")
                    values[spec["name"]] = text.strip()
        submitted = st.form_submit_button("Predict")

    if not submitted:
        return
    clean, errors = validate(derive(values))
    if errors:
        for error in errors:
            st.error(error)
        st.stop()

    result = predictor.predict({k: v for k, v in clean.items() if not (isinstance(v, float) and math.isnan(v))})
    c1, c2, c3 = st.columns(3)
    c1.metric("Podium probability", f"{result.probability:.0%}")
    c2.metric("Prediction", result.label_text)
    c3.metric("Actual finish", "—")  # TODO: look up when the race is known

    left, right = st.columns(2)
    with left:
        st.subheader("Local explanation (SHAP)")
        shap_series = pd.Series(result.shap_values)
        top = shap_series.reindex(shap_series.abs().sort_values(ascending=False).index[:8])[::-1]
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.barh(top.index, top.values, color=["#1D9E75" if v > 0 else "#D85A30" for v in top.values])
        ax.axvline(0, color="grey", linewidth=0.8)
        ax.set_xlabel("Contribution (log-odds of the model score)")
        st.pyplot(fig)
    with right:
        st.subheader("Explanation")
        st.write("TODO (Member 2 + 3): LLM explanation from the top contributions, the global SHAP findings "
                 "and pre-race graph facts.")
        st.write("Pushed up:", ", ".join(f"{n} ({v:+.2f})" for n, v in result.top_positive) or "—")
        st.write("Pushed down:", ", ".join(f"{n} ({v:+.2f})" for n, v in result.top_negative) or "—")


if st.session_state.view == "Chat":
    chat_view()
else:
    prediction_view()
