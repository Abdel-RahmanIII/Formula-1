"""Entity extraction (Section 1b): drivers, constructors, circuits, races, seasons and year ranges.

    from intent.entities import extract
    extract("How many wins did Hamilton have at Silverstone before 2020?")

Names come from the graph (intent/lookups.py), plus the hand-written aliases below
(compact team names such as "redbull" or "mercedes amg", cities and track nicknames).

Matching works on accent-folded lower-case text, longest phrase first, so "Red Bull Ring" is a circuit
and not the team, and "Enzo e Dino Ferrari" is Imola and not Ferrari. When the same phrase is both a
team and a surname ("McLaren", "Williams"), the team wins unless the driver's forename is given.

A surname shared by several drivers is resolved with the years in the message (only drivers who raced
in those years are kept) and then with the driver already in the session cache. If more than one
candidate is left, the result lists them and the classifier asks the user instead of guessing.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from intent.lookups import load

# ---- hand-written aliases (ids from the graph, see state/lookups.json) ----------------------------
CONSTRUCTOR_ALIASES: Dict[str, int] = {
    "redbull": 9, "red bull racing": 9, "rbr": 9,
    "mercedes amg": 131, "mercedes-amg": 131, "merc": 131, "amg": 131,
    "scuderia ferrari": 6,
    "alpine": 214, "aston": 117, "amr": 117, "haas": 210,
    "alpha tauri": 213, "tororosso": 5, "toro roso": 5,
    "vcarb": 215, "visa cash app rb": 215, "racing bulls": 215, "rb": 215,
    "kick sauber": 15, "stake": 15, "alfa": 51,
}

CIRCUIT_ALIASES: Dict[str, int] = {
    "interlagos": 18, "sao paulo": 18, "spa": 13, "spa-francorchamps": 13, "silverstone": 9, "monza": 14,
    "imola": 21, "suzuka": 22, "monaco": 6, "monte carlo": 6, "monte-carlo": 6, "melbourne": 1, "albert park": 1,
    "montreal": 7, "baku": 73, "jeddah": 77, "lusail": 78, "losail": 78, "qatar": 78, "cota": 69, "austin": 69,
    "yas marina": 24, "abu dhabi": 24, "sakhir": 3, "bahrain": 3, "red bull ring": 70, "spielberg": 70,
    "zandvoort": 39, "hungaroring": 11, "budapest": 11, "hockenheim": 10, "nurburgring": 20, "catalunya": 4,
    "barcelona": 4, "montmelo": 4, "paul ricard": 34, "le castellet": 34, "marina bay": 15, "singapore": 15,
    "sepang": 2, "shanghai": 17, "istanbul": 5, "portimao": 75, "algarve": 75, "mugello": 76, "sochi": 71,
    "miami": 79, "las vegas": 80, "mexico city": 32, "hermanos rodriguez": 32, "estoril": 27, "magny cours": 8,
    "magny-cours": 8, "kyalami": 30, "jerez": 26, "valencia": 12, "indianapolis": 19, "fuji": 16, "adelaide": 29,
    "buddh": 68, "yeongam": 35, "watkins glen": 46, "brands hatch": 38, "zolder": 40, "aintree": 58,
    "jarama": 45, "dijon": 41, "long beach": 43, "detroit": 37, "phoenix": 33, "donington": 31, "reims": 55,
    "rouen": 53, "pescara": 65, "bremgarten": 66, "anderstorp": 47, "mosport": 48, "zeltweg": 57, "avus": 61,
    "sebring": 63, "le mans": 54, "montjuic": 49, "pedralbes": 67, "okayama": 28, "dallas": 42,
}

# Grand Prix name -> other ways of saying the country part ("Italy GP", "British GP", "UK Grand Prix")
GP_COUNTRY_ALIASES: Dict[str, List[str]] = {
    "Italian": ["italy"], "German": ["germany"], "British": ["britain", "great britain", "uk", "english"],
    "Spanish": ["spain"], "French": ["france"], "Belgian": ["belgium"], "Hungarian": ["hungary"],
    "Austrian": ["austria"], "Dutch": ["netherlands", "holland"], "Japanese": ["japan"], "Chinese": ["china"],
    "Australian": ["australia"], "Brazilian": ["brazil"], "Canadian": ["canada"], "Mexican": ["mexico"],
    "Saudi Arabian": ["saudi", "saudi arabia"], "Azerbaijan": ["azerbaijani"], "Russian": ["russia"],
    "Turkish": ["turkey"], "Portuguese": ["portugal"], "Malaysian": ["malaysia"], "Korean": ["korea"],
    "Indian": ["india"], "United States": ["us", "usa", "american", "united states of america"],
    "Argentine": ["argentina", "argentinian"], "South African": ["south africa"], "Swiss": ["switzerland"],
    "Swedish": ["sweden"], "Moroccan": ["morocco"], "São Paulo": ["sao paulo"], "Emilia Romagna": ["emilia-romagna"],
}

# Renamed races: the name the graph uses depends on the year (the brief's example "Brazil GP" in 2022 is "São Paulo")
GP_RENAMES: List[Tuple[str, str, int]] = [   # (name asked, name in the graph, from year)
    ("Brazilian Grand Prix", "São Paulo Grand Prix", 2021),
    ("Mexican Grand Prix", "Mexico City Grand Prix", 2021),
]

# Surnames that are also ordinary words in a question: lower-case "driver" or "speed" is not a driver.
# They are matched only when written with a capital letter, or as a full name.
COMMON_WORD_SURNAMES = {
    "driver", "said", "speed", "force", "pace", "may", "south", "cross", "green", "martin", "ball", "love",
    "lovely", "hall", "stuck", "mass", "grim", "sharp", "rose", "gene", "jean", "ide", "pic", "pon", "miles",
    "palm", "berg", "ward", "craft", "courage", "gaze", "gamble", "prophet", "duke", "drake", "fry", "bell",
    "hunt", "turner", "walker", "lewis", "george", "james", "simon", "oliver", "duncan", "carter", "monarch",
    "cannon", "piper", "tingle", "trimmer", "fisher", "binder", "crook", "brown", "hill", "power",
}

YEAR = r"(19[5-9]\d|20\d\d)"
_ORDINAL = r"(?:st|nd|rd|th)?"


def fold(text: str) -> str:
    """Lower case without accents: 'Pérez' -> 'perez', 'Räikkönen' -> 'raikkonen'."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _fold_with_offsets(text: str) -> Tuple[str, List[int]]:
    """Folded text and, for each folded character, the index of the original character it came from."""
    out, offsets = [], []
    for i, ch in enumerate(text):
        for f in fold(ch):
            out.append(f)
            offsets.append(i)
    return "".join(out), offsets


