"""Automatic scoring of grounded answers (Section 6, "LLM comparison"). Deterministic: no model judges a model.

  * correctness: every gold fact the question asks for (the `ask` columns of eval/qa_set.csv, taken from the
    gold rows) appears in the answer. Numbers match by value (454.0 = "454"), drivers by full name or surname.
  * faithfulness: the answer has no count or name that is not in the context the model saw
    (question turns, entities, rows, scope note). Numbers: every number in the answer must occur in that
    context. Names: every driver, team, circuit or circuit location of the graph that the answer mentions
    must occur in that context.
  * example leak: the answer reuses something from the invented few-shot examples (a name, or a topic such as
    tyres that neither the question nor the context raised). Reported apart from faithfulness.

`ask` syntax: `podiums` (that column in every gold row), `driver[0]` (first row), `driver[position=1]`
(rows where position == 1). Several facts are separated by ";".
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from intent.entities import COMMON_WORD_SURNAMES, fold
from intent.rules import OUT_OF_SCOPE_TOPICS
from llm.prompts import FEW_SHOT as _FEW_SHOT_NOW
from llm.prompts_baseline import FEW_SHOT as _FEW_SHOT_BASELINE
FEW_SHOT = _FEW_SHOT_BASELINE + "\n" + _FEW_SHOT_NOW     # a leak of either version's example topics counts, so before and after compare

ROOT = Path(__file__).resolve().parents[1]

NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\w])")
NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero _ two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split()) if w != "_"}   # "one" is left out: "one of the", "one race"
NUMBER_WORD = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b")
EXAMPLE_NAMES = ["Alex Rivers", "Rivers", "Sam Okafor", "Okafor", "Lunar Grand Prix", "Lunar"]  # llm/prompts.FEW_SHOT


# ---- numbers ------------------------------------------------------------------------------------------
LIST_MARKER = re.compile(r"^[ \t]*(\d{1,2})\.\s+", re.M)   # "1. Lance Stroll" opening a line: a list number, not a fact


SPORT_NAME = re.compile(r"\bformula[\s-]*(1|one)\b", re.I)   # "Formula 1" is a name, not a figure


def numbers(text: str, words: bool = False) -> List[float]:
    text = SPORT_NAME.sub("Formula", text)
    markers = {m.start(1) for m in LIST_MARKER.finditer(text)}
    found = [float(m.group(1).replace(",", "") + (m.group(2) or "")) for m in NUMBER.finditer(text)
             if m.start() not in markers]
    if words:
        found += [float(NUMBER_WORDS[m.group(1)]) for m in NUMBER_WORD.finditer(text.lower())]
    return found


def topics(folded_text: str) -> set:
    """Out-of-graph topics named in a text, singular ("tyres" -> "tyre")."""
    return {m.group(0).rstrip("s") for m in OUT_OF_SCOPE_TOPICS.finditer(folded_text)}


def _has_number(value: float, pool: Iterable[float]) -> bool:
    return any(abs(value - p) < 1e-6 for p in pool)


# ---- names ---------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def name_lexicon() -> List[Tuple[re.Pattern, str]]:
    """(pattern on the accent-folded answer, folded name) for every driver, team, circuit and circuit town.

    Full names match in any case; single words (a surname, a one-word team or town) must be capitalised in the
    answer, so "march", "hill" or "brown" as ordinary words are not taken for names.
    """
    lookups = json.loads((ROOT / "state" / "lookups.json").read_text())
    names = set()
    for d in lookups["drivers"]:
        names.add(f"{d['forename']} {d['surname']}")
        if fold(d["surname"]) not in COMMON_WORD_SURNAMES and len(d["surname"]) > 2:
            names.add(d["surname"])
    names |= {c["name"] for c in lookups["constructors"]}
    names |= {c["name"] for c in lookups["circuits"]} | {c["location"] for c in lookups["circuits"]}
    names |= set(EXAMPLE_NAMES)
    lexicon = []
    for name in sorted(names, key=len, reverse=True):
        plain = _fold_keep_case(name)
        flags = re.I if " " in name else 0
        lexicon.append((re.compile(r"(?<![\w])" + re.escape(plain) + r"(?![\w])", flags), plain.lower()))
    return lexicon


def _fold_keep_case(text: str) -> str:
    """Accents removed, case kept (fold() also lower-cases)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def names_in(answer: str) -> List[str]:
    """Graph names mentioned in the answer, longest first; a name inside a longer match is not counted again."""
    text, found = _fold_keep_case(answer), []
    taken = [False] * len(text)
    for pattern, name in name_lexicon():
        for m in pattern.finditer(text):
            if not any(taken[m.start():m.end()]):
                found.append(name)
                taken[m.start():m.end()] = [True] * (m.end() - m.start())
    return found


