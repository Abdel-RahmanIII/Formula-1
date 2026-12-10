"""Parameterised Cypher templates for the Milestone 3 intents (Section 2).

Built on the Milestone 2 schema (docs/graph_schema.md); no label or relationship is renamed:
    (Result)-[:BY_DRIVER]->(Driver)          (Result)-[:FOR_CONSTRUCTOR]->(Constructor)
    (Result)-[:FOR_RACE]->(Race)             (Result)-[:HAS_STATUS]->(Status)
    (Qualifying)-[:BY_DRIVER|FOR_CONSTRUCTOR|FOR_RACE]->(...)
    (PitStop)-[:BY_DRIVER|FOR_RACE]->(...)
    (Race)-[:AT_CIRCUIT]->(Circuit)          (Race)-[:IN_SEASON]->(Season)

Rules followed by every template:
  * user values arrive only as $parameters (never string concatenation),
  * named columns, ending in an aggregation or LIMIT,
  * entities are passed as ids (driver_id, constructor_id, circuit_id) resolved by intent/ from
    the lookup queries at the bottom of this file.

Optional parameters are passed as None and handled with `$p IS NULL OR ...`.
Templates with graph=True also return a `_paths` column; graph.run_template() turns it into
nodes and edges for the subgraph drawing and removes it from the rows given to the LLM.

Each intent has one or more variants; graph.pick_variant() takes the first variant whose
required parameters are all present.

NOT YET TESTED against the live graph: property types (int vs string) are guarded with
toInteger()/toFloat(); run retrieval/try_templates.py and fix anything that returns no rows.
"""
from __future__ import annotations

from typing import Dict, List

# Race selector shared by race-level templates: a Grand Prix name or a circuit, plus a year.
_RACE_MATCH = """
MATCH (ra:Race)-[:AT_CIRCUIT]->(c:Circuit)
WHERE toInteger(ra.year) = $year
  AND (($race_name IS NOT NULL AND toLower(ra.name) = toLower($race_name))
    OR ($circuit_id IS NOT NULL AND c.circuitId = $circuit_id))
"""

_DRIVER_NAME = "d.forename + ' ' + d.surname"

TEMPLATES: Dict[str, List[dict]] = {
    # 1. Driver performance: season points, wins, podiums (2 hops: Result -> Race -> Season)
    "driver_season_stats": [{
        "name": "driver_season_stats",
        "required": ["driver_id", "season"],
        "optional": [],
        "graph": False,
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(ra:Race)-[:IN_SEASON]->(s:Season)
WHERE toInteger(s.year) = $season
RETURN {_DRIVER_NAME} AS driver, toInteger(s.year) AS season,
       count(r) AS races,
       sum(toFloat(r.points)) AS points,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN toInteger(r.positionOrder) <= 3 THEN 1 ELSE 0 END) AS podiums,
       round(avg(toFloat(r.positionOrder)), 2) AS avg_finish
""",
    }, {
        # career totals ("career podiums", "all-time wins"), optionally within a year range ("before 2020")
        "name": "driver_career_stats",
        "required": ["driver_id"],
        "optional": ["start_year", "end_year"],
        "hint_only": True,
        "graph": False,
        "cypher": f"""
MATCH (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(ra:Race)-[:IN_SEASON]->(s:Season)
WHERE ($start_year IS NULL OR toInteger(s.year) >= $start_year)
  AND ($end_year IS NULL OR toInteger(s.year) <= $end_year)
RETURN {_DRIVER_NAME} AS driver, min(toInteger(s.year)) AS first_season, max(toInteger(s.year)) AS last_season,
       count(DISTINCT s) AS seasons, count(r) AS races,
       sum(toFloat(r.points)) AS points,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN toInteger(r.positionOrder) <= 3 THEN 1 ELSE 0 END) AS podiums,
       round(avg(toFloat(r.positionOrder)), 2) AS avg_finish
""",
    }],

    # 2. Extra intent: driver record at a circuit (2 hops: Result -> Race -> Circuit; 2+ entities)
    "driver_circuit_record": [{
        "name": "driver_circuit_record",
        "required": ["driver_id", "circuit_id"],
        "optional": ["start_year", "end_year"],
        "graph": True,
        "cypher": f"""
MATCH path = (d:Driver {{driverId: $driver_id}})<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(ra:Race)-[:AT_CIRCUIT]->(c:Circuit {{circuitId: $circuit_id}})
WHERE ($start_year IS NULL OR toInteger(ra.year) >= $start_year)
  AND ($end_year IS NULL OR toInteger(ra.year) <= $end_year)
WITH d, r, ra, c, path ORDER BY toInteger(r.positionOrder), ra.date DESC
RETURN {_DRIVER_NAME} AS driver, c.circuit_name AS circuit,
       count(r) AS starts,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN toInteger(r.positionOrder) <= 3 THEN 1 ELSE 0 END) AS podiums,
       round(avg(toFloat(r.positionOrder)), 2) AS avg_finish,
       min(toInteger(ra.year)) AS first_year, max(toInteger(ra.year)) AS last_year,
       collect(path)[0..8] AS _paths
""",
    }],

    # 3. Constructor performance: points, wins, reliability over a period (2+ entities)
    "constructor_performance": [{
        "name": "constructor_performance",
        "required": ["constructor_id", "start_year", "end_year"],
        "optional": [],
        "graph": False,
        "cypher": """
MATCH (con:Constructor {constructorId: $constructor_id})<-[:FOR_CONSTRUCTOR]-(r:Result)-[:FOR_RACE]->(ra:Race)
WHERE toInteger(ra.year) >= $start_year AND toInteger(ra.year) <= $end_year
MATCH (r)-[:HAS_STATUS]->(st:Status)
WITH con, r, (st.status = 'Finished' OR st.status STARTS WITH '+') AS classified
RETURN con.constructor_name AS constructor, $start_year AS from_year, $end_year AS to_year,
       count(r) AS car_entries,
       sum(toFloat(r.points)) AS points,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN toInteger(r.positionOrder) <= 3 THEN 1 ELSE 0 END) AS podiums,
       sum(CASE WHEN classified THEN 1 ELSE 0 END) AS finishes,
       round(100.0 * sum(CASE WHEN classified THEN 1 ELSE 0 END) / count(r), 1) AS finish_rate_pct
