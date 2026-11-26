"""Name tables for entity extraction, read from the Milestone 2 graph and cached in state/lookups.json.

    python -m intent.lookups          # refresh the cache from the live graph

The classifier loads the cache, so it works without a database connection (tests, evaluation).
If the cache is missing, it is rebuilt from the graph with retrieval.graph.run_lookup().
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
CACHE_PATH = ROOT / "state" / "lookups.json"
LOOKUP_NAMES = ["drivers", "constructors", "circuits", "race_names", "races"]


def refresh() -> Dict[str, List[dict]]:
    """Run the LOOKUPS queries of retrieval/templates.py and write state/lookups.json."""
    from retrieval.graph import run_lookup   # imported here so the classifier does not need neo4j

    tables = {name: run_lookup(name) for name in LOOKUP_NAMES}
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(tables, ensure_ascii=False, indent=1, default=str))
    return tables


@lru_cache(maxsize=1)
def load() -> Dict[str, List[dict]]:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text())
    return refresh()


if __name__ == "__main__":
    counts = {name: len(rows) for name, rows in refresh().items()}
    print(f"Wrote {CACHE_PATH.relative_to(ROOT)}: {counts}")