# ---- facts ----------------------------------------------------------------------------------------------
def _rows_for(selector: Optional[str], rows: List[dict]) -> List[dict]:
    if selector is None:
        return rows
    if selector.isdigit():
        return rows[int(selector):int(selector) + 1]
    column, value = selector.split("=", 1)
    return [r for r in rows if str(r.get(column)) == value]


def gold_facts(ask: str, gold_rows: List[dict]) -> List[Tuple[str, object]]:
    """[(column, value)] the answer must contain."""
    facts = []
    for spec in filter(None, (s.strip() for s in (ask or "").split(";"))):
        m = re.fullmatch(r"(\w+)(?:\[(.+)\])?", spec)
        column, selector = m.group(1), m.group(2)
        for row in _rows_for(selector, gold_rows):
            values = row[column] if isinstance(row[column], list) else [row[column]]
            facts += [(column, v) for v in values]
    return facts


def fact_found(value, answer: str) -> bool:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        said = numbers(answer, words=True)
        said += [float(n) for word, n in (("once", 1), ("twice", 2)) if re.search(rf"\b{word}\b", answer, re.I)]
        return _has_number(float(value), said)       # "retired once" states 1 (fact matching only, not extra numbers)
    wanted, text = fold(str(value)), fold(answer)
    if wanted in text:
        return True
    surname = wanted.split()[-1] if " " in wanted else None   # a driver named by surname only
    return bool(surname and re.search(r"\b" + re.escape(surname) + r"\b", text))


# ---- scoring --------------------------------------------------------------------------------------------
def context_text(item: dict) -> str:
    pipeline = item["pipeline"]
    retrieval = pipeline["retrieval"] or {}
    from llm.prompts import readable_entities, scope_note
    parts = item["turns"] + [json.dumps(readable_entities(pipeline["cache"]), ensure_ascii=False),
                             json.dumps(retrieval.get("rows") or [], ensure_ascii=False, default=str),
                             scope_note(retrieval) if retrieval else ""]
    return "\n".join(parts)


def score_answer(item: dict, answer: str) -> dict:
    """Scores of one model answer to one snapshot item (an item whose pipeline outcome is "answer")."""
    context = context_text(item)
    rows = item["pipeline"]["retrieval"]["rows"]
    allowed_numbers = numbers(context, words=True) + [float(len(rows))]
    extra_numbers = [n for n in numbers(answer, words=True) if not _has_number(n, allowed_numbers)]
    folded_context = fold(context)
    extra_names = sorted({n for n in names_in(answer) if fold(n) not in folded_context})

    facts = gold_facts(item["ask"], item["gold"]["rows"]) if item["gold"] else []
    missing = [f"{column}={value}" for column, value in facts if not fact_found(value, answer)]

    context_topics = topics(folded_context)                   # e.g. "sprint" from a scope note is fine
    leaked_topics = sorted((topics(fold(answer)) & topics(fold(FEW_SHOT))) - context_topics)
    leaked_names = [n for n in names_in(answer) if n in {fold(e) for e in EXAMPLE_NAMES}]
    leak = sorted(set(leaked_topics + leaked_names))

    return {
        "n_facts": len(facts),
        "fact_recall": round(1 - len(missing) / len(facts), 3) if facts else None,
        "correct": (not missing) if facts else None,
        "missing_facts": "; ".join(missing),
        "faithful": not extra_numbers and not extra_names,
        "extra_numbers": "; ".join(f"{n:g}" for n in extra_numbers),
        "extra_names": "; ".join(extra_names),
        "leak": "; ".join(leak),
    }


def answer_stage(item: dict, scores: dict, error: Optional[str]) -> str:
    """Error-analysis stage of one answer: the first stage that failed (Section 6, "Error analysis")."""
    if item["pipeline_stage"] != "ok":
        return item["pipeline_stage"]                     # intent / entity: decided before the model
    if error:
        return "api_error"
    if not scores["faithful"]:
        return "hallucination"
    if scores["correct"] is False:
        return "misread"
    return "ok"
