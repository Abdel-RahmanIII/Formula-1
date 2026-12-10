"""Rule-based intent classification (Section 1a): keyword and paraphrase patterns with weights.

Each intent has weighted regular expressions on the accent-folded, lower-case message. The score of an
intent is the sum of the weights of its patterns that match, plus small bonuses from the entities found
(two drivers suggest head_to_head, a driver and a circuit suggest driver_circuit_record). The highest
score wins; no pattern at all means "no intent named", which the classifier treats as a follow-up
(cached intent) or as out of scope.

The out-of-scope rules come first and are shared with the embedding classifier, so a message is never
marked out of scope by similarity alone:
  * F1 topics the graph has no data for (tyres, weather, salaries, penalties, fastest laps, sprints, ...),
  * messages with no Formula 1 entity and no Formula 1 word at all.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from intent.entities import fold

INTENT_PATTERNS: Dict[str, List[Tuple[str, float]]] = {
    "podium_prediction": [
        # prediction cues are distinctive, so each one outweighs any combination of question keywords
        (r"\b(predict\w*|forecast\w*|projection|estimate\w*)\b", 5.0),
        (r"\b(chances?|probability|odds|how likely|likel(y|ihood))\b", 5.0),
        (r"\b(will|would|could|can)\b.{0,60}\b(podium|top (3|three)|finish (in the )?top)\b", 5.0),
        (r"\bif\b.{0,30}\b(starts?|starting|qualif\w*|lines? up)\b", 5.0),
        # "Can Leclerc win the 2024 Monaco GP?": a question about an outcome still to come (the model answers for
        # a podium, and the chat says so); "won" (past) stays a race-facts question
        (r"\b(will|would|could|can)\b.{0,60}\bwin\b", 5.0),
        (r"\b(starting|starts?) (from |in |on )?(p\d{1,2}|pole|the pit ?lane|the front row|\d{1,2}(st|nd|rd|th))\b", 2.0),
        (r"\b(the model|classifier)\b", 2.0),
        (r"\bnext race\b", 1.0),
    ],
    "driver_season_stats": [
        (r"\b(points?|wins?|won|victor(y|ies)|podiums?|races?|starts|average finish\w*|finishing position)\b", 1.0),
        (r"\b(grands? prix|took part|take part|entered|appearances|on average|average|finish(ed)?|end(ed)? up)\b", 0.5),
        (r"\bhow many\b", 0.5),
        (r"\b(season|campaign|year)\b", 0.5),
        (r"\b(score|scored|scoring|rack(ed)? up|collect(ed)?|tally|haul)\b", 0.5),
    ],
    "driver_circuit_record": [
        (r"\b(record|history|track record|form|results?|wins?|won|podiums?|starts|average finish\w*)\b.{0,40}\b(at|in|around)\b", 1.0),
        (r"\b(at|around)\b.{0,30}\b(record|history)\b", 1.0),
        (r"\b(ever|career|before|until|up to|over the years|all[- ]time)\b", 0.3),
    ],
    "constructor_performance": [
        (r"\b(reliab\w*|finish(ing)? rate|classified)\b", 3.0),
        (r"\b(team|constructor|outfit|squad)\b", 0.5),
        (r"\bhow (did|well did|good was|strong was|reliable)\b", 0.5),
        (r"\b(points?|wins?|podiums?|perform\w*|results?)\b", 0.5),
    ],
    # retirements and finishing status: "retired", "DNF", "did not finish", "broke down" (a team asked about
    # these without a driver or a race is a reliability question, see score_intents)
    "retirements": [
        (r"\b(retire[ds]?|retiring|retirements?|dnfs?|did not finish|didn'?t finish|didnt finish|not finish(ed)?|fail(s|ed)? to finish|"
         r"never finished|broke down|breakdowns?|mechanical (failures?|problems?|issues?)|dropped out|pulled out|"
         r"(went|going) out|why did .{0,40}(stop|retire))\b", 3.5),
        (r"\b(reasons?|status|causes?)\b.{0,30}\b(retire\w*|dnfs?|not finish\w*|out)\b", 1.0),
    ],
    "head_to_head": [
        (r"\b(head[- ]to[- ]head|h2h|versus|vs\.?|against|compared?( to| with)?|comparison)\b", 2.5),
        (r"\b(ahead( of)?|beat|beaten|outscored?|outqualif\w*|outperform\w*|better than|in front of)\b", 2.5),
        (r"\b(teammates?|team[- ]mates?)\b", 1.5),
        (r"\b(or|and)\b", 0.2),
    ],
    "race_circuit_facts": [
        (r"\b(won|win|winner|victory|triumphed|took the (win|chequered flag|checkered flag)|first place)\b", 1.5),
        (r"\b(podium|top (3|three)|finished (first|second|third)|stood on|rostrum)\b", 1.2),
        (r"\b(where is|where'?s|located|location|which (city|country)|what country|in which country)\b", 3.0),
        (r"\b(how many (races|grands? prix|times)|races? (held|hosted|run|staged)|host(ed|s)?|staged|first (held|race)|last (held|race))\b", 2.5),
    ],
    "qualifying_grid": [
        (r"\b(pole( positions?)?|poles|pole[- ]sitters?)\b", 3.0),
        (r"\b(qualif\w*|q3|q2|q1|grid slots?|starting positions?)\b", 2.0),
        (r"\b(gained|gain|made up|climbed|places? (gained|up)|positions? gained|moved up|from the back|charged? through|overtook the most)\b", 3.0),
        (r"\b(grid)\b", 1.0),
    ],
    "pit_stops": [
        (r"\b(pit[- ]?stops?|pit[- ]?lane|pit|pitted|pits|stops?|box(ed)?|service)\b", 3.0),
        (r"\b(fastest|quickest|slowest|shortest|longest)\b", 0.5),
        (r"\b(strategy|strategies)\b", 1.5),
    ],
    "season_history": [
        (r"\b(championship|champion|title|standings|leader|led|leading|top(ped)? (of )?the (points )?table|points table|most points)\b", 2.5),
        (r"\b(changed|switch\w*|moved|swap\w*|joined|left|new team|transfer\w*|change of team|team changes?|line[- ]?ups?)\b.{0,30}\b(teams?|constructors?|between|from|to)?\b", 2.0),
        (r"\b(drivers? (who|that) changed|who moved|who switched)\b", 2.0),
        # drivers of a season: "Which drivers raced in 2021?", "Who drove for McLaren in 2020?", "the 2021 line-up"
        (r"\b(which|what|how many|list( the| all)?|all( the)?) drivers\b|\bwho (raced|drove|competed|was racing|were the drivers)\b"
         r"|\b(entry list|driver line[- ]?ups?|drivers (raced|competed|took part|were there))\b", 3.0),
    ],
}

# F1 topics the graph cannot answer: refused without a retrieval trace.
OUT_OF_SCOPE_TOPICS = re.compile(
    r"\b(tyres?|tires?|compounds?|weather|rain(ed|ing|y)?|temperature|salar(y|ies)|contracts?|net worth|paid|earn\w*|"
    r"sponsors?|power units?|engine suppliers?|horsepower|top speed|speed traps?|drs|overtak\w*|crash\w*|accidents?|"
    r"penalt\w*|safety cars?|red flags?|fastest laps?|lap records?|lap times?|sprints?|helmets?|girlfriend|wife|married|"
    r"born|birthday|age|how old|height|tall|nationality|budgets?|team principal|livery|liveries|chassis|fuel|tickets?|"
    r"merch\w*|stream\w*|tv|broadcast\w*|fantasy|video game|f1 game|ers|downforce|setup|telemetry|radio)\b")

# Words that make a message about Formula 1 even when no driver, team or circuit is named.
F1_WORDS = re.compile(
    r"\b(f1|formula (1|one)|grand prix|gp|race|races|raced|racing|driver|drivers|team|teams|constructors?|circuit|"
    r"track|season|seasons|championship|champion|title|standings|points table|podiums?|pole|qualifying|grid|pit|lap|laps|"
    r"most points|points (leaders?|tally|totals?)|scored the most)\b")
# Other sports and series: never Formula 1, even with "season", "points" or "champion" in the message.
OTHER_SPORTS = re.compile(
    r"\b(nba|nfl|nhl|mlb|fifa|uefa|world cup|premier league|la liga|champions league|super bowl|olympics?|"
    r"football|soccer|basketball|baseball|tennis|cricket|golf|rugby|hockey|boxing|ufc|"
    r"motogp|nascar|indycar|formula e|wec|wrc|rally)\b")

# Generic sports words: about F1 only inside a conversation that already has a topic ("How many wins?"),
# not on their own ("Who won the 2018 World Cup?").
SPORT_WORDS = re.compile(r"\b(win|wins|won|winner|points|victor(y|ies)|finish\w*|results?|record|stops?|"
                         r"retire[ds]?|retirements?|dnfs?|did not finish|didn'?t finish)\b")


def out_of_scope_reason(message: str, has_entities: bool, in_conversation: bool = False,
                        answering: bool = False) -> Optional[str]:
    """Why a message is out of scope by rule, or None. Shared by both classifiers.

    has_entities: a driver, team, circuit or race was named (a bare year only counts during a conversation).
    in_conversation: the session cache already has an intent.
    answering: the last turn was our clarifying question, so a bare reply ("Nico") is not "not about F1".
    """
    text = fold(message)
    if OTHER_SPORTS.search(text):
        return "not about Formula 1"
    m = OUT_OF_SCOPE_TOPICS.search(text)
    if m:
        return f"topic not in the knowledge graph: '{m.group(0)}'"
    if not answering and not has_entities and not F1_WORDS.search(text) \
            and not (in_conversation and SPORT_WORDS.search(text)):
        return "not about Formula 1"
    return None


def score_intents(message: str, entities: dict, cached_driver: bool = False) -> Dict[str, float]:
    """Score of each graph or prediction intent for this message (0 = no pattern matched).

    cached_driver: the session already has a driver, so "How many wins?" or "his points" can be about them.
    """
    text = fold(message)
    scores = {intent: sum(w for p, w in patterns if re.search(p, text)) for intent, patterns in INTENT_PATTERNS.items()}
    drivers = sum(1 for slot in ("driver", "driver_b") if entities.get(slot))
    pronoun = re.search(r"\b(he|his|him|she|her)\b", text)
    # a team named without a driver or "he/his" is a team question, even with a driver cached from before
    driver_available = drivers > 0 or pronoun or (cached_driver and not entities.get("constructor"))
    if drivers == 2:
        scores["head_to_head"] += 2.0
    elif scores["head_to_head"] < 2.5:
        scores["head_to_head"] = 0.0          # a comparison needs two drivers (or the word "teammate" + one)
    if drivers and entities.get("circuit") and not entities.get("race"):
        scores["driver_circuit_record"] += 2.5
    elif not (drivers and entities.get("circuit")):
        scores["driver_circuit_record"] = 0.0
    if scores["retirements"] > 0:
        if entities.get("constructor") and not drivers and not entities.get("race"):
            scores["constructor_performance"] += scores["retirements"]   # "How many Williams cars retired?": team reliability
            scores["retirements"] = 0.0
        elif not (driver_available or entities.get("race") or entities.get("circuit")):
            scores["retirements"] *= 0.3          # retirements of whom, or at which race?
    if not driver_available:
        scores["driver_season_stats"] *= 0.3   # driver stats without a driver are usually race or team questions
    if entities.get("constructor") and not drivers:
        scores["constructor_performance"] += 1.0
    if entities.get("race") or (entities.get("circuit") and not drivers):
        scores["race_circuit_facts"] += 0.5
    elif not (entities.get("race") or entities.get("circuit")):
        scores["race_circuit_facts"] *= 0.3   # race and circuit facts need a race or a circuit
    elif drivers:
        scores["race_circuit_facts"] *= 0.5   # a driver at a circuit is usually the driver's record there
    return scores


def classify_rules(message: str, entities: dict, cached_driver: bool = False) -> Tuple[Optional[str], Dict[str, float]]:
    """Best intent by rule score, or None if no pattern matched."""
    scores = score_intents(message, entities, cached_driver)
    best = max(scores, key=scores.get)
    return (best if scores[best] > 0 else None), scores


# ---- variant hints: which template of a multi-template intent the message asks for ------------------
VARIANT_HINTS: Dict[str, List[Tuple[str, str]]] = {
    "race_circuit_facts": [
        (r"\b(where is|where'?s|located|location|which (city|country)|what country|how many (races|grands? prix|times)|held|hosted|staged|first (held|race)|last (held|race))\b", "circuit_facts"),
        (r"\b(won|win|winner|podium|top (3|three)|first|second|third|finished)\b", "race_podium"),
    ],
    "qualifying_grid": [
        (r"\b(gained|gain|made up|climbed|places|positions gained|moved up|from the back|charged? through)\b", "grid_gains_in_race"),
        (r"\b(poles?|pole positions?|q3|q2|qualif\w*|average (grid|qualifying))\b", "driver_qualifying_record"),
    ],
    "pit_stops": [
        (r"\b(fastest|quickest|shortest|slowest|best)\b", "fastest_pit_stops"),
        (r"\b(how many|average|per race|number of|stops did|times did)\b", "stops_per_driver"),
    ],
    "driver_season_stats": [
        (r"\b(career|all[- ]time|ever|in total|overall|altogether|so far|in his career|in her career)\b", "driver_career_stats"),
    ],
    "season_history": [
        (r"\b(changed|switch\w*|moved|swap\w*|joined|left|new team|transfer\w*|change of team|team changes?)\b", "team_changes"),
        (r"\b(which|what|how many|list( the| all)?|all( the)?) drivers\b|\bwho (raced|drove|competed|was racing|were the drivers)\b"
         r"|\b(entry list|driver line[- ]?ups?|drivers (raced|competed|took part|were there))\b", "season_drivers"),
        (r"\b(championship|champion|title|standings|leader|led|leading|most points|points)\b", "season_points_leaders"),
    ],
}


def variant_hint(intent: str, message: str) -> Optional[str]:
    text = fold(message)
    for pattern, variant in VARIANT_HINTS.get(intent, []):
        if re.search(pattern, text):
            return variant
    return None