""",
    }],

    # 4. Head-to-head: who finished ahead in shared races (2+ entities). Any two drivers in the same race;
    #    with constructor_id, only races where both drove for that team (teammates).
    "head_to_head": [{
        "name": "head_to_head",
        "required": ["driver_a", "driver_b"],
        "optional": ["constructor_id", "start_year", "end_year"],
        "graph": True,
        "cypher": """
MATCH path = (a:Driver {driverId: $driver_a})<-[:BY_DRIVER]-(ra:Result)-[:FOR_RACE]->(race:Race)<-[:FOR_RACE]-(rb:Result)-[:BY_DRIVER]->(b:Driver {driverId: $driver_b})
MATCH (ra)-[:FOR_CONSTRUCTOR]->(ca:Constructor), (rb)-[:FOR_CONSTRUCTOR]->(cb:Constructor)
WHERE ($constructor_id IS NULL OR (ca.constructorId = $constructor_id AND cb.constructorId = $constructor_id))
  AND ($start_year IS NULL OR toInteger(race.year) >= $start_year)
  AND ($end_year IS NULL OR toInteger(race.year) <= $end_year)
WITH a, b, ra, rb, race, ca, cb, path ORDER BY race.date DESC
RETURN a.forename + ' ' + a.surname AS driver_a, b.forename + ' ' + b.surname AS driver_b,
       collect(DISTINCT CASE WHEN ca = cb THEN ca.constructor_name END) AS shared_team,
       sum(CASE WHEN ca = cb THEN 1 ELSE 0 END) AS races_as_teammates,
       count(race) AS shared_races,
       sum(CASE WHEN toInteger(ra.positionOrder) < toInteger(rb.positionOrder) THEN 1 ELSE 0 END) AS a_ahead,
       sum(CASE WHEN toInteger(rb.positionOrder) < toInteger(ra.positionOrder) THEN 1 ELSE 0 END) AS b_ahead,
       min(toInteger(race.year)) AS first_year, max(toInteger(race.year)) AS last_year,
       collect(path)[0..6] AS _paths
""",
    }],

    # 5. Race and circuit facts: winner + podium of a race (graph result), or circuit facts
    "race_circuit_facts": [
        {
            "name": "race_podium",
            "required": ["year"],
            "one_of": ["race_name", "circuit_id"],
            "optional": [],
            "graph": True,
            "cypher": _RACE_MATCH + """
