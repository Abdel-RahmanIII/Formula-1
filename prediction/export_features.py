"""Export the Milestone 1 feature table so the app can pre-fill the prediction form (Section 4a).

    python prediction/export_features.py

Runs the notebook's own cleaning and feature cells (formula-1.ipynb, Steps 1-2 and Task 12) on archive/,
without retraining anything, and writes
    artifacts/feature_table.csv.gz   one row per (raceId, driverId): identifiers, the 21 features, the actual finish, points
    artifacts/feature_ranges.json    per feature: min and max over every season (the form's valid range), and on
                                     the training seasons (<= 2019) the min, max, 1st/99th percentile, median and
                                     missing share (the default and the "typical" hint)
Then it checks the export: the saved model scored on the exported test rows (>= 2022) must give the PR-AUC and
ROC-AUC stored in artifacts/model_meta.json. If it does, the features are the ones the model was evaluated on.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "formula-1.ipynb"
ARTIFACTS = ROOT / "artifacts"
OUT_TABLE = ARTIFACTS / "feature_table.csv.gz"
OUT_RANGES = ARTIFACTS / "feature_ranges.json"

# Cells by their first line, so the export survives cells being inserted above them.
CELLS = ["# 1.1 Config", "# 1.3 Leakage blacklist", "# 1.4 Data contract", "# 1.6 Raw data loader",
         "# Task 4.1:", "# Task 4.2:", "# Task 5.1:", "# Task 5.2:", "# Task 5.3:", "# Task 6:", "# Task 7.1:",
         "# Task 10.1:", "# Task 12.1:", "# Task 12.2:", "# Task 12.3:", "# Task 12.4:", "# Task 12.5:",
         "# Task 12.6:", "# Task 12.7:", "# Task 12.8:"]


def run_notebook_cells() -> dict:
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    code = {"".join(c["source"]).lstrip().split("\n")[0]: "".join(c["source"]) for c in cells if c["cell_type"] == "code"}
    namespace = {"display": lambda *a, **k: None, "__name__": "notebook_export"}
    os.chdir(ROOT)                                   # the notebook finds ./archive and writes ./figures
    for prefix in CELLS:
        matches = [src for first, src in code.items() if first.startswith(prefix)]
        if len(matches) != 1:
            raise RuntimeError(f"expected one notebook cell starting with {prefix!r}, found {len(matches)}")
        exec(compile(matches[0], f"notebook:{prefix}", "exec"), namespace)   # noqa: S102 (our own notebook)
    return namespace


def main() -> int:
    import joblib
    import pandas as pd
    from sklearn.metrics import average_precision_score, roc_auc_score

    ns = run_notebook_cells()
    model_df, features = ns["model_df"], ns["FEATURE_COLUMNS"]
    meta = json.loads((ARTIFACTS / "model_meta.json").read_text())
    assert features == meta["features"], "the notebook's feature order differs from the saved model's"

    # names and the actual finish, for the form header and the "actual finish" card
    clean = ns["clean_df"].set_index(["raceId", "driverId"])
    drivers = ns["cleaned_dataframes"]["drivers"].set_index("driverId")
    constructors = ns["cleaned_dataframes"]["constructors"].set_index("constructorId")["name"]
    table = model_df.copy()
    keys = pd.MultiIndex.from_frame(table[["raceId", "driverId"]])
    table["positionOrder"] = clean["positionOrder"].reindex(keys).to_numpy()
    table["points"] = clean["points"].reindex(keys).to_numpy()        # for the team form of a driver added to a race
    table["finish_position"] = pd.to_numeric(clean["position"].reindex(keys), errors="coerce").to_numpy()   # NaN = not classified
    table["driver_name"] = (drivers["forename"] + " " + drivers["surname"]).reindex(table["driverId"]).to_numpy()
    table["constructor_name"] = constructors.reindex(table["constructorId"]).to_numpy()
    table["circuitId"] = clean["circuitId"].reindex(keys).to_numpy()
    ARTIFACTS.mkdir(exist_ok=True)
    table.to_csv(OUT_TABLE, index=False, compression="gzip")
    print(f"wrote {OUT_TABLE.relative_to(ROOT)}: {len(table):,} rows, seasons {table['year'].min()}-{table['year'].max()}")

    train = table[table["year"] <= ns["TRAIN_MAX_YEAR"]]
    ranges = {}
    for name in features:
        col = train[name]
        every = table[name]
        ranges[name] = {"min": float(every.min()), "max": float(every.max()),           # all seasons: the valid range
                        "train_min": float(col.min()), "train_max": float(col.max()), "p01": float(col.quantile(0.01)),
                        "p99": float(col.quantile(0.99)), "median": float(col.median()),
                        "missing_share": round(float(col.isna().mean()), 4), "rows": int(len(col))}
    OUT_RANGES.write_text(json.dumps({"source": f"valid range: model_df, all seasons {table['year'].min()}-{table['year'].max()} "
                                                f"({len(table):,} rows); default and typical: training seasons <= "
                                                f"{ns['TRAIN_MAX_YEAR']} ({len(train):,} rows)",
                                      "features": ranges}, indent=2))
    print(f"wrote {OUT_RANGES.relative_to(ROOT)}")

    model = joblib.load(ARTIFACTS / "podium_model.joblib")
    test = table[table["year"] >= ns["TEST_MIN_YEAR"]]
    score = model.predict_proba(test[features].astype(float))[:, 1]
    pr, roc = average_precision_score(test[ns["TARGET_COLUMN"]], score), roc_auc_score(test[ns["TARGET_COLUMN"]], score)
    ok = abs(pr - meta["metrics"]["PR-AUC"]) < 1e-6 and abs(roc - meta["metrics"]["ROC-AUC"]) < 1e-6
    print(f"check: test PR-AUC {pr:.4f} (saved {meta['metrics']['PR-AUC']:.4f}), ROC-AUC {roc:.4f} "
          f"(saved {meta['metrics']['ROC-AUC']:.4f}) -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
