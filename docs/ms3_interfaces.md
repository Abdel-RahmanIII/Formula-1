# Milestone 3: interfaces between the parts

Every part returns a plain dict with these keys, so the four parts can be built in parallel and joined in `app/`.
Change this file (and tell the team) before changing a format.

## 1. Preprocessing → `intent/` (Member 1)

```python
from intent.classifier import classify, update_cache

classify(message: str, cache: dict, method: str = "rules") -> {
    "intent": str | None,           # one of INTENTS, "out_of_scope" or "podium_prediction"; None = unsure, ask to rephrase
    "confidence": float,            # similarity score, or 1.0 for rules
    "method": "rules" | "embedding",   # out_of_scope is always decided by "rules"
    "entities": {                   # only the slots found in THIS message
        "driver": {"id": int, "name": str} | None,     # id = Driver.driverId, name = "Forename Surname"
        "driver_b": {"id": int, "name": str} | None,   # second driver (head-to-head)
        "constructor": {"id": int, "name": str} | None,
        "circuit": {"id": int, "name": str} | None,
        "race": {"gp": str, "year": int | None} | None,  # gp = Race.name, e.g. "São Paulo Grand Prix"
        "season": int | None,
        "year_range": [int, int] | None,                # "before 2020" -> [1950, 2019]
        "grid": int | None,                             # starting slot, for the prediction form
    },
    "needs_clarification": bool,
    "clarification_question": str | None,   # e.g. "'Schumacher' matches more than one driver: did you mean ...?"
    # extra keys
    "follow_up": bool,              # True if the cached intent was kept
    "template": str | None,         # chosen template variant, e.g. "race_podium"
    "params": dict | None,          # ready for retrieval.graph.run_template(intent, params);
                                    # for podium_prediction: {driver_id, race_id, race, grid, constructor_id}
    "missing": list[str],           # template parameters still missing
    "pending": dict | None,         # {slot, candidates, intent, template} while waiting for a clarification answer
    "reason": str | None,           # why the message is out of scope
    "scores": dict,                 # per-intent score (rules) or similarity (embedding)
}

cache = update_cache(cache, result)   # call after every turn and keep `cache` in the session
```

`update_cache` merges `entities` into the session cache: a slot in the new message replaces the cached one, every other
slot is kept. The time slot (season, year range or race year) counts as one slot, a new circuit drops a cached race (and
the other way round), and a new pair of drivers drops a cached team. Out-of-scope turns leave the cache unchanged.
The cache also holds `intent`, `template` and `_pending`; show the entity slots in the sidebar.

## 2. Retrieval → `retrieval/` (Member 2)

```python
run_template(intent: str, params: dict, template: str | None = None) -> {
    "template": str,                # template name
    "cypher": str,                  # the query text (with $parameters)
    "params": dict,
    "rows": list[dict],             # named columns; [] = no data
    "is_graph": bool,               # True if nodes/edges were returned
    "nodes": list[dict],            # [{"id", "label", "props"}]
    "edges": list[dict],            # [{"source", "target", "type"}]
}
```

Pass `template=classification["template"]`: two variants of an intent can take the same parameters (season points
leaders and the drivers of a season both take `season`), so the parameters alone do not say which one was asked.
`is_graph` is True for `race_podium`, `driver_circuit_record`, `head_to_head`, `grid_gains_in_race` and
`fastest_pit_stops`; the subgraph is a small sample (best finishes, latest shared races), the rows are the full answer.
Without `template`, the first variant whose parameters are present runs; `hint_only` variants (`driver_career_stats`,
`season_drivers`) run only when named.

## 3. LLM layer → `llm/` (Member 3)

```python
answer(question, intent, entities, retrieval, model: str, few_shot: bool = True) -> {
    "answer": str,
    "model": str,
    "latency_s": float,
    "input_tokens": int,
    "output_tokens": int,
    "prompt": str,
    "error": str | None,            # "API connection error" on any failure; answer then = fallback from rows
    "debug": str | None,            # the real failure reason, for developers only: never show it in the UI
}
```

Model names are the keys of `llm.client.MODELS`; the chat's two columns default to `llm.client.DEFAULT_MODELS`.
`llm.answer.answer_many(question, intent, entities, retrieval, models, few_shot)` runs the columns in parallel.
`entities` is the session cache after `update_cache`. Empty rows give the fixed "no data" answer without a model call.
Out-of-scope turns show `llm.answer.refusal(classification["reason"])` (fixed text, no retrieval trace, no model call).
Log every turn with `llm.turn_log.log_turn(message, classification, entities, retrieval, llm_result)`.

## 4. Prediction → `prediction/` (Member 2)

`prediction.predictor.PodiumPredictor().predict(row: dict) -> PredictionResult` (already implemented):
`score`, `probability` (calibrated), `label`, `threshold`, `features`, `shap_values`, `base_value`,
`top_positive`, `top_negative`.

Form fields, ranges and validation: `prediction/feature_spec.py` (ranges from `artifacts/feature_ranges.json`).

Chat → view: a `podium_prediction` turn sets `st.session_state.prefill_request = {driver_id, race_id, grid, constructor_id}`
(any may be None; grid 0 = pit-lane start), `prefill_context` (display names) and bumps `prefill_version`.

`prediction.features.prefill(driver_id, race_id=None, grid=None, constructor_id=None) -> dict`:
```python
{
    "values": {feature: float},          # only the features that could be filled; the rest use the spec default
    "source": {feature: "data" | "chat" | "derived"},
    "race": {"id", "name", "year", "date", "circuit_id"} | None,
    "driver_name": str | None, "constructor_id": int | None, "constructor_name": str | None,
    "actual": {"position": int | None, "position_order": int, "podium": 0 | 1} | None,   # position None = not classified
    "teammate_grids": [float],           # to keep teammate_grid_diff consistent when the grid is edited
    "notes": [str],                      # shown above the form
}
```

`retrieval.graph.run_prediction_facts({driver_id, constructor_id, circuit_id, season, before_date})`
→ `[{name, label, cypher, params, rows, error?}]` (queries in `retrieval/templates.py: PREDICTION_FACTS`, all `< $before_date`).

`prediction.explain`: `build_context(result, info, facts, predictor) -> {text, top_up, top_down, zero_weight, effects,
probability, label}`, `explain(context, model) -> {text, model, model_id, error, latency_s, input_tokens, output_tokens}`
(error = "API connection error" with the fallback wording), `score_explanation(text, context) -> {named, fidelity_recall,
fidelity_precision, zero_weight_cited, unsupported_numbers, causal_words, words}`.

## 5. Log → `logs/turns.jsonl` (Member 4)

One JSON line per turn: `timestamp, message, intent, entities, template, cypher, params, rows, prompt, answer, model, latency_s, input_tokens, output_tokens, error`.
