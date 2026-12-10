"""Input design for the manual prediction form (Milestone 3, Section 4a).

One entry per model feature, in model order (artifacts/model_meta.json "features").
The Streamlit form reads this to build each input and to validate it.

Valid ranges and defaults come from the data, not by hand: artifacts/feature_ranges.json, written by
prediction/export_features.py from the notebook's modelling table.
    min / max   the smallest and largest value in the data, all seasons 1950-2024 (24,482 rows): a value outside
                it is refused. (Training alone would refuse real races: 2023-24 have rounds 22-24, training stops
                at 21. Beyond the training range the trees treat a value like the largest one they saw.)
    default     the median on the training seasons (<= 2019, 22,355 rows), shown in gray in the form
    typical     the 1st-99th percentile on the training seasons, shown in the help text so the user knows what is usual

optional=True means the field may be left empty: the value is passed to the model as NaN
(LightGBM routes missing values itself; do not impute). optional=False fields are refused when empty.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

RANGES_FILE = Path(__file__).resolve().parents[1] / "artifacts" / "feature_ranges.json"

FEATURE_SPEC: List[Dict] = [
    # ---- grid ---------------------------------------------------------------------
    dict(name="grid", label="Starting grid position", kind="int", min=1, max=24, default=10, unit="slot",
         optional=False, help="1 = pole position. A pit-lane start is entered with the 'Pit-lane start' box instead."),
    dict(name="pit_start", label="Pit-lane start", kind="bool", min=0, max=1, default=0, unit="",
         optional=False, help="Tick if the driver starts from the pit lane."),
    dict(name="front_row", label="Front row", kind="bool", min=0, max=1, default=0, unit="",
         optional=False, help="Derived: 1 if grid is 1 or 2. Filled automatically from the grid position."),
    dict(name="teammate_grid_diff", label="Grid gap to teammate", kind="float", min=-23, max=22, default=-1, unit="slots",
         optional=True, help="Own grid slot minus the teammates' average slot. Negative = starts ahead of the teammate."),
    # ---- qualifying -----------------------------------------------------------------
    dict(name="quali_position", label="Qualifying position", kind="int", min=1, max=24, default=10, unit="place",
         optional=True, help="Leave empty if the driver has no qualifying result."),
    dict(name="gap_to_pole", label="Gap to pole", kind="float", min=0.0, max=34.0, default=1.57, unit="% slower",
         optional=True, help="How much slower the driver's best qualifying lap was than pole, in percent."),
    dict(name="q3_reached", label="Reached Q3", kind="bool", min=0, max=1, default=1, unit="",
         optional=True, help="Only defined from 2006 (knockout qualifying). Leave empty if unknown."),
    dict(name="missing_quali_flag", label="No qualifying record", kind="bool", min=0, max=1, default=0, unit="",
         optional=False, help="Derived: 1 when the qualifying position is empty."),
    # ---- driver form ----------------------------------------------------------------
    dict(name="driver_rolling_podium_rate_5", label="Driver podium rate, last 5 races", kind="float", min=0.0, max=1.0,
         default=0.0, unit="share", optional=True, help="0.4 = 2 podiums in the last 5 races."),
    dict(name="driver_rolling_avg_finish_5", label="Driver average finish, last 5 races", kind="float", min=1.0, max=22.0,
         default=10.6, unit="place", optional=True, help="Average finishing position over the last 5 races."),
    dict(name="driver_career_podium_rate", label="Driver career podium rate", kind="float", min=0.0, max=1.0,
         default=0.085, unit="share", optional=True, help="Share of all earlier races that ended on the podium."),
    # ---- constructor form ------------------------------------------------------------
    dict(name="constructor_rolling_podium_rate_5", label="Team podium rate, last 5 races", kind="float", min=0.0, max=1.0,
         default=0.0, unit="share", optional=True, help="Podiums per car over the team's last 5 races."),
    dict(name="constructor_rolling_points_5", label="Team points share, last 5 races", kind="float", min=0.0, max=0.5,
         default=0.063, unit="share", optional=True, help="Team points as a share of all points awarded in those races."),
    # ---- standings -------------------------------------------------------------------
    dict(name="driver_pre_race_points", label="Driver points vs. leader", kind="float", min=0.0, max=1.0, default=0.17,
         unit="share of leader", optional=True, help="Championship points before this race divided by the leader's points."),
    dict(name="driver_pre_race_rank", label="Driver championship position", kind="int", min=1, max=27, default=9,
         unit="place", optional=True, help="Standing before this race. Empty in round 1."),
    dict(name="constructor_pre_race_points", label="Team points vs. leader", kind="float", min=0.0, max=1.0, default=0.196,
         unit="share of leader", optional=True, help="Constructors' points before this race divided by the leading team's."),
    dict(name="constructor_pre_race_rank", label="Team championship position", kind="int", min=1, max=12, default=5,
         unit="place", optional=True, help="Constructors' standing before this race. Empty in round 1."),
    # ---- context ---------------------------------------------------------------------
    dict(name="field_size", label="Number of starters", kind="int", min=18, max=24, default=22, unit="cars",
         optional=False, help="How many cars start the race."),
    dict(name="round", label="Round of the season", kind="int", min=1, max=24, default=10, unit="round",
         optional=False, help="1 = first race of the season."),
    dict(name="is_home_race", label="Home race", kind="bool", min=0, max=1, default=0, unit="",
         optional=False, help="1 if the race is in the driver's home country. (The model gives this no weight.)"),
    dict(name="circuit_historical_podium_rate", label="Driver podium rate at this circuit", kind="float", min=0.0, max=1.0,
         default=0.0, unit="share", optional=True, help="Share of the driver's earlier races here that ended on the podium. (The model gives this no weight.)"),
]


def _apply_data_ranges() -> str:
    """Overwrite the placeholder min/max/default above with the training-data statistics."""
    data = json.loads(RANGES_FILE.read_text(encoding="utf-8"))
    for spec in FEATURE_SPEC:
        stats = data["features"][spec["name"]]
        whole = spec["kind"] in ("int", "bool")
        # rounded outwards, so the most extreme real value is never refused (0.79745 -> 0.798, not 0.797)
        spec["min"] = int(stats["min"]) if whole else math.floor(stats["min"] * 1000) / 1000
        spec["max"] = int(stats["max"]) if whole else math.ceil(stats["max"] * 1000) / 1000
        spec["default"] = int(round(stats["median"])) if whole else round(stats["median"], 3)
        if spec["kind"] == "bool" and spec["optional"]:
            spec["default"] = None          # q3_reached: missing in 74% of training rows, so "unknown", not "no"
        spec["typical"] = (stats["p01"], stats["p99"])
        spec["missing_share"] = stats["missing_share"]
    return data["source"]


RANGES_SOURCE = _apply_data_ranges()
SPEC_BY_NAME: Dict[str, Dict] = {spec["name"]: spec for spec in FEATURE_SPEC}


def derive(values: Mapping[str, Optional[float]]) -> Dict[str, Optional[float]]:
    """Fill the derived fields so the user cannot enter contradictory values."""
    out = dict(values)
    grid = out.get("grid")
    if grid is not None and not _is_missing(grid):
        out["front_row"] = int(grid in (1, 2))
    out["missing_quali_flag"] = int(_is_missing(out.get("quali_position")))
    return out


def validate(values: Mapping[str, Optional[float]]) -> Tuple[Dict[str, float], List[str]]:
    """Return (clean values, error messages). If errors is non-empty, no prediction may be shown."""
    errors: List[str] = []
    clean: Dict[str, float] = {}
    for spec in FEATURE_SPEC:
        name, label = spec["name"], spec["label"]
        value = values.get(name)
        if _is_missing(value):
            if spec["optional"]:
                clean[name] = math.nan
                continue
            errors.append(f"{label} is required.")
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            errors.append(f"{label} must be a number.")
            continue
        if spec["kind"] in ("int", "bool") and not number.is_integer():
            errors.append(f"{label} must be a whole number.")
            continue
        if not spec["min"] <= number <= spec["max"]:
            unit = f" {spec['unit']}" if spec["unit"] else ""
            errors.append(f"{label} must be between {spec['min']} and {spec['max']}{unit} (got {value}).")
            continue
        clean[name] = number
    return clean, errors


def defaults() -> Dict[str, float]:
    return {spec["name"]: spec["default"] for spec in FEATURE_SPEC}


def _is_missing(value) -> bool:
    return value is None or value == "" or (isinstance(value, float) and math.isnan(value))
