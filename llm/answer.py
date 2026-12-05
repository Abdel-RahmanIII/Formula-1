"""Grounded answers (Section 3), in the format of docs/ms3_interfaces.md.

    from llm.answer import answer, answer_many
    result = answer(question, intent, entities, retrieval, model="gpt-oss-120b", few_shot=True)

  * No rows -> NO_DATA, and no model is called, so nothing can fill the gap from memory.
  * Any failed call -> error = "API connection error" and answer = a direct reading of the rows.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import List

from llm.client import DEFAULT_MODELS, LLMError, call_llm
from llm.prompts import build_messages, prompt_text, scope_note

NO_DATA = "The knowledge graph has no data for that question."
API_ERROR = "API connection error"
REFUSAL = ("I can only answer questions about Formula 1 race results held in the knowledge graph "
           "(drivers, teams, circuits, races, qualifying, pit stops and seasons from 1950 to 2024).")


def refusal(reason: str | None = None) -> str:
    """The out-of-scope answer: fixed text, no retrieval and no model call."""
    if reason and reason.startswith("topic not in the knowledge graph"):
        return "The knowledge graph has no data on that topic. " + REFUSAL
    return REFUSAL


def _format_value(value) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) or "none"
    return "unknown" if value is None else str(value)


def read_rows(retrieval: dict) -> str:
    """The retrieved results in words, without any model: one line per row, then the scope."""
    rows = retrieval.get("rows") or []
    if not rows:
        return NO_DATA
    lines = ["- " + "; ".join(f"{column.replace('_', ' ')}: {_format_value(value)}" for column, value in row.items())
             for row in rows]
    return "\n".join(["From the knowledge graph:", *lines, f"Scope: {scope_note(retrieval)}"])


def answer(question: str, intent: str, entities: dict, retrieval: dict, model: str, few_shot: bool = True,
           retries: int = 1) -> dict:
    result = {"answer": NO_DATA, "model": model, "latency_s": 0.0, "input_tokens": 0, "output_tokens": 0,
              "prompt": "", "error": None, "debug": None}
    if not retrieval.get("rows"):
        return result
    messages = build_messages(question, intent, entities, retrieval, few_shot)
    result["prompt"] = prompt_text(messages)
    try:
        reply = call_llm(messages, model, retries=retries)
        result.update(answer=reply["text"], latency_s=reply["latency_s"],
                      input_tokens=reply["input_tokens"], output_tokens=reply["output_tokens"])
    except LLMError as error:
        result.update(answer=read_rows(retrieval), error=API_ERROR, debug=str(error))   # the UI shows only `error`
    return result


def answer_many(question: str, intent: str, entities: dict, retrieval: dict,
                models: List[str] = DEFAULT_MODELS, few_shot: bool = True) -> List[dict]:
    """The same question and rows to several models at once (the side-by-side view)."""
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        return list(pool.map(lambda m: answer(question, intent, entities, retrieval, m, few_shot), models))
