"""Prediction view (Sections 4 and 5): the pre-race feature form, the podium probability, the actual finish,
the local SHAP plot beside the language-model explanation.

Two ways in:
  * from the chat: a podium_prediction turn stores {driver_id, race_id, grid, constructor_id} in
    st.session_state.prefill_request; prediction.features.prefill() turns it into the 21 features (the stored
    Milestone 1 row of that driver in that race, with the chat's grid slot), and the form opens with them;
  * by hand: pick a race and driver from the data to start from, or type every value. Values outside the valid
    range (prediction/feature_spec.py, from the data) are refused with a message and no probability is shown.
"""
from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from app import theme
from llm.client import MODELS
from prediction.explain import build_context, explain, plot_contributions, score_explanation
from prediction.feature_spec import RANGES_SOURCE, SPEC_BY_NAME, derive, validate
from prediction.features import feature_table, prefill, races, with_grid
from prediction.predictor import PodiumPredictor

GROUPS = [("Grid", ["grid", "pit_start", "teammate_grid_diff"]),
          ("Qualifying", ["quali_position", "gap_to_pole", "q3_reached"]),
          ("Driver form", ["driver_rolling_podium_rate_5", "driver_rolling_avg_finish_5", "driver_career_podium_rate"]),
          ("Team form", ["constructor_rolling_podium_rate_5", "constructor_rolling_points_5"]),
          ("Championship before the race", ["driver_pre_race_points", "driver_pre_race_rank",
                                            "constructor_pre_race_points", "constructor_pre_race_rank"]),
          ("Race context", ["field_size", "round", "is_home_race", "circuit_historical_podium_rate"])]
DERIVED = ["front_row", "missing_quali_flag"]      # computed from grid / qualifying position, never typed
Q3_CHOICES = {"unknown": None, "yes": 1, "no": 0}


@st.cache_resource
def load_predictor() -> PodiumPredictor:
    return PodiumPredictor()


@st.cache_data(show_spinner=False)
def _prefill(request: tuple) -> dict:
    driver_id, race_id, grid, constructor_id = request
    return prefill(driver_id, race_id, grid, constructor_id)


@st.cache_data(show_spinner=False, ttl=3600)
def _facts(driver_id, constructor_id, circuit_id, season, before_date) -> list:
    from retrieval.graph import run_prediction_facts
    return run_prediction_facts({"driver_id": driver_id, "constructor_id": constructor_id, "circuit_id": circuit_id,
                                 "season": season, "before_date": before_date})


def _fmt(value) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(int(value)) if float(value).is_integer() else f"{value:.3f}".rstrip("0").rstrip(".")


def _help(spec: dict) -> str:
    low, high = spec["typical"]
    default = "unknown" if spec["default"] is None else spec["default"]
    return (f"{spec['help']}  \nValid range: {spec['min']} to {spec['max']} (every season in the data). "
            f"Typical: {_fmt(low)} to {_fmt(high)} (1st-99th percentile, 1950-2019). Default: {default} (median)."
            + ("  \nMay be left empty (unknown)." if spec["optional"] else "  \nRequired."))


# ---- start from a race in the data --------------------------------------------------------------------------
def _picker() -> None:
    ss = st.session_state
    with st.expander("Start from a race in the data", icon=":material/travel_explore:"):
        table = feature_table()
        c1, c2, c3, c4 = st.columns([1, 2.4, 2.4, 1.2], vertical_alignment="bottom")
        years = sorted(table["year"].unique(), reverse=True)
        year = c1.selectbox("Season", years, key="pick_year")
        season_races = [r for r in races().values() if r["year"] == year and r["id"] in set(table["raceId"])]
        season_races.sort(key=lambda r: r["date"])
        race = c2.selectbox("Race", season_races, format_func=lambda r: r["name"], key="pick_race")
        entrants = table[table["raceId"] == race["id"]].sort_values("grid") if race else table.iloc[0:0]
        options = list(zip(entrants["driverId"], entrants["driver_name"], entrants["constructor_name"], entrants["grid"]))
        driver = c3.selectbox("Driver", options, format_func=lambda o: f"{o[1]} ({o[2]}, grid {int(o[3])})",
                              key="pick_driver")
        if c4.button("Load", type="primary", width="stretch", disabled=driver is None):
            ss.prefill_request = {"driver_id": int(driver[0]), "race_id": int(race["id"]), "grid": None,
                                  "constructor_id": None}
            ss.prefill_context = {"driver": driver[1], "race": f"{year} {race['name']}"}
            ss.prefill_version = ss.get("prefill_version", 0) + 1
            ss.pop("prediction", None)
            st.rerun()