MATCH p1 = (r:Result)-[:FOR_RACE]->(ra)
WHERE toInteger(r.positionOrder) <= 3
MATCH p2 = (r)-[:BY_DRIVER]->(d:Driver), p3 = (r)-[:FOR_CONSTRUCTOR]->(con:Constructor), p4 = (ra)-[:AT_CIRCUIT]->(c)
RETURN ra.name AS race, toInteger(ra.year) AS year, toString(ra.date) AS date, c.circuit_name AS circuit,
       toInteger(r.positionOrder) AS position, d.forename + ' ' + d.surname AS driver,
       con.constructor_name AS constructor, [p1, p2, p3, p4] AS _paths
ORDER BY date, position
LIMIT 6
""",
        },
        {
            "name": "circuit_facts",
            "required": ["circuit_id"],
            "optional": ["start_year", "end_year"],
            "graph": False,
            "cypher": """
MATCH (ra:Race)-[:AT_CIRCUIT]->(c:Circuit {circuitId: $circuit_id})
WHERE ($start_year IS NULL OR toInteger(ra.year) >= $start_year)
  AND ($end_year IS NULL OR toInteger(ra.year) <= $end_year)
RETURN c.circuit_name AS circuit, c.circuit_loc AS location, c.circuit_country AS country,
       count(ra) AS races_held, min(toInteger(ra.year)) AS first_year, max(toInteger(ra.year)) AS last_year,
       collect(DISTINCT ra.name)[0..5] AS race_names
""",
        },
    ],

    # 6. Qualifying and grid: places gained in a race, or poles / Q3 appearances of a driver
    "qualifying_grid": [
        {
            "name": "grid_gains_in_race",
            "required": ["year"],
            "one_of": ["race_name", "circuit_id"],
            "optional": [],
            "graph": True,
            "cypher": _RACE_MATCH + """
MATCH p1 = (r:Result)-[:FOR_RACE]->(ra), p2 = (r)-[:BY_DRIVER]->(d:Driver), p3 = (ra)-[:AT_CIRCUIT]->(c)
WHERE toInteger(r.grid) > 0 AND r.positionText =~ '[0-9]+'
RETURN ra.name AS race, toInteger(ra.year) AS year, d.forename + ' ' + d.surname AS driver,
       toInteger(r.grid) AS grid, toInteger(r.positionOrder) AS finish,
       toInteger(r.grid) - toInteger(r.positionOrder) AS places_gained, [p1, p2, p3] AS _paths
ORDER BY places_gained DESC, finish ASC
LIMIT 5
""",
        },
        {
            "name": "driver_qualifying_record",
            "required": ["driver_id"],
            "optional": ["start_year", "end_year"],
            "graph": False,
            "cypher": """
