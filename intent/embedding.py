"""Embedding-similarity intent classification (Section 1a, neural approach).

The example phrasings of each intent (intent/examples.py) are embedded once with a sentence-embedding
model and cached in state/. A message is embedded the same way and assigned to the intent of its most
similar example (cosine similarity). Names and years are masked first in both, so the model compares
the shape of the question ("How many podiums did Driver get in the season?"), not the names in it.

Two guards, as the brief asks:
  * MIN_SCORE: if the best similarity is below it, the classifier does not guess (returns None),
  * MARGIN: if the best and second-best intents are closer than this, it does not guess either.
The caller then asks the user to rephrase. Out of scope is never decided here (see intent/rules.py).

Model: sentence-transformers/all-MiniLM-L6-v2 (384 dimensions, ~90 MB, fast on a CPU), a common choice
for short-sentence similarity. Override with the INTENT_EMBEDDING_MODEL environment variable.
"""
from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

os.environ.setdefault("USE_TF", "0")                 # transformers must not import TensorFlow/Keras 3
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import numpy as np  # noqa: E402

from intent.entities import get_extractor  # noqa: E402
from intent.examples import EXAMPLES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MODEL_NAME = os.getenv("INTENT_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
MIN_SCORE = 0.55
MARGIN = 0.03

PLACEHOLDERS = {"driver": "Driver", "surname": "Driver", "constructor": "the team", "circuit": "the circuit",
                "race": "the Grand Prix", "year": "the season"}


def mask(message: str) -> str:
    """Replace names and years with placeholders: 'Leclerc in 2022' -> 'Driver in the season'."""
    spans = sorted(get_extractor().extract(message)["spans"], reverse=True)
    taken: List[Tuple[int, int]] = []
    for start, end, kind in spans:
        if any(start < e and s < end for s, e in taken):
            continue
        message = message[:start] + PLACEHOLDERS.get(kind, kind) + message[end:]
        taken.append((start, end))
    return message


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


def embed(texts: List[str]) -> np.ndarray:
    return np.asarray(_model().encode(texts, normalize_embeddings=True, show_progress_bar=False))


@lru_cache(maxsize=1)
def _example_matrix() -> Tuple[np.ndarray, List[str], List[str]]:
    """Embeddings of the masked examples, cached in state/ and rebuilt when the examples or the model change."""
    labels = [intent for intent, phrases in EXAMPLES.items() for _ in phrases]
    masked = [mask(p) for phrases in EXAMPLES.values() for p in phrases]
    key = hashlib.sha1(json.dumps([MODEL_NAME, masked]).encode()).hexdigest()[:12]
    path = ROOT / "state" / f"intent_examples_{key}.npy"
    if path.exists():
        matrix = np.load(path)
    else:
        matrix = embed(masked)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, matrix)
    return matrix, labels, masked


def similarities(message: str) -> Dict[str, float]:
    """Best cosine similarity per intent."""
    matrix, labels, _ = _example_matrix()
    sims = matrix @ embed([mask(message)])[0]
    best: Dict[str, float] = {}
    for label, sim in zip(labels, sims):
        best[label] = max(best.get(label, -1.0), float(sim))
    return best


def classify_embedding(message: str, min_score: float = MIN_SCORE, margin: float = MARGIN) -> Tuple[Optional[str], float, Dict[str, float]]:
    """(intent or None if unsure, best score, score per intent)."""
    scores = similarities(message)
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (best, best_score), (_, second_score) = ranked[0], ranked[1]
    if best_score < min_score or best_score - second_score < margin:
        return None, best_score, scores
    return best, best_score, scores