# ---- the form -----------------------------------------------------------------------------------------------
def _form(info: dict, version: int):
    """The feature form. Returns (submitted, typed values)."""
    filled, source = info["values"], info["source"]
    values = {}
    with st.form(f"features-{version}"):
        for title, names in GROUPS:
            st.html(f"<div class='pw-label' style='margin-top:6px'>{theme.esc(title)}</div>")
            cols = st.columns(4)
            for i, name in enumerate(names):
                spec = SPEC_BY_NAME[name]
                start = filled.get(name, spec["default"])
                origin = source.get(name)
                text = spec["label"] + (f" ({spec['unit']})" if spec["unit"] and spec["kind"] != "bool" else "")
                tag = {"chat": " · from chat", "data": " · from data", "derived": " · from grid"}.get(origin, "")
                label = text + tag if origin else f":gray[{text} · default]"
                key = f"pf-{version}-{name}"
                with cols[i % 4]:
                    if spec["kind"] == "bool" and spec["optional"]:
                        current = next(k for k, v in Q3_CHOICES.items() if v == (None if start is None else int(start)))
                        choice = st.selectbox(label, list(Q3_CHOICES), index=list(Q3_CHOICES).index(current),
                                              help=_help(spec), key=key)
                        values[name] = Q3_CHOICES[choice]
                    elif spec["kind"] == "bool":
                        values[name] = int(st.checkbox(label, value=bool(start), help=_help(spec), key=key))
                    else:
                        values[name] = st.text_input(label, value=_fmt(start), help=_help(spec), key=key).strip()
        st.caption("Front row and the no-qualifying-record flag are set from the grid slot and the qualifying position. "
                   f"Ranges and defaults: {RANGES_SOURCE}.")
        submitted = st.form_submit_button("Predict", type="primary", icon=":material/emoji_events:")
    return submitted, values


def _follow_grid(values: dict, info: dict) -> dict:
    """If the grid slot was edited and the teammate gap was not, keep the gap consistent with the new slot."""
    try:
        typed_grid = float(values.get("grid"))
    except (TypeError, ValueError):
        return values
    before_grid, before_gap = info["values"].get("grid"), info["values"].get("teammate_grid_diff")
    if info["teammate_grids"] and before_grid is not None and typed_grid != before_grid \
            and values.get("teammate_grid_diff") == _fmt(before_gap):
        values = dict(values)
        values["teammate_grid_diff"] = _fmt(with_grid({}, int(typed_grid), info["teammate_grids"])["teammate_grid_diff"])
    return values


# ---- results ------------------------------------------------------------------------------------------------
def _actual_text(info: dict) -> tuple:
    actual = info.get("actual")
    if not actual:
        return "unknown", "no race from the data"
    if actual["position"] is None:
        return "not classified", f"order P{actual['position_order']} · no podium"
    return f"P{actual['position']}", "podium" if actual["podium"] else "no podium"


