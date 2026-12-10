"""Pre-race features for the prediction form (Section 4a), from the Milestone 1 feature table.

    from prediction.features import prefill
    info = prefill(driver_id=1, race_id=1110, grid=3)

artifacts/feature_table.csv.gz is written by prediction/export_features.py from the notebook's own feature code
(formula-1.ipynb, Task 12), so a value here is exactly the value the model was trained and tested with: every
history feature uses only races strictly before the scored race (shift(1) in the notebook).

Three cases:
  * the driver is in the race's entry list: the stored row (its 21 features) and the actual finish;
    a grid slot given in the chat replaces the stored one, and the grid-derived features follow it
    (front_row, pit_start, teammate_grid_diff from the teammates' stored slots);
  * the race is known but the driver did not enter it: the race context (round, field size) and the driver's
    and team's form computed here from the earlier rows, with the notebook's definitions; qualifying stays empty;
  * no race: the driver's form after their latest race in the data, labelled as such.
Features that cannot be filled are left out; the form shows them with the training-median default in gray.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "artifacts" / "feature_table.csv.gz"
LOOKUPS = ROOT / "state" / "lookups.json"
WINDOW = 5


@lru_cache(maxsize=1)
def feature_table() -> pd.DataFrame:
    if not TABLE.exists():
        raise FileNotFoundError(f"{TABLE.relative_to(ROOT)} is missing: run python prediction/export_features.py")
    table = pd.read_csv(TABLE, parse_dates=["date"])
    return table.sort_values(["date", "raceId", "driverId"]).reset_index(drop=True)


@lru_cache(maxsize=1)
def races() -> Dict[int, dict]:
    """raceId -> {id, name, year, date, circuit_id} from the graph lookups (state/lookups.json)."""
    rows = json.loads(LOOKUPS.read_text(encoding="utf-8"))["races"]
    return {int(r["id"]): r for r in rows}


def career_problem(driver_id: Optional[int], race: Optional[dict]) -> Optional[str]:
    """Why no prediction should be made for this driver in this race, or None. A driver whose career (first to last
    season in the graph) does not include the race's season gets no prediction: their "form" would come from races
    decades earlier and the model would score a car they never drove ("Senna at the 2023 Monaco GP")."""
    if driver_id is None or race is None:
        return None
    driver = next((d for d in json.loads(LOOKUPS.read_text(encoding="utf-8"))["drivers"] if d["id"] == driver_id), None)
    if not driver or driver.get("first_year") is None:
        return None
    first, last = int(driver["first_year"]), int(driver["last_year"])
    if first <= int(race["year"]) <= last:
        return None
    name = f"{driver['forename']} {driver['surname']}"
    span = f"in {first}" if first == last else f"from {first} to {last}"
    return (f"{name} raced in Formula 1 {span}, so there is no {race['year']} {race['name']} prediction to make: "
            f"the model only scores a driver in a season they raced. Pick a race from {name}'s career, or a "
            f"driver who raced in {race['year']}.")


def _num(value) -> Optional[float]:
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else float(value)


def with_grid(values: Dict[str, Optional[float]], grid: int, teammate_grids: List[float]) -> Dict[str, Optional[float]]:
    """Set the grid slot and the features that follow from it. grid 0 = pit-lane start (notebook DEC-010)."""
    out = dict(values)
    if grid == 0:
        out["pit_start"], out["grid"] = 1, None            # the slot behind the last car is filled in by prefill()
    else:
        out["pit_start"], out["grid"] = 0, float(grid)
    if out["grid"] is not None:
        out["front_row"] = int(out["grid"] in (1, 2))
        out["teammate_grid_diff"] = out["grid"] - float(np.mean(teammate_grids)) if teammate_grids else None
    return out


def _driver_form(history: pd.DataFrame, driver_id: int, circuit_id: Optional[int]) -> Dict[str, Optional[float]]:
    """Notebook add_driver_form on the earlier rows: last-5 podium rate and average finish, career podium rate,
    podium rate at this circuit."""
    rows = history[history["driverId"] == driver_id]
    if rows.empty:
        return {}
    last = rows.tail(WINDOW)
    out = {"driver_rolling_podium_rate_5": last["podium"].mean(),
           "driver_rolling_avg_finish_5": last["positionOrder"].mean(),
           "driver_career_podium_rate": rows["podium"].mean()}
    here = rows[rows["circuitId"] == circuit_id] if circuit_id is not None else rows.iloc[0:0]
    if not here.empty:
        out["circuit_historical_podium_rate"] = here["podium"].mean()
    return {k: _num(v) for k, v in out.items()}


def _constructor_form(history: pd.DataFrame, constructor_id: int) -> Dict[str, Optional[float]]:
    """Notebook add_constructor_form on the earlier rows: the team's last 5 races, all of its cars together."""
    team = history[history["constructorId"] == constructor_id]
    if team.empty:
        return {}
    last_races = team["raceId"].drop_duplicates().tail(WINDOW)
    rows = team[team["raceId"].isin(last_races)]
    awarded = history[history["raceId"].isin(last_races)]["points"].sum()
    return {"constructor_rolling_podium_rate_5": _num(rows["podium"].sum() / len(rows)),
            "constructor_rolling_points_5": _num(rows["points"].sum() / awarded) if awarded > 0 else None}


