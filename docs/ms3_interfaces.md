# Milestone 3: interfaces between the parts

Every part returns a plain dict with these keys, so the four parts can be built in parallel and joined in `app/`.
Change this file (and tell the team) before changing a format.

## 1. Preprocessing → `intent/` (Member 1)

```python
classify(message: str, cache: dict) -> {
    "intent": str,                  # one of INTENTS, "out_of_scope" or "podium_prediction"
    "confidence": float,            # similarity score or 1.0 for rules
    "method": "rules" | "embedding" | "llm",
    "entities": {                   # only the slots found in THIS message
        "driver": str | None,       # canonical id or full name from the graph
        "constructor": str | None,
        "circuit": str | None,
        "race": {"gp": str, "year": int} | None,
        "season": int | None,
        "year_range": [int, int] | None,
    },
    "needs_clarification": bool,
    "clarification_question": str | None,   # e.g. "Michael or Ralf Schumacher?"
}
```

The app merges `entities` into the session cache: a slot in the new message replaces the cached one, every other slot is kept.

## 2. Retrieval → `retrieval/` (Member 2)

```python
run_template(intent: str, params: dict) -> {
    "template": str,                # template name
    "cypher": str,                  # the query text (with $parameters)
    "params": dict,
    "rows": list[dict],             # named columns; [] = no data
    "is_graph": bool,               # True if nodes/edges were returned
    "nodes": list[dict],            # [{"id", "label", "props"}]
    "edges": list[dict],            # [{"source", "target", "type"}]
}
```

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
}
```

## 4. Prediction → `prediction/` (Member 2)

`prediction.predictor.PodiumPredictor().predict(row: dict) -> PredictionResult` (already implemented):
`score`, `probability` (calibrated), `label`, `threshold`, `features`, `shap_values`, `base_value`,
`top_positive`, `top_negative`.

Form fields, ranges and validation: `prediction/feature_spec.py`.

## 5. Log → `logs/turns.jsonl` (Member 4)

One JSON line per turn: `timestamp, message, intent, entities, template, cypher, params, rows, prompt, answer, model, latency_s, input_tokens, output_tokens, error`.