def _results(pred: dict) -> None:
    result, info = pred["result"], pred["info"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Podium probability", f"{result.probability:.0%}",
              help="Calibrated probability (Platt scaling, Milestone 1). Raw model score: "
                   f"{result.score:.3f}; podium when the score is at least {result.threshold:.3f}.")
    c2.metric("Prediction", result.label_text, help=f"Podium from {result.probability_threshold:.0%} calibrated "
                                                    "probability (the Milestone 1 threshold).")
    value, delta = _actual_text(info)
    c3.metric("Actual finish", value, delta, delta_color="off", delta_arrow="off")

    left, right = st.columns(2, gap="large")
    with left:
        st.html("<div class='pw-label'>Local explanation · SHAP, this row</div>")
        st.pyplot(plot_contributions(result), width="stretch")
        st.caption("Green bars pushed this prediction towards a podium, red bars away from it. The bars show "
                   "what the model relies on for this row, not what causes a podium.")
    with right:
        st.html("<div class='pw-label'>Explanation · language model</div>")
        ss = st.session_state
        model = st.selectbox("Model", list(MODELS), index=list(MODELS).index(ss.get("model_a", list(MODELS)[0])),
                             format_func=lambda m: f"{MODELS[m]['id']} ({MODELS[m]['provider']})", key="explain_model")
        if model not in pred["explanations"]:
            with st.spinner("Writing the explanation…"):
                pred["explanations"][model] = explain(pred["context"], model)
        reply = pred["explanations"][model]
        head = f"{reply['model_id']} ({MODELS[model]['provider']})"
        meta = "API connection error" if reply["error"] else f"{reply['latency_s']:.1f}s · {reply['input_tokens']} in · " \
                                                             f"{reply['output_tokens']} out"
        st.html(f"<div class='pw-cardhead'><span>{theme.esc(head)}</span><span>{theme.esc(meta)}</span></div>")
        st.markdown(reply["text"].replace("$", "\\$"))
        scores = score_explanation(reply["text"], pred["context"]) if not reply["error"] else None
        if scores:
            st.caption(f"Fidelity: names {scores['fidelity_recall']:.0%} of the strongest contributions; "
                       f"{scores['fidelity_precision']:.0%} of the features it names are among them"
                       + (f" · numbers not in the context: {scores['unsupported_numbers']}" if scores['unsupported_numbers'] else "")
                       + (f" · causal wording: {', '.join(scores['causal_words'])}" if scores['causal_words'] else ""))
        with st.expander("What the model was given"):
            st.code(pred["context"]["text"], language=None, wrap_lines=True)
        with st.expander(f"Pre-race graph facts · {len(pred['facts'])} Cypher templates, races before "
                         f"{pred['before_date'] or '—'}"):
            if not pred["facts"]:
                st.caption("No race chosen, so there is no date to restrict the facts to.")
            for fact in pred["facts"]:
                st.markdown(f"**{fact['label']}**" + (f" — query failed ({fact['error']})" if fact.get("error") else ""))
                st.code(fact["cypher"], language="cypher")
                st.caption(f"params: {fact['params']}")
                if fact["rows"]:
                    st.dataframe(pd.DataFrame(fact["rows"]), hide_index=True)


def render() -> None:
    ss = st.session_state
    predictor = load_predictor()
    request = ss.get("prefill_request") or {}
    version = ss.get("prefill_version", 0)
    info = _prefill((request.get("driver_id"), request.get("race_id"), request.get("grid"), request.get("constructor_id"))) \
        if request else {**prefill(None), "notes": []}

    st.subheader("Podium prediction")
    context = ss.get("prefill_context") or {}
    if context:
        chips = dict(context)
        if info.get("constructor_name"):
            chips.setdefault("team", info["constructor_name"])
        st.html("<div class='pw-strip'><div class='left'><div class='pw-ctx'><b>From chat ›</b><span>pre-filled</span></div>"
                + "".join(f"<span class='pw-chip'>{theme.esc(k.upper())}: {theme.esc(v)}</span>" for k, v in chips.items())
                + "</div></div>")
    for note in info["notes"]:
        st.info(note, icon=":material/info:")
    _picker()
    st.caption("Values from your message or from the race data are shown normally; defaults are gray. "
               "Hover the ? of a field for its unit, valid range and default.")

    submitted, typed = _form(info, version)
    if submitted:
        clean, errors = validate(derive(_follow_grid(typed, info)))
        if errors:
            ss.pop("prediction", None)
            st.error("No prediction: fix these values first.\n\n" + "\n".join(f"- {e}" for e in errors))
            return
        row = {k: v for k, v in clean.items() if not (isinstance(v, float) and math.isnan(v))}
        result = predictor.predict(row)
        race = info.get("race")
        facts = []
        if race and request.get("driver_id"):
            try:
                facts = _facts(request["driver_id"], info.get("constructor_id"), race["circuit_id"], race["year"],
                               race["date"])
            except Exception:   # noqa: BLE001 - graph paused: the explanation goes ahead without facts
                facts = []
        ss.prediction = {"result": result, "info": info, "facts": facts, "before_date": race["date"] if race else None,
                         "context": build_context(result, info, facts, predictor), "explanations": {}}
    if ss.get("prediction"):
        _results(ss.prediction)