def prefill(driver_id: Optional[int], race_id: Optional[int] = None, grid: Optional[int] = None,
            constructor_id: Optional[int] = None) -> dict:
    """What the data says about this driver before this race.

    Returns {"values": {feature: value} (only the features that could be filled), "source": {feature: "data" |
    "chat" | "derived"}, "race": race row or None, "driver_name", "constructor_id", "constructor_name",
    "actual": {"position", "position_order", "podium"} or None, "teammate_grids": [...], "notes": [str]}.
    """
    table = feature_table()
    race = races().get(int(race_id)) if race_id is not None else None
    out = {"values": {}, "source": {}, "race": race, "driver_name": None, "constructor_id": constructor_id,
           "constructor_name": None, "actual": None, "teammate_grids": [], "notes": []}
    if driver_id is None:
        out["notes"].append("No driver named: every field starts from its default.")
        return out
    driver_rows = table[table["driverId"] == driver_id]
    if not driver_rows.empty:
        out["driver_name"] = driver_rows["driver_name"].iloc[0]

    entry = table[(table["raceId"] == race_id) & (table["driverId"] == driver_id)] if race is not None else table.iloc[0:0]
    if not entry.empty:                                           # case 1: the stored row
        row = entry.iloc[0]
        features = [c for c in table.columns if c in _feature_names()]
        out["values"] = {f: _num(row[f]) for f in features}
        out["values"] = {k: v for k, v in out["values"].items() if v is not None}
        out["source"] = {f: "data" for f in out["values"]}
        team_id = int(row["constructorId"]) if constructor_id is None else int(constructor_id)
        out["constructor_id"], out["constructor_name"] = team_id, row["constructor_name"]
        mates = table[(table["raceId"] == race_id) & (table["constructorId"] == row["constructorId"])
                      & (table["driverId"] != driver_id)]
        out["teammate_grids"] = [float(g) for g in mates["grid"]]
        out["actual"] = {"position": None if pd.isna(row["finish_position"]) else int(row["finish_position"]),
                         "position_order": int(row["positionOrder"]), "podium": int(row["podium"])}
        if constructor_id is not None and int(constructor_id) != int(row["constructorId"]):
            out["notes"].append(f"The data has this driver at {row['constructor_name']} in this race; the team you named "
                                "is ignored, because the team form features belong to the car actually raced.")
            out["constructor_id"] = int(row["constructorId"])
    elif race is not None:                                        # case 2: known race, driver not in its entry list
        date = pd.Timestamp(race["date"])
        history = table[table["date"] < date]
        entrants = table[table["raceId"] == race_id]
        team_id = constructor_id
        if team_id is None and not history[history["driverId"] == driver_id].empty:
            team_id = int(history[history["driverId"] == driver_id]["constructorId"].iloc[-1])
        out["constructor_id"] = team_id
        if not entrants.empty:
            out["values"].update({"round": float(entrants["round"].iloc[0]), "field_size": float(len(entrants) + 1)})
        out["values"].update(_driver_form(history, driver_id, race.get("circuit_id")))
        if team_id is not None:
            out["values"].update(_constructor_form(history, int(team_id)))
            mates = entrants[entrants["constructorId"] == team_id]
            out["teammate_grids"] = [float(g) for g in mates["grid"]]
            names = table[table["constructorId"] == team_id]["constructor_name"]
            out["constructor_name"] = names.iloc[0] if not names.empty else None
        out["values"] = {k: v for k, v in out["values"].items() if v is not None}
        out["source"] = {f: "data" for f in out["values"]}
        out["notes"].append("This driver is not in the race's entry list: form is computed from the races before it; "
                            "qualifying and standings are left at their defaults.")
    elif not driver_rows.empty:                                   # case 3: no race, latest form
        last = driver_rows.iloc[-1]
        team_id = int(last["constructorId"]) if constructor_id is None else int(constructor_id)
        out["constructor_id"] = team_id
        out["values"].update(_driver_form(table, driver_id, None))
        out["values"].update(_constructor_form(table, team_id))
        names = table[table["constructorId"] == team_id]["constructor_name"]
        out["constructor_name"] = names.iloc[0] if not names.empty else None
        out["values"] = {k: v for k, v in out["values"].items() if v is not None}
        out["source"] = {f: "data" for f in out["values"]}
        out["notes"].append(f"No race named: form as it stood after {out['driver_name']}'s latest race in the data "
                            f"({last['date']:%d %b %Y}).")

    if grid is not None:
        given = with_grid(out["values"], int(grid), out["teammate_grids"])
        if given["grid"] is None:                                 # pit-lane start: behind the last grid slot
            on_grid = table[(table["raceId"] == race_id) & (table["pit_start"] == 0) & (table["driverId"] != driver_id)]
            given["grid"] = float(on_grid["grid"].max() + 1) if not on_grid.empty else None
            given = {**with_grid(given, int(given["grid"]), out["teammate_grids"]), "pit_start": 1} \
                if given["grid"] is not None else given
        for name in ("grid", "pit_start", "front_row", "teammate_grid_diff"):
            if given.get(name) is not None:
                out["values"][name] = given[name]
                out["source"][name] = "chat" if name == "grid" else "derived"
            elif name == "teammate_grid_diff":
                out["values"].pop(name, None)
                out["source"].pop(name, None)
        if out["actual"] is not None and not entry.empty and int(entry.iloc[0]["grid"]) != int(grid or 0):
            out["notes"].append(f"Grid set to {'the pit lane' if grid == 0 else f'P{grid}'} from your message "
                                f"(the race was actually started from P{int(entry.iloc[0]['grid'])}).")
    return out


@lru_cache(maxsize=1)
def _feature_names() -> List[str]:
    return json.loads((ROOT / "artifacts" / "model_meta.json").read_text())["features"]


def race_label(race: Optional[dict]) -> str:
    return f"{race['year']} {race['name']}" if race else "—"
