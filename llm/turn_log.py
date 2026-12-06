"""One JSON line per turn and model in logs/turns.jsonl (Section 3b; git-ignored)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

LOG_PATH = Path(__file__).resolve().parents[1] / "logs" / "turns.jsonl"


def _model_id(model: Optional[str]) -> Optional[str]:
    from llm.client import MODELS
    return MODELS[model]["id"] if model in MODELS else None


def log_turn(message: str, classification: dict, entities: dict, retrieval: Optional[dict] = None,
             llm: Optional[dict] = None, path: Path = LOG_PATH) -> dict:
    """Append a turn. retrieval and llm are None for clarifications and refusals, which are logged too."""
    retrieval, llm = retrieval or {}, llm or {}
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "message": message, "intent": classification.get("intent"), "entities": entities,
        "template": retrieval.get("template"), "cypher": retrieval.get("cypher"), "params": retrieval.get("params"),
        "rows": retrieval.get("rows"),
        "prompt": llm.get("prompt"), "answer": llm.get("answer") or classification.get("clarification_question"),
        "model": llm.get("model"), "model_id": _model_id(llm.get("model")), "latency_s": llm.get("latency_s"), "input_tokens": llm.get("input_tokens"),
        "output_tokens": llm.get("output_tokens"), "error": llm.get("error"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    return record
