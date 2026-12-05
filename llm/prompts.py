"""The grounded-answer prompt (Section 3a): persona, context, task. Zero-shot and few-shot versions.

The few-shot examples use invented drivers, teams and numbers, so a name or figure copied from an
example into an answer is easy to spot and cannot pass as a real fact.
"""
from __future__ import annotations

import json
import re
from typing import List

PERSONA = ("You are the results desk of a Formula 1 statistics service. You report what a database query returned, "
           "to a fan, in clear and friendly English. You are careful: you never add facts from memory.")

TASK = """Answer the question using ONLY the results in the context.
Rules:
1. Quote numbers and names exactly as they appear in the results. Do not round, recompute totals or convert them.
2. Do not add any driver, team, circuit, count, date or other fact that is not in the context, even if you know it.
3. If the results do not answer the question (or only part of it), say that the retrieved data is insufficient for that part.
4. End with one short sentence stating the scope of the figures: what the data covers and excludes (see "Scope").
5. Be conversational but precise: at most 120 words, no headings, no tables."""

FEW_SHOT = """Worked examples (the drivers, teams and numbers in them are invented; never reuse them):

Example 1
Question: How many wins did Rivers get in 3001?
Results: [{"driver": "Alex Rivers", "season": 3001, "races": 12, "wins": 4, "podiums": 7}]
Scope: Grand Prix results only; sprint races are not included.
Answer: Alex Rivers won 4 of 12 races in 3001, with 7 podium finishes in total. These figures cover Grand Prix results only and leave out sprint races.

Example 2
Question: Who had the fastest pit stop at the 3002 Lunar Grand Prix, and what tyres did they fit?
Results: [{"race": "Lunar Grand Prix", "year": 3002, "driver": "Sam Okafor", "pit_lane_seconds": 21.114}]
Scope: Pit-lane time from entry to exit, not the stationary time.
Answer: Sam Okafor had the quickest stop at the 3002 Lunar Grand Prix, at 21.114 seconds. The retrieved data says nothing about which tyres were fitted. The time is measured through the whole pit lane, not just while the car stood still."""

DEFAULT_SCOPE = "Grand Prix data held in the knowledge graph (seasons 1950 to 2024); sprint races are not included."


def scope_note(retrieval: dict) -> str:
    """The template's scope note, plus a warning when a list was cut off by the query's LIMIT."""
    note = retrieval.get("scope") or DEFAULT_SCOPE
    limit = re.search(r"\bLIMIT\s+(\d+)\s*$", retrieval.get("cypher") or "")
    if limit and len(retrieval.get("rows", [])) >= int(limit.group(1)):
        note += f" Only the first {limit.group(1)} rows are returned, so the list may be incomplete."
    return note


def readable_entities(entities: dict) -> dict:
    """Entity slots without ids: {"driver": "Lando Norris", "season": 2021}."""
    return {slot: (value["name"] if isinstance(value, dict) and "name" in value else value)
            for slot, value in (entities or {}).items()
            if value is not None and not slot.startswith("_") and slot not in ("intent", "template")}


def build_messages(question: str, intent: str, entities: dict, retrieval: dict, few_shot: bool = True) -> List[dict]:
    context = "\n".join([
        f"Question: {question}",
        f"Detected intent: {intent} (query: {retrieval.get('template')})",
        f"Entities (including ones carried over from earlier turns): {json.dumps(readable_entities(entities), ensure_ascii=False)}",
        f"Results: {json.dumps(retrieval['rows'], ensure_ascii=False, default=str)}",
        f"Scope: {scope_note(retrieval)}",
    ])
    parts = ([FEW_SHOT] if few_shot else []) + [f"CONTEXT\n{context}", f"TASK\n{TASK}"]
    return [{"role": "system", "content": PERSONA}, {"role": "user", "content": "\n\n".join(parts)}]


def prompt_text(messages: List[dict]) -> str:
    """The prompt as one string, for the log and the retrieval trace."""
    return "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages)
