"""Input preprocessing entry point (Section 1): intent + entities + clarification, per docs/ms3_interfaces.md.

    from intent.classifier import classify, update_cache
    cache = {}
    result = classify("How many podiums did Leclerc get in 2022?", cache)
    cache = update_cache(cache, result)          # the app keeps `cache` in the session
    result = classify("And in 2020?", cache)     # follow-up: keeps the intent and the driver, replaces the season

Steps for one message:
  1. Answer to a pending clarifying question ("Michael" after "Michael or Ralf Schumacher?").
  2. Entity extraction (intent/entities.py).
  3. Out of scope by rule (intent/rules.py), shared by both classifiers.
  4. Intent: rule-based (default) or embedding similarity, chosen with `method`.
  5. Follow-up: a message that names no intent keeps the cached intent (and template).
  6. Merge with the cache, pick the template variant, and ask for anything missing or ambiguous.

DEPLOYED_METHOD is the classifier the app uses; eval/eval_intent.py compares the two.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from intent.entities import fold, get_extractor
from intent.rules import classify_rules, out_of_scope_reason, variant_hint
from retrieval.templates import TEMPLATES

DEPLOYED_METHOD = "rules"
GRAPH_INTENTS = list(TEMPLATES)
SLOTS = ["driver", "driver_b", "constructor", "circuit", "race", "season", "year_range", "grid"]

FOLLOW_UP_CUE = re.compile(r"^\s*(and|what about|how about|same (for|with)|also|now|ok(ay)?|then|but|or)\b")
STOPWORDS = set("""a an the and or but what about how which who whom whose is was were are be been did do does
done has have had in at on of for to from with by his her their its he she they him them that this those these
same also now ok okay then year season please me tell show give again one ones there so just""".split())

QUESTIONS = {
    "driver_id": "Which driver do you mean?",
    "driver_a": "Which two drivers should I compare?",
    "driver_b": "Which driver should I compare them with?",
    "constructor_id": "Which team do you mean?",
    "circuit_id": "Which circuit do you mean?",
    "season": "Which season?",
    "year": "Which year?",
    "start_year": "Which years (for example 2014 to 2021)?",
    "end_year": "Which years (for example 2014 to 2021)?",
    "race_name or circuit_id": "Which race? Give the Grand Prix (or circuit) and the year.",
}


# ---- cache merge ------------------------------------------------------------------------------
def merge_entities(cached: dict, new: dict) -> dict:
    """Entities after this message: a slot the message names replaces the cached one, every other slot is kept.

    The time slot is one slot written three ways (season, year_range, race year): naming one replaces the
    others, and a bare year after a race question changes the race's year ("And in 2020?").
    A new circuit drops a cached race and a new race drops a cached circuit, so they never contradict.
    """
    merged = {slot: cached.get(slot) for slot in SLOTS}
    new = {k: v for k, v in new.items() if v is not None}
    if "race" in new:
        race = dict(new["race"])
        if race.get("year") is None:
            race["year"] = new.get("season") or merged.get("season") or (merged.get("race") or {}).get("year")
        merged["race"] = race
        if "circuit" not in new:
            merged["circuit"] = None
        merged["season"], merged["year_range"] = race.get("year"), None
    if "circuit" in new:
        merged["circuit"] = new["circuit"]
        if "race" not in new:
            merged["race"] = None
    if "season" in new:
        merged["season"], merged["year_range"] = new["season"], None
        if merged.get("race") and "race" not in new:
            merged["race"] = {**merged["race"], "year": new["season"]}
    if "year_range" in new:
        merged["year_range"], merged["season"] = new["year_range"], None
    for slot in ("driver", "driver_b", "constructor", "grid"):
        if slot in new:
            merged[slot] = new[slot]
    if "driver" in new and "driver_b" in new and "constructor" not in new:
        merged["constructor"] = None   # a new pair of drivers: the old team filter no longer applies
    return merged


def update_cache(cache: dict, result: dict) -> dict:
    """Session cache after a turn. Out-of-scope turns leave it unchanged (the brief: they do not clear it)."""
    if result["intent"] == "out_of_scope":
        return dict(cache)
    updated = {**cache, **merge_entities(cache, result["entities"])}
    if result["intent"] is not None:
        updated["intent"] = result["intent"]
        updated["template"] = result.get("template")
    updated["_pending"] = result.get("pending")
    updated["_asked"] = bool(result.get("needs_clarification"))   # the next message may be the answer to our question
    return updated


# ---- parameters for retrieval/graph.run_template ------------------------------------------------
def _race_lookup(entities: dict) -> Optional[dict]:
    """The race row (id, name, year, circuit) named by a GP + year, or by a circuit + year."""
    race, circuit = entities.get("race") or {}, entities.get("circuit") or {}
    year = race.get("year") or entities.get("season")
    if year is None:
        return None
    for row in get_extractor().races:
        if row["year"] == year and ((race.get("gp") and row["name"] == race["gp"]) or
                                    (not race.get("gp") and circuit.get("id") == row["circuit_id"])):
            return row
    return None


def candidate_params(entities: dict) -> Dict[str, object]:
    """Every template parameter that can be filled from the entities."""
    race, years = entities.get("race") or {}, entities.get("year_range")
    year = race.get("year") or entities.get("season")
    start, end = (years if years else (year, year)) if (years or year) else (None, None)
    circuit_id = (entities.get("circuit") or {}).get("id")
    if circuit_id is None and race.get("gp"):   # "his record at the British GP" -> the circuit of that race
        rows = [r for r in get_extractor().races if r["name"] == race["gp"] and (end is None or r["year"] <= end)]
        circuit_id = rows[-1]["circuit_id"] if rows else None
    return {
        "driver_id": (entities.get("driver") or {}).get("id"),
        "driver_a": (entities.get("driver") or {}).get("id"),
        "driver_b": (entities.get("driver_b") or {}).get("id"),
        "constructor_id": (entities.get("constructor") or {}).get("id"),
        "circuit_id": circuit_id,
        "race_name": race.get("gp"),
        "year": year,
        "season": year,
        "start_year": start,
        "end_year": end,
    }


def _requirements_met(variant: dict, params: dict) -> bool:
    one_of = variant.get("one_of", [])
    return all(params.get(p) is not None for p in variant["required"]) and (not one_of or any(params.get(p) is not None for p in one_of))


def choose_variant(intent: str, message: str, params: dict, cached_template: Optional[str] = None) -> dict:
    """The template the message asks for: a keyword hint, else the cached template, else the first one that fits."""
    variants = TEMPLATES[intent]
    by_name = {v["name"]: v for v in variants}
    hint = variant_hint(intent, message)
    if hint:
        return by_name[hint]
    if cached_template in by_name:
        return by_name[cached_template]
    # without a cue word, cue-only variants (career totals, drivers of a season) are not chosen
    usable = [v for v in variants if not v.get("hint_only")]
    return next((v for v in usable if _requirements_met(v, params)), usable[0])


def build_params(variant: dict, params: dict) -> Dict[str, object]:
    names = variant["required"] + variant.get("one_of", []) + variant.get("optional", [])
    built = {name: params.get(name) for name in names}
    if variant.get("one_of") and built.get("race_name") is not None:
        built["circuit_id"] = None            # a named Grand Prix decides the race; do not OR it with a circuit
    return built


def missing_slots(variant: dict, params: dict) -> List[str]:
    missing = [p for p in variant["required"] if params.get(p) is None]
    if variant.get("one_of") and not any(params.get(p) is not None for p in variant["one_of"]):
        missing.append(" or ".join(variant["one_of"]))
    return missing


# ---- the classifier ---------------------------------------------------------------------------------
# entity slot -> template parameters it fills (used to check that a follow-up fits the cached intent)
SLOT_PARAMS = {"driver": {"driver_id", "driver_a"}, "driver_b": {"driver_b"}, "constructor": {"constructor_id"},
               "circuit": {"circuit_id"}, "race": {"race_name", "year"}, "season": {"season", "year", "start_year"},
               "year_range": {"start_year", "end_year"}, "grid": set()}


def _fits_intent(intent: str, entities: dict) -> bool:
    """True if at least one slot named in the message is a parameter of some template of the intent."""
    if intent == "podium_prediction":
        return any(entities.get(s) is not None for s in ("driver", "race", "circuit", "season", "grid", "constructor"))
    used = {p for v in TEMPLATES[intent] for p in v["required"] + v.get("one_of", []) + v.get("optional", [])}
    return any(entities.get(slot) is not None and SLOT_PARAMS[slot] & used for slot in SLOT_PARAMS)


def _foreign_slots(intent: str, entities: dict) -> List[str]:
    """Slots named in the message that no template of the intent takes ("at Spielberg" after a driver-stats question)."""
    if intent == "podium_prediction":
        return []
    used = {p for v in TEMPLATES[intent] for p in v["required"] + v.get("one_of", []) + v.get("optional", [])}
    return [slot for slot in SLOT_PARAMS if entities.get(slot) is not None and not SLOT_PARAMS[slot] & used]


def _content_words(message: str, spans: list) -> List[str]:
    for start, end, _ in sorted(spans, reverse=True):
        message = message[:start] + " " + message[end:]
    return [w for w in re.findall(r"[a-z']+", fold(message)) if w not in STOPWORDS]


def _ambiguity_question(item: dict) -> str:
    names = [f"{c['name']} ({c['years'][0]}–{c['years'][1]})" for c in item["candidates"]]
    listed = ", ".join(names[:-1]) + " or " + names[-1]
    return f"'{item['mention']}' matches more than one driver: did you mean {listed}?"


def classify(message: str, cache: Optional[dict] = None, method: str = DEPLOYED_METHOD) -> dict:
    cache = cache or {}
    extractor = get_extractor()
    extracted = extractor.extract(message, cache)
    entities, ambiguous = extracted["entities"], extracted["ambiguous"]

    result = {"intent": None, "confidence": 0.0, "method": method, "entities": entities,
              "needs_clarification": False, "clarification_question": None,
              "follow_up": False, "template": None, "params": None, "missing": [], "pending": None,
              "reason": None, "scores": {}}

    # 1. the answer to a clarifying question about an ambiguous driver
    pending = cache.get("_pending")
    if pending and pending.get("candidates"):
        resolved = extractor.resolve_pending(message, pending["candidates"])
        if resolved:
            entities[pending["slot"]] = resolved
            ambiguous = [a for a in ambiguous if a["slot"] != pending["slot"]] + list(pending.get("queue") or [])

    # a bare forename naming another driver with the cached surname ("Damon" after an answer about Hill)
    if not (pending and pending.get("candidates")) and cache.get("driver") and not ambiguous \
            and not entities.get("driver") and len(_content_words(message, extracted["spans"])) <= 3:
        other = extractor.same_surname(message, cache["driver"]["id"])
        if other:
            entities["driver"] = other

    named = any(entities.get(s) is not None for s in ("driver", "driver_b", "constructor", "circuit", "race")) or bool(ambiguous)
    has_entities = named or ((entities.get("season") or entities.get("year_range")) is not None and bool(cache.get("intent")))

    # 2. out of scope by rule (never by similarity alone)
    reason = out_of_scope_reason(message, has_entities, in_conversation=bool(cache.get("intent")),
                                 answering=bool(cache.get("_asked")))
    if reason and not (pending and pending.get("candidates") and entities.get(pending["slot"])):
        result.update(intent="out_of_scope", confidence=1.0, method="rules", reason=reason)
        return result

    # 3. intent from the chosen classifier. An ambiguous name still counts as a driver for scoring.
    scoring = dict(entities)
    for item in ambiguous:
        scoring[item["slot"]] = {"id": None, "name": item["mention"]}
    if method == "rules":
        intent, scores = classify_rules(message, scoring, cached_driver=bool(cache.get("driver")))
        confidence = 1.0 if intent else 0.0
    elif method == "embedding":
        from intent.embedding import classify_embedding
        intent, confidence, scores = classify_embedding(message)
    else:
        raise ValueError(f"unknown method {method!r}")
    result["scores"] = {k: round(v, 3) for k, v in scores.items()}

    # 4. follow-up: a message that names no new intent keeps the cached one
    cached_intent = cache.get("intent") if cache.get("intent") in GRAPH_INTENTS + ["podium_prediction"] else None
    content = _content_words(message, extracted["spans"])
    # a reply to "did you mean Michael or Ralf?" names one of the candidates, or names someone else without asking
    # anything new; "Will Lewis Hamilton finish on the podium at ...?" is a new question, not an answer
    filled = entities.get(pending["slot"]) if pending and pending.get("candidates") else None
    candidate_ids = {c.get("id") for c in (pending or {}).get("candidates") or []}
    answered_pending = bool(filled and ((filled.get("id") if isinstance(filled, dict) else None) in candidate_ids
                                        or intent is None or intent == pending.get("intent")))
    is_follow_up = cached_intent and (answered_pending or (
        _fits_intent(cached_intent, scoring) and (
            (intent is None and not _foreign_slots(cached_intent, scoring))   # declined: no pattern / below score or margin
            or (FOLLOW_UP_CUE.search(fold(message)) and len(content) <= 2)
            or not content)))
    if is_follow_up:
        intent, confidence = (pending or {}).get("intent") or cached_intent, 1.0
        result["follow_up"] = True
    result["intent"], result["confidence"] = intent, round(float(confidence), 3)

    if intent is None:
        result.update(needs_clarification=True, clarification_question=(
            "I'm not sure what you're asking. I can answer questions about driver and team results, head-to-heads, "
            "race winners and circuits, qualifying and grid gains, pit stops and season history, or predict a podium. "
            "Could you rephrase?"))
        return result

    # 5. ambiguous driver names: ask, never guess
    if ambiguous:
        item = ambiguous[0]
        result.update(needs_clarification=True, clarification_question=_ambiguity_question(item),
                      pending={"slot": item["slot"], "candidates": item["candidates"], "intent": intent,
                               "template": cache.get("template") if result["follow_up"] else None,
                               "queue": ambiguous[1:]})      # a second ambiguous name is asked after this one
        return result

    merged = merge_entities(cache, entities)
    if intent == "podium_prediction":
        race = _race_lookup(merged)
        result["params"] = {"driver_id": (merged.get("driver") or {}).get("id"), "race_id": race["id"] if race else None,
                            "race": race, "grid": merged.get("grid"),
                            "constructor_id": (merged.get("constructor") or {}).get("id")}
        return result   # the prediction form opens with what was found; missing fields get gray defaults

    # 6. template variant and its parameters; ask for anything still missing
    params = candidate_params(merged)
    cached_template = cache.get("template") if result["follow_up"] else None
    if cached_template == "driver_career_stats" and entities.get("season"):
        cached_template = None          # "career podiums?" then "And in 2020?" -> that season, not the career
    variant = choose_variant(intent, message, params, cached_template)
    result["template"], result["params"] = variant["name"], build_params(variant, params)
    missing = missing_slots(variant, params)
    if missing:
        result.update(missing=missing, needs_clarification=True,
                      clarification_question=" ".join(dict.fromkeys(QUESTIONS.get(m, f"Please give the {m}.") for m in missing)))
    return result
