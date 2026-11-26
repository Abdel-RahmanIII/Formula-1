"""Smoke test: the saved Milestone 1 model loads and predicts with SHAP.

Run from the repository root:  python eval/check_predictor.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prediction.predictor import PodiumPredictor  # noqa: E402

predictor = PodiumPredictor()
rows = pd.read_csv(ROOT / "artifacts" / "shap_background.csv")[predictor.features].head(5)

for _, row in rows.iterrows():
    r = predictor.predict(row.dropna().to_dict())
    print(f"grid {int(row['grid']):>2} | score {r.score:.3f} | probability {r.probability:.1%} | {r.label_text:<10}"
          f" | top up: {r.top_positive[0][0] if r.top_positive else '-'}")

base = predictor.base_value()
expected = predictor.explainer_config["shap"]["base_value"]
assert abs(base - expected) < 1e-6, f"SHAP base value {base} != Milestone 1 value {expected}"
print(f"OK: SHAP base value matches Milestone 1 ({base:.4f}); threshold on score = {predictor.threshold:.3f}")