class EntityExtractor:
    def __init__(self, tables: Optional[dict] = None):
        tables = tables or load()
        self.drivers = {d["id"]: d for d in tables["drivers"]}
        self.constructors = {c["id"]: c for c in tables["constructors"]}
        self.circuits = {c["id"]: c for c in tables["circuits"]}
        self.races = tables["races"]
        years = [r["year"] for r in self.races]
        self.min_year, self.max_year = min(years), max(years)
        self.gp_years: Dict[str, set] = {}
        for race in self.races:
            self.gp_years.setdefault(race["name"], set()).add(race["year"])

        # phrase -> list of (priority, kind, payload); a lower priority number wins on the same phrase
        self.phrases: Dict[str, List[tuple]] = {}
        for name in self.gp_years:
            stem = name.replace(" Grand Prix", "")
            variants = {fold(name)} if stem == name else {fold(stem) + " grand prix", fold(stem) + " gp"}
            for alias in GP_COUNTRY_ALIASES.get(stem, []):
                variants |= {alias + " grand prix", alias + " gp"}
            for v in variants:
                self._add(v, 0, "race", name)
            for alias in [fold(stem)] + GP_COUNTRY_ALIASES.get(stem, []):
                if " " in alias or len(alias) > 3:   # "Brazil 2022", "in Italy in 2021": a race only when a year is given
                    self._add(alias, 5, "country", name)
        for cid, c in self.circuits.items():
            self._add(fold(c["name"]), 1, "circuit", cid)
        for alias, cid in CIRCUIT_ALIASES.items():
            self._add(alias, 1, "circuit", cid)
        for cid, c in self.constructors.items():
            self._add(fold(c["name"]), 2, "constructor", cid)
        for alias, cid in CONSTRUCTOR_ALIASES.items():
            self._add(alias, 2, "constructor", cid)
        for did, d in self.drivers.items():
            self._add(fold(f"{d['forename']} {d['surname']}"), 3, "driver", did)
            self._add(fold(d["surname"]), 4, "surname", did)

        alternatives = sorted(self.phrases, key=len, reverse=True)
        self.pattern = re.compile(r"(?<![a-z0-9])(?:" + "|".join(map(re.escape, alternatives)) + r")(?![a-z0-9])")
        self.codes = {d["code"]: did for did, d in self.drivers.items() if d.get("code") and re.fullmatch(r"[A-Z]{3}", str(d["code"]))}

    def _add(self, phrase: str, priority: int, kind: str, payload) -> None:
        phrase = phrase.strip()
        if phrase:
            entry = (priority, kind, payload)
            if entry not in self.phrases.setdefault(phrase, []):
                self.phrases[phrase].append(entry)

    # ---- helpers ------------------------------------------------------------------------------
    def driver_name(self, did: int) -> str:
        d = self.drivers[did]
        return f"{d['forename']} {d['surname']}"

    def driver_ref(self, did: int) -> dict:
        return {"id": did, "name": self.driver_name(did)}

    def candidate(self, did: int) -> dict:
        d = self.drivers[did]
        return {"id": did, "name": self.driver_name(did), "years": [d["first_year"], d["last_year"]]}

    COMPARISON = re.compile(r"\b(vs\.?|versus|compare[ds]?|comparing|against|beat|beaten|than|head to head)\b")

    def _prefer_driver(self, entries: list, match, text: str, season, year_range) -> bool:
        """A name that is both a team and a surname ("Prost", "McLaren", "Brabham", "Williams"): the driver when
        the years asked fit the driver but not the team ("Senna vs Prost in 1989": the Prost team ran 1997-2001),
        or when it is compared with another driver ("Senna vs Prost")."""
        years = (season, season) if season else tuple(year_range) if year_range else None
        if years:
            team = any(self._team_active(p, years) for _, k, p in entries if k == "constructor")
            driver = any(self._active(p, years) for _, k, p in entries if k == "surname")
            if driver != team:
                return driver
        before, after = text[max(0, match.start() - 16):match.start()], text[match.end():match.end() + 12]
        if re.search(r"\b(at|for|with|in|of|from|by|driving)\s+(the\s+)?$", before):
            return False                      # "... at McLaren": the team
        participant = re.search(r"\b(vs\.?|versus|against|than|compare|comparing|and|or|beat|between)\s+(the\s+)?$", before) \
            or re.match(r"\s*(vs\.?|versus|against|and|or|,)(\s|$)", after)
        if participant and self.COMPARISON.search(text):
            others = [o for o in self.pattern.finditer(text) if o.span() != match.span()
                      and {k for _, k, _ in self.phrases[o.group(0)]} & {"driver", "surname"}
                      and "constructor" not in {k for _, k, _ in self.phrases[o.group(0)]}]
            return bool(others)
        return False

    def same_surname(self, message: str, did: int) -> Optional[dict]:
        """A bare forename after an answer about a driver: "Damon" after Hill -> Damon Hill (a different Hill)."""
        surname, text = fold(self.drivers[did]["surname"]), fold(message)
        hits = [i for i, d in self.drivers.items() if fold(d["surname"]) == surname
                and re.search(rf"\b{re.escape(fold(d['forename'].split()[0]))}\b", text)]
        return self.driver_ref(hits[0]) if len(hits) == 1 else None

    def constructor_for_years(self, cid: int, season: Optional[int], year_range: Optional[list]) -> int:
        """The team of that name that raced in the years asked: "Lotus" in 1963-1968 is "Team Lotus", not the
        2010-2011 "Lotus". Kept as is when it raced then, when no years are given, or when no other team fits."""
        years = (season, season) if season else tuple(year_range) if year_range else None
        if years is None or self._team_active(cid, years):
            return cid
        word = fold(self.constructors[cid]["name"])
        others = [c for c in self.constructors.values() if c["id"] != cid and self._team_active(c["id"], years)
                  and re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", fold(c["name"]))]
        if not others:
            return cid
        # a works team ("Team Lotus") before a chassis-engine entry ("Lotus-Climax"), then the longest-running one
        others.sort(key=lambda c: ("-" in c["name"], -((c["last_year"] or 0) - (c["first_year"] or 0))))
        return others[0]["id"]

    def _team_active(self, cid: int, years: Tuple[int, int]) -> bool:
        c = self.constructors[cid]
        return c.get("first_year") is not None and c["first_year"] <= years[1] and c["last_year"] >= years[0]

    def _active(self, did: int, years: Optional[Tuple[int, int]]) -> bool:
        if years is None:
            return True
        d = self.drivers[did]
        return d["first_year"] is not None and d["first_year"] <= years[1] and d["last_year"] >= years[0]

    def canonical_gp(self, gp: str, year: Optional[int]) -> str:
        for asked, renamed, from_year in GP_RENAMES:
            if year is not None and gp == asked and year >= from_year and year in self.gp_years.get(renamed, set()):
                return renamed
        return gp

    # ---- years --------------------------------------------------------------------------------
    def _years(self, text: str) -> Tuple[Optional[int], Optional[List[int]], List[Tuple[int, int]]]:
        """(single season, year range, spans used). Ranges: 'between A and B', 'A-B', 'before/until/since/after A'."""
        spans: List[Tuple[int, int]] = []
        year_range: Optional[List[int]] = None
        rules = [
            (rf"\b(?:between|from)\s+{YEAR}\s+(?:and|to|until|till|through)\s+{YEAR}\b", lambda a, b: [int(a), int(b)]),
            (rf"\b{YEAR}\s*(?:-|–|to|through)\s*{YEAR}\b", lambda a, b: [int(a), int(b)]),
            (rf"\b(?:before|prior to|earlier than)\s+{YEAR}\b", lambda a: [self.min_year, int(a) - 1]),
            (rf"\b(?:until|up to|till|through|by)\s+{YEAR}\b", lambda a: [self.min_year, int(a)]),
            (rf"\b(?:since|from)\s+{YEAR}\b", lambda a: [int(a), self.max_year]),
            (rf"\b(?:after|later than)\s+{YEAR}\b", lambda a: [int(a) + 1, self.max_year]),
        ]
        for regex, build in rules:
            m = re.search(regex, text)
            if m:
                year_range = sorted(build(*m.groups()))
                spans.append(m.span())
                break
        rest = [(int(m.group(1)), m.span()) for m in re.finditer(rf"\b{YEAR}\b", text)
                if not any(s <= m.start() < e for s, e in spans)]
        season = None
        if year_range is None and len({y for y, _ in rest}) >= 2:   # "in 2019 and 2021"
            ys = sorted({y for y, _ in rest})
            year_range = [ys[0], ys[-1]]
        elif rest:
            season = rest[0][0]
        spans += [span for _, span in rest]
        return season, year_range, spans

    # ---- main entry point ---------------------------------------------------------------------
    def extract(self, message: str, cache: Optional[dict] = None) -> dict:
        """Entities named in this message.

        Returns {"entities": {...}, "ambiguous": [{"slot", "mention", "candidates"}], "spans": [(start, end, kind)]}
        Entity values: driver/driver_b/constructor/circuit = {"id", "name"}; race = {"gp", "year"};
        season = int; year_range = [int, int]; grid = int (podium prediction only).
        """
        cache = cache or {}
        text, offsets = _fold_with_offsets(message)
        season, year_range, year_spans = self._years(text)

        found: List[tuple] = []   # (start, end, kind, payloads)
        for m in self.pattern.finditer(text):
            entries = sorted(self.phrases[m.group(0)])
            if {"constructor", "surname"} <= {k for _, k, _ in entries} and self._prefer_driver(entries, m, text, season, year_range):
                entries = [e for e in entries if e[1] == "surname"]
            best = entries[0][0]
            kinds = [(k, p) for prio, k, p in entries if prio == best]
            kind = kinds[0][0]
            if kind == "surname":
                original = message[offsets[m.start()]: offsets[m.end() - 1] + 1]
                if m.group(0) in COMMON_WORD_SURNAMES and not original[:1].isupper():
                    continue
            found.append((m.start(), m.end(), kind, [p for _, p in kinds]))

        for m in re.finditer(r"\b[A-Z]{3}\b", message):   # three-letter driver codes: VER, HAM, LEC
            if m.group(0) in self.codes and not any(s <= m.start() < e for s, e, *_ in found):
                found.append((m.start(), m.end(), "driver", [self.codes[m.group(0)]]))
        found.sort()

        entities: Dict[str, object] = {"driver": None, "driver_b": None, "constructor": None, "circuit": None,
                                       "race": None, "season": season, "year_range": year_range}
        ambiguous: List[dict] = []

        race_mention = next((f for f in found if f[2] == "race"), None)
        if race_mention is None and season is not None and not any(f[2] == "circuit" for f in found):
            race_mention = next((f for f in found if f[2] == "country"), None)
        if race_mention:
            race_year = season
            entities["race"] = {"gp": self.canonical_gp(race_mention[3][0], race_year), "year": race_year}
            if race_year is not None:
                entities["season"] = None   # the year belongs to the race
        circuit = next((f for f in found if f[2] == "circuit"), None)
        if circuit:
            cid = circuit[3][0]
            entities["circuit"] = {"id": cid, "name": self.circuits[cid]["name"]}
        constructor = next((f for f in found if f[2] == "constructor"), None)
        if constructor:
            cid = self.constructor_for_years(constructor[3][0], season, year_range)
            entities["constructor"] = {"id": cid, "name": self.constructors[cid]["name"]}

        context_years: Optional[Tuple[int, int]] = None
        year = season or (entities["race"] or {}).get("year")
        if year is not None:
            context_years = (year, year)
        elif year_range is not None:
            context_years = tuple(year_range)

        driver_slots = ["driver", "driver_b"]
        mentions = [f for f in found if f[2] in ("driver", "surname")]
        seen: List[int] = []
        for start, end, kind, ids in mentions:
            if not driver_slots:
                break
            ids = [i for i in ids if i not in seen]
            if not ids:
                continue
            if len(ids) > 1:
                active = [i for i in ids if self._active(i, context_years)]
                ids = active or ids
            if len(ids) > 1:
                cached = (cache.get("driver") or {}).get("id")
                if cached in ids:
                    ids = [cached]
            slot = driver_slots.pop(0)
            if len(ids) == 1:
                entities[slot] = self.driver_ref(ids[0])
                seen.append(ids[0])
            else:
                ambiguous.append({"slot": slot, "mention": message[offsets[start]: offsets[end - 1] + 1],
                                  "candidates": [self.candidate(i) for i in sorted(ids, key=lambda i: -(self.drivers[i]["last_year"] or 0))]})

        grid = None
        if re.search(r"\b(?:from|on|starting on|start on|starts on|started on|takes?|took|in) (?:the )?pole\b|\bpole[- ]sitter\b|\bfrom p1\b", text):
            grid = 1
        m = re.search(rf"\b(?:grid|starting|starts|start|started|from|qualified|qualifies|qualifying)\s+(?:on\s+|in\s+|from\s+)?(?:the\s+grid\s+)?(?:p|position\s*|slot\s*|place\s*)?(\d{{1,2}}){_ORDINAL}\b(?!\s*(?:races?|points|wins|podiums|laps|seasons|years))", text)
        m = m or re.search(rf"\b(\d{{1,2}}){_ORDINAL}\s+on\s+the\s+grid\b", text)
        if grid is None and m and 1 <= int(m.group(1)) <= 30:
            grid = int(m.group(1))
        entities["grid"] = grid

        return {"entities": entities, "ambiguous": ambiguous,
                "spans": [(offsets[s], offsets[e - 1] + 1, k) for s, e, k, _ in found]
                         + [(offsets[s], offsets[e - 1] + 1, "year") for s, e in year_spans]}

    def resolve_pending(self, message: str, candidates: List[dict]) -> Optional[dict]:
        """Answer to a clarifying question: pick the candidate whose forename, full name or years the message names."""
        text = fold(message)
        hits = [c for c in candidates if re.search(rf"\b{re.escape(fold(c['name'].split()[0]))}\b", text)
                or fold(c["name"]) in text]
        if len(hits) == 1:
            return {"id": hits[0]["id"], "name": hits[0]["name"]}
        years = [int(y) for y in re.findall(rf"\b{YEAR}\b", text)]
        if years:
            hits = [c for c in candidates if c["years"][0] is not None and c["years"][0] <= years[0] <= c["years"][1]]
            if len(hits) == 1:
                return {"id": hits[0]["id"], "name": hits[0]["name"]}
        m = re.fullmatch(r"\s*(?:the\s+)?(first|second|third|1|2|3)(?:st|nd|rd)?\s*(?:one)?\s*[.!]?\s*", text)
        if m:
            index = {"first": 0, "second": 1, "third": 2, "1": 0, "2": 1, "3": 2}[m.group(1)]
            if index < len(candidates):
                return {"id": candidates[index]["id"], "name": candidates[index]["name"]}
        return None


@lru_cache(maxsize=1)
def get_extractor() -> EntityExtractor:
    return EntityExtractor()


def extract(message: str, cache: Optional[dict] = None) -> dict:
    return get_extractor().extract(message, cache)
