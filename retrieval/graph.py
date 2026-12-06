"""Run the Cypher templates against the Milestone 2 graph (Section 2b).

    from retrieval.graph import run_template
    result = run_template("driver_season_stats", {"driver_id": 844, "season": 2022}, template=None)

Returns the retrieval format of docs/ms3_interfaces.md:
    {template, cypher, params, rows, is_graph, nodes, edges, missing, scope}
rows == [] means the knowledge graph has no data: the app must say so and never let the LLM fill the gap.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j.graph import Node, Path as GraphPath, Relationship

from retrieval.templates import LOOKUPS, PREDICTION_FACTS, SCOPE_NOTES, TEMPLATES

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@lru_cache(maxsize=1)
def get_driver():
    uri = os.getenv("NEO4J_URI")
    user = os.getenv("NEO4J_USERNAME") or os.getenv("NEO4J_USER")
    password = os.getenv("NEO4J_PASSWORD")
    if not all([uri, user, password]):
        raise RuntimeError("Set NEO4J_URI, NEO4J_USERNAME and NEO4J_PASSWORD in .env")
    return GraphDatabase.driver(uri, auth=(user, password))


def _database() -> Optional[str]:
    return os.getenv("NEO4J_DATABASE") or None


def pick_variant(intent: str, params: Dict[str, Any], template: Optional[str] = None) -> Optional[dict]:
    """The named variant (the classifier's choice) if its parameters are present; otherwise the first variant whose
    required parameters (and one of its one_of) are present. hint_only variants (career totals, drivers of a season)
    are only used when named, because they take the same parameters as the default variant."""
    for variant in TEMPLATES.get(intent, []):
        if template is not None and variant["name"] != template:
            continue
        if template is None and variant.get("hint_only"):
            continue
        has_required = all(params.get(p) is not None for p in variant["required"])
        one_of = variant.get("one_of", [])
        has_one_of = not one_of or any(params.get(p) is not None for p in one_of)
        if has_required and has_one_of:
            return variant
    return None


def missing_params(intent: str, params: Dict[str, Any]) -> List[str]:
    """Parameters the first variant still needs, for a clarifying question."""
    variants = TEMPLATES.get(intent, [])
    if not variants:
        return []
    first = variants[0]
    missing = [p for p in first["required"] if params.get(p) is None]
    if first.get("one_of") and not any(params.get(p) is not None for p in first["one_of"]):
        missing.append(" or ".join(first["one_of"]))
    return missing


def _node_dict(node: Node) -> dict:
    label = next(iter(node.labels), "Node")
    props = dict(node)
    caption = (props.get("surname") or props.get("constructor_name") or props.get("circuit_name")
               or props.get("name") or props.get("status") or props.get("year") or label)
    if label == "Result":
        caption = f"P{props.get('positionOrder', '?')}"
    return {"id": node.element_id, "label": label, "caption": str(caption), "props": props}


def _collect_graph(paths: List[GraphPath], nodes: Dict[str, dict], edges: Dict[str, dict]) -> None:
    for path in paths:
        if path is None:
            continue
        for node in path.nodes:
            nodes.setdefault(node.element_id, _node_dict(node))
        for rel in path.relationships:
            edges.setdefault(rel.element_id, {
                "source": rel.start_node.element_id,
                "target": rel.end_node.element_id,
                "type": rel.type,
                "statement": f"({next(iter(rel.start_node.labels))})-[:{rel.type}]->({next(iter(rel.end_node.labels))})",
            })


def run_template(intent: str, params: Dict[str, Any], template: Optional[str] = None) -> Dict[str, Any]:
    """Run the template `template` of the intent (the classifier's choice), or the first one the params fit."""
    variant = pick_variant(intent, params, template)
    if variant is None:
        return {"template": None, "cypher": None, "params": params, "rows": [], "is_graph": False,
                "nodes": [], "edges": [], "missing": missing_params(intent, params), "scope": None}

    names = variant["required"] + variant.get("one_of", []) + variant.get("optional", [])
    query_params = {name: params.get(name) for name in names}   # unused optional slots -> None

    rows: List[dict] = []
    nodes: Dict[str, dict] = {}
    edges: Dict[str, dict] = {}
    with get_driver().session(database=_database()) as session:
        for record in session.run(variant["cypher"], query_params):
            row = dict(record)
            if "_paths" in row:
                _collect_graph(row.pop("_paths"), nodes, edges)
            rows.append(row)

    return {
        "template": variant["name"],
        "cypher": variant["cypher"].strip(),
        "params": query_params,
        "rows": rows,
        "is_graph": bool(variant["graph"] and nodes),
        "nodes": list(nodes.values()),
        "edges": list(edges.values()),
        "missing": [],
        "scope": SCOPE_NOTES.get(variant["name"]),
    }


def run_prediction_facts(params: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Every PREDICTION_FACTS query whose parameters are all given: [{name, label, cypher, params, rows}].

    params: driver_id, constructor_id, circuit_id, season, before_date ('YYYY-MM-DD', the scored race's date).
    A query with a missing parameter is skipped; a query that fails is returned with an "error" instead of rows.
    """
    out = []
    with get_driver().session(database=_database()) as session:
        for name, spec in PREDICTION_FACTS.items():
            if any(params.get(p) is None for p in spec["required"]):
                continue
            query_params = {p: params[p] for p in spec["required"]}
            item = {"name": name, "label": spec["label"], "cypher": spec["cypher"].strip(), "params": query_params}
            try:
                item["rows"] = [dict(record) for record in session.run(spec["cypher"], query_params)]
            except Exception as error:   # noqa: BLE001 - shown in the view, never fatal
                item["rows"], item["error"] = [], type(error).__name__
            out.append(item)
    return out


def run_lookup(name: str) -> List[dict]:
    """Rows of one LOOKUPS query (drivers, constructors, circuits, race_names) for entity extraction."""
    with get_driver().session(database=_database()) as session:
        return [dict(record) for record in session.run(LOOKUPS[name])]
