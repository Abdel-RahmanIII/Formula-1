"""Podium prediction with the saved Milestone 1 model (no retraining).

Loads the artifacts written by formula-1.ipynb:
    artifacts/podium_model.joblib        LightGBM classifier (class-weighted score)
    artifacts/calibrator.joblib          Platt scaling: score -> calibrated probability
    artifacts/model_meta.json            feature order, thresholds, metrics
    artifacts/explainer_config.json      SHAP / LIME setup used in Milestone 1
    artifacts/shap_global_importance.csv global mean |SHAP| per feature (validation 2020-2021)

Two numbers come out of the model, and they are used differently:
    score        raw model output. The CLASS is decided on the score: podium if score >= meta["threshold"].
    probability  the calibrated chance shown to the user. Equivalent cut-off: meta["probability_threshold"].
Never compare the calibrated probability with meta["threshold"].

SHAP values are in log-odds of the raw score (explainer_config.json, "output_unit"),
so explanations should talk about pushing the prediction up or down, not about percentage points.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Mapping

import joblib
import numpy as np
import pandas as pd

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


@dataclass
class PredictionResult:
    score: float                       # raw model output
    probability: float                 # calibrated podium probability
    label: int                         # 1 = podium, 0 = not podium
    threshold: float                   # threshold on the score
    probability_threshold: float       # the same cut-off in probability units
    features: Dict[str, float]         # the 21 inputs, in model order (NaN = missing)
    shap_values: Dict[str, float]      # per-feature contribution, log-odds
    base_value: float                  # SHAP expected value, log-odds
    top_positive: List[tuple] = field(default_factory=list)   # [(feature, value), ...] largest first
    top_negative: List[tuple] = field(default_factory=list)   # [(feature, value), ...] most negative first

    @property
    def label_text(self) -> str:
        return "Podium" if self.label == 1 else "Not podium"


class PodiumPredictor:
    """Load once (e.g. with st.cache_resource) and call predict() per feature row."""

    def __init__(self, artifacts_dir: Path = ARTIFACTS_DIR):
        self.dir = Path(artifacts_dir)
        self.model = joblib.load(self.dir / "podium_model.joblib")
        self.calibrator = joblib.load(self.dir / "calibrator.joblib")
        with open(self.dir / "model_meta.json", encoding="utf-8") as f:
            self.meta = json.load(f)
        with open(self.dir / "explainer_config.json", encoding="utf-8") as f:
            self.explainer_config = json.load(f)
        self.features: List[str] = self.meta["features"]
        self.threshold: float = float(self.meta["threshold"])
        self.probability_threshold: float = float(self.meta["probability_threshold"])
        self.global_importance = pd.read_csv(self.dir / "shap_global_importance.csv")
        self._explainer = None

    # ---- explainer -----------------------------------------------------------------
    @property
    def explainer(self):
        """SHAP TreeExplainer with the Milestone 1 setup (tree_path_dependent, raw output)."""
        if self._explainer is None:
            import shap

            cfg = self.explainer_config["shap"]
            self._explainer = shap.TreeExplainer(
                self.model,
                feature_perturbation=cfg["feature_perturbation"],
                model_output=cfg["model_output"],
            )
        return self._explainer

    # ---- helpers -------------------------------------------------------------------
    def to_frame(self, row: Mapping[str, float]) -> pd.DataFrame:
        """One-row DataFrame in model order. Missing keys become NaN (the model handles NaN; do not impute)."""
        unknown = set(row) - set(self.features)
        if unknown:
            raise ValueError(f"Unknown features: {sorted(unknown)}")
        values = {name: row.get(name, np.nan) for name in self.features}
        return pd.DataFrame([values], columns=self.features).astype(float)

    def score_to_probability(self, score: float) -> float:
        clipped = float(np.clip(score, 1e-6, 1 - 1e-6))
        log_odds = np.log(clipped / (1 - clipped))
        return float(self.calibrator.predict_proba(np.array([[log_odds]]))[0, 1])

    def shap_for(self, X: pd.DataFrame) -> np.ndarray:
        values = self.explainer.shap_values(X)
        if isinstance(values, list):             # some shap versions return [class0, class1]
            values = values[self.explainer_config["shap"]["class_index"]]
        values = np.asarray(values)
        if values.ndim == 3:                     # (rows, features, classes)
            values = values[:, :, 1]
        return values

    def base_value(self) -> float:
        expected = self.explainer.expected_value
        if np.ndim(expected) > 0:
            expected = np.asarray(expected).ravel()[-1]
        return float(expected)

    # ---- main entry point ----------------------------------------------------------
    def predict(self, row: Mapping[str, float], top_k: int = 3) -> PredictionResult:
        X = self.to_frame(row)
        score = float(self.model.predict_proba(X)[0, 1])
        contributions = pd.Series(self.shap_for(X)[0], index=self.features)
        positive = contributions[contributions > 0].sort_values(ascending=False).head(top_k)
        negative = contributions[contributions < 0].sort_values().head(top_k)
        return PredictionResult(
            score=score,
            probability=self.score_to_probability(score),
            label=int(score >= self.threshold),
            threshold=self.threshold,
            probability_threshold=self.probability_threshold,
            features={k: float(v) for k, v in X.iloc[0].items()},
            shap_values=contributions.to_dict(),
            base_value=self.base_value(),
            top_positive=list(positive.items()),
            top_negative=list(negative.items()),
        )


@lru_cache(maxsize=1)
def get_predictor() -> PodiumPredictor:
    return PodiumPredictor()