MATCH (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(q:Qualifying)-[:FOR_RACE]->(ra:Race)
WHERE ($start_year IS NULL OR toInteger(ra.year) >= $start_year)
  AND ($end_year IS NULL OR toInteger(ra.year) <= $end_year)
WITH d, q, ra, (q.q3 IS NOT NULL AND toString(q.q3) <> '' AND toString(q.q3) <> '\\\\N') AS in_q3
RETURN d.forename + ' ' + d.surname AS driver,
       min(toInteger(ra.year)) AS first_year, max(toInteger(ra.year)) AS last_year,
       count(q) AS qualifying_sessions,
       sum(CASE WHEN toInteger(q.position) = 1 THEN 1 ELSE 0 END) AS pole_positions,
       sum(CASE WHEN in_q3 THEN 1 ELSE 0 END) AS q3_appearances,
       round(avg(toFloat(q.position)), 2) AS avg_quali_position
""",
        },
    ],

    # 7. Pit stops and strategy: fastest stops in a race, or average stops per driver in a race
    "pit_stops": [
        {
            "name": "fastest_pit_stops",
            "required": ["year"],
            "one_of": ["race_name", "circuit_id"],
            "optional": [],
            "graph": True,
            "cypher": _RACE_MATCH + """
MATCH p1 = (p:PitStop)-[:FOR_RACE]->(ra), p2 = (p)-[:BY_DRIVER]->(d:Driver)
WHERE p.milliseconds IS NOT NULL
RETURN ra.name AS race, toInteger(ra.year) AS year, d.forename + ' ' + d.surname AS driver,
       toInteger(p.lap) AS lap, toInteger(p.stop) AS stop_number,
       round(toFloat(p.milliseconds) / 1000.0, 3) AS pit_lane_seconds, [p1, p2] AS _paths
ORDER BY pit_lane_seconds ASC
LIMIT 5
""",
        },
        {
            "name": "stops_per_driver",
            "required": ["year", "driver_id"],
            "optional": [],
            "graph": False,
            "cypher": """
MATCH (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(ra:Race)
WHERE toInteger(ra.year) = $year
WITH d, ra, count(p) AS stops
RETURN d.forename + ' ' + d.surname AS driver, $year AS season,
       count(ra) AS races_with_stop_data, round(avg(stops), 2) AS avg_stops_per_race, max(stops) AS max_stops
""",
        },
    ],

    # 8. Season and history: points leaders of a season, or drivers who changed teams
    "season_history": [
        {
            "name": "season_points_leaders",
            "required": ["season"],
            "optional": [],
            "graph": False,
            "cypher": """
MATCH (r:Result)-[:FOR_RACE]->(:Race)-[:IN_SEASON]->(s:Season), (r)-[:BY_DRIVER]->(d:Driver)
WHERE toInteger(s.year) = $season
RETURN d.forename + ' ' + d.surname AS driver, toInteger(s.year) AS season,
       sum(toFloat(r.points)) AS race_points,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins
ORDER BY race_points DESC
LIMIT 5
""",
        },
        {
            "name": "team_changes",
            "required": ["start_year", "end_year"],
            "optional": [],
            "graph": False,
            "cypher": """
MATCH (d:Driver)<-[:BY_DRIVER]-(r1:Result)-[:FOR_RACE]->(ra1:Race), (r1)-[:FOR_CONSTRUCTOR]->(c1:Constructor)
WHERE toInteger(ra1.year) = $start_year
WITH d, collect(DISTINCT c1.constructor_name) AS teams_before
MATCH (d)<-[:BY_DRIVER]-(r2:Result)-[:FOR_RACE]->(ra2:Race), (r2)-[:FOR_CONSTRUCTOR]->(c2:Constructor)
WHERE toInteger(ra2.year) = $end_year
WITH d, teams_before, collect(DISTINCT c2.constructor_name) AS teams_after
WHERE none(t IN teams_after WHERE t IN teams_before)
RETURN d.forename + ' ' + d.surname AS driver, teams_before, teams_after
ORDER BY driver
LIMIT 25
""",
        },
        {
            # drivers of a season (optionally of one team): "Which drivers raced in 2021?", "Who drove for McLaren in 2020?"
            "name": "season_drivers",
            "required": ["season"],
            "optional": ["constructor_id"],
            "hint_only": True,
            "graph": False,
            "cypher": """
MATCH (r:Result)-[:FOR_RACE]->(:Race)-[:IN_SEASON]->(s:Season), (r)-[:BY_DRIVER]->(d:Driver),
      (r)-[:FOR_CONSTRUCTOR]->(c:Constructor)
WHERE toInteger(s.year) = $season AND ($constructor_id IS NULL OR c.constructorId = $constructor_id)
WITH d, collect(DISTINCT c.constructor_name) AS teams, count(r) AS races
ORDER BY races DESC, d.surname
WITH collect({driver: d.forename + ' ' + d.surname, teams: teams, races: races}) AS everyone
UNWIND everyone[0..30] AS row
RETURN size(everyone) AS drivers_in_season, $season AS season, row.driver AS driver, row.teams AS teams,
       row.races AS races
LIMIT 30
""",
        },
    ],

    # 9. Retirements and finishing status (Result -> Status; new relative to the Milestone 2 queries):
    #    a race's retirements with the reason, or a driver's finishes / did-not-finish counts with the top reasons.
    "retirements": [
        {
            "name": "race_retirements",
            "required": ["year"],
            "one_of": ["race_name", "circuit_id"],
            "optional": ["driver_id"],
            "graph": True,
            "cypher": _RACE_MATCH + """
MATCH p1 = (r:Result)-[:FOR_RACE]->(ra), p2 = (r)-[:BY_DRIVER]->(d:Driver), p3 = (r)-[:HAS_STATUS]->(st:Status)
WHERE NOT (st.status = 'Finished' OR st.status STARTS WITH '+')
  AND ($driver_id IS NULL OR d.driverId = $driver_id)
RETURN ra.name AS race, toInteger(ra.year) AS year, d.forename + ' ' + d.surname AS driver,
       st.status AS retirement_status, toInteger(r.laps) AS laps_completed, [p1, p2, p3] AS _paths
ORDER BY laps_completed DESC, driver
LIMIT 10
""",
        },
        {
            "name": "driver_finish_record",
            "required": ["driver_id"],
            "optional": ["start_year", "end_year"],
            "graph": False,
            "cypher": """
MATCH (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(ra:Race), (r)-[:HAS_STATUS]->(st:Status)
WHERE ($start_year IS NULL OR toInteger(ra.year) >= $start_year)
  AND ($end_year IS NULL OR toInteger(ra.year) <= $end_year)
WITH d, st.status AS status, count(r) AS n, (st.status = 'Finished' OR st.status STARTS WITH '+') AS classified
ORDER BY n DESC
WITH d, collect({status: status, n: n, classified: classified}) AS groups
RETURN d.forename + ' ' + d.surname AS driver,
       reduce(s = 0, g IN groups | s + g.n) AS starts,
       reduce(s = 0, g IN groups | s + CASE WHEN g.classified THEN g.n ELSE 0 END) AS finishes,
       reduce(s = 0, g IN groups | s + CASE WHEN g.classified THEN 0 ELSE g.n END) AS did_not_finish,
       [g IN groups WHERE NOT g.classified | g.status + ' (' + toString(g.n) + ')'][0..5] AS top_reasons
""",
        },
    ],

}

# Not graph intents: routed elsewhere by the app.
NON_GRAPH_INTENTS = ["out_of_scope", "podium_prediction"]

# Pre-race facts for the podium explanation (Section 4c). Not chat intents: the prediction view runs all three for
# the scored driver, team and circuit. Every one keeps only races whose date is STRICTLY BEFORE $before_date
# (ISO 'YYYY-MM-DD'; compared as strings, which orders ISO dates correctly whether ra.date is a date or a string),
# so nothing from the scored race or later can reach the explanation.
PREDICTION_FACTS: Dict[str, dict] = {
    "driver_at_circuit_before": {
        "label": "Driver's record at this circuit in earlier races",
        "required": ["driver_id", "circuit_id", "before_date"],
        "cypher": """
MATCH (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(ra:Race)-[:AT_CIRCUIT]->(c:Circuit {circuitId: $circuit_id})
WHERE toString(ra.date) < $before_date
RETURN c.circuit_name AS circuit, count(r) AS starts,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN toInteger(r.positionOrder) <= 3 THEN 1 ELSE 0 END) AS podiums,
       min(toInteger(r.positionOrder)) AS best_finish, max(toInteger(ra.year)) AS last_year_raced_here
""",
    },
    "constructor_reliability_before": {
        "label": "Team reliability: its last 20 car starts at any circuit before this race",
        "required": ["constructor_id", "before_date"],
        "cypher": """
MATCH (c:Constructor {constructorId: $constructor_id})<-[:FOR_CONSTRUCTOR]-(r:Result)-[:FOR_RACE]->(ra:Race),
      (r)-[:HAS_STATUS]->(st:Status)
WHERE toString(ra.date) < $before_date
WITH c, r, ra, st ORDER BY ra.date DESC LIMIT 20
WITH c, collect(st.status) AS statuses, min(toString(ra.date)) AS since
RETURN c.constructor_name AS team, size(statuses) AS car_starts,
       size([s IN statuses WHERE s = 'Finished' OR s STARTS WITH '+']) AS finishes,
       size([s IN statuses WHERE NOT (s = 'Finished' OR s STARTS WITH '+')]) AS did_not_finish, since
""",
    },
    "driver_season_before": {
        "label": "Driver's season so far, before the race (Grand Prix results; sprint points not included)",
        "required": ["driver_id", "season", "before_date"],
        "cypher": """
MATCH (d:Driver {driverId: $driver_id})<-[:BY_DRIVER]-(r:Result)-[:FOR_RACE]->(ra:Race)
WHERE toInteger(ra.year) = $season AND toString(ra.date) < $before_date
RETURN $season AS season, count(r) AS races_so_far, sum(toFloat(r.points)) AS grand_prix_points_so_far,
       sum(CASE WHEN toInteger(r.positionOrder) = 1 THEN 1 ELSE 0 END) AS wins_so_far,
       sum(CASE WHEN toInteger(r.positionOrder) <= 3 THEN 1 ELSE 0 END) AS podiums_so_far
""",
    },
}
ALL_INTENTS = list(TEMPLATES) + NON_GRAPH_INTENTS

# What each template's numbers cover; passed to the LLM so it can state the scope (Section 3a).
SCOPE_NOTES = {
    "driver_season_stats": "Grand Prix results in the knowledge graph only; sprint races are not included.",
    "driver_career_stats": "Every Grand Prix result of the driver in the knowledge graph (1950 to 2024), or only the years asked; sprint races are not included.",
    "season_drivers": "Drivers with at least one Grand Prix result that season (for the team, if one was named); the list shows at most 30 drivers, drivers_in_season is the full count.",
    "season_points_leaders": "Sum of Grand Prix points in the graph; excludes sprint points and old dropped-score rules, so it can differ from the official standings.",
    "constructor_performance": "Finish rate counts results with status 'Finished' or '+N Laps' as classified finishes.",
    "fastest_pit_stops": "Pit-lane time from entry to exit, not the stationary time; pit stop data exists from 2011.",
    "stops_per_driver": "Pit stop data exists from 2011.",
    "grid_gains_in_race": "Classified finishers only; pit-lane starts (grid 0) are excluded.",
    "head_to_head": "Only races where both drivers have a result; when a team is given, only races where both drove for it. Finishing order includes retirements (positionOrder).",
    "team_changes": "A team is matched by its name in each season, so a rebrand (e.g. Racing Point to Aston Martin, Renault to Alpine) counts as a change; drivers who raced in only one of the two seasons are not listed.",
    "driver_qualifying_record": "Qualifying data exists from 1994; Q3 exists from 2006, so Q3 appearances before then are 0.",
    "race_retirements": "Every driver listed retired from the race, i.e. did not finish it (status neither 'Finished' nor '+N Laps'). retirement_status is the status recorded for the retirement: a collision, an accident, a mechanical failure and the generic 'Retired' all count as retirements. At most 10 are listed.",
    "driver_finish_record": "A finish is a result with status 'Finished' or '+N Laps'; every other status counts as did_not_finish (retirements and other non-finishes). top_reasons are the 5 most common statuses.",
}

# ---- lookups used by intent/ to turn names into ids --------------------------------------
LOOKUPS = {
    "drivers": """
MATCH (d:Driver)
OPTIONAL MATCH (d)<-[:BY_DRIVER]-(:Result)-[:FOR_RACE]->(ra:Race)
RETURN d.driverId AS id, d.forename AS forename, d.surname AS surname, d.code AS code, d.driverRef AS ref,
       min(toInteger(ra.year)) AS first_year, max(toInteger(ra.year)) AS last_year
""",
    "constructors": """
MATCH (c:Constructor)
OPTIONAL MATCH (c)<-[:FOR_CONSTRUCTOR]-(:Result)-[:FOR_RACE]->(ra:Race)
RETURN c.constructorId AS id, c.constructor_name AS name, c.constructorRef AS ref,
       min(toInteger(ra.year)) AS first_year, max(toInteger(ra.year)) AS last_year
""",
    "circuits": """
MATCH (c:Circuit)
RETURN c.circuitId AS id, c.circuit_name AS name, c.circuit_loc AS location, c.circuit_country AS country, c.circuitRef AS ref
""",
    "race_names": """
MATCH (ra:Race)
RETURN DISTINCT ra.name AS name
""",
    "races": """
MATCH (ra:Race)-[:AT_CIRCUIT]->(c:Circuit)
RETURN ra.raceId AS id, ra.name AS name, toInteger(ra.year) AS year, toString(ra.date) AS date, c.circuitId AS circuit_id
ORDER BY date
""",
    # connection check for the app header (no user input)
    "graph_status": """
MATCH (r:Result)
RETURN count(r) AS results
""",
}
