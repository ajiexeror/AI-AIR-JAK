#!/usr/bin/env python3
"""
Automated verification & smoke test for:
1. Research notebook integrity (original + local-adapted .ipynb)
2. Transformer weights (.h5) loading via TransformerNumpyEngine
3. End-to-end 6-pollutant inference across all 5 Jakarta AQMS stations
4. Runtime evaluation metrics (RMSE, MAE, R2) vs reported baseline CSV
"""
from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from src.data_service import load_data
from src.transformer_numpy import TransformerNumpyEngine, FEATURES, POLLUTANTS


def r2_score_np(y_true, y_pred):
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    return float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.0


def test_notebooks():
    print("== [1/4] Checking Notebook Integrity ==")
    for fname in [
        "Transformer_AQI_Jakarta_2024_L.ipynb",
        "Transformer_AQI_Jakarta_2024_Local.ipynb",
    ]:
        nb_path = BASE / "research_reference" / fname
        assert nb_path.exists(), f"Missing notebook: {nb_path}"
        with nb_path.open() as f:
            nb = json.load(f)
        cells = nb.get("cells", [])
        code_cells = [c for c in cells if c.get("cell_type") == "code"]
        assert len(cells) > 0, f"Notebook {fname} has no cells"
        print(f"  OK: {fname} ({len(cells)} cells, {len(code_cells)} code cells)")

        if fname.endswith("_Local.ipynb"):
            all_code = "\n".join("".join(c["source"]) for c in code_cells)
            assert "/content/" not in all_code, "Found unreplaced /content/ path in Local notebook!"
            print("  OK: No Colab /content/ paths remaining in Local notebook")


def test_weights_and_data():
    print("\n== [2/4] Loading Weights & Operational Dataset ==")
    weight_path = BASE / "model" / "best_model_Transformer.weights.h5"
    assert weight_path.exists(), f"Missing weights: {weight_path}"
    engine = TransformerNumpyEngine(weight_path)
    print(f"  OK: Loaded weights from {weight_path.name}")

    df = load_data(BASE / "data" / "AQI_Jakarta_2024_operational.csv")
    assert len(df) > 0, "Loaded dataset is empty"
    stations = sorted(df["Station_Name"].dropna().unique().tolist())
    assert len(stations) == 5, f"Expected 5 stations, got {len(stations)}"
    missing_feats = [f for f in FEATURES if f not in df.columns]
    assert not missing_feats, f"Missing feature columns: {missing_feats}"
    print(f"  OK: Loaded {len(df)} rows across {len(stations)} stations: {', '.join(stations)}")
    return engine, df


def test_inference(engine, df):
    print("\n== [3/4] Running 6-Pollutant Inference Across Full Dataset ==")
    clean_df = df.dropna(subset=FEATURES + POLLUTANTS).copy()
    preds = engine.predict_frame(clean_df[FEATURES])
    assert preds.shape == (len(clean_df), 6), f"Unexpected shape: {preds.shape}"
    assert np.isfinite(preds.values).all(), "Non-finite values found in predictions!"
    print(f"  OK: All {len(preds)} x 6 predictions are finite")
    return clean_df, preds


def test_metrics(clean_df, preds):
    print("\n== [4/4] Evaluating Per-Pollutant Metrics (Full Operational Dataset) ==")
    print(f"  {'Pollutant':<10} {'RMSE':>8} {'MAE':>8} {'R2':>8}")
    print("  " + "-" * 38)
    for p in POLLUTANTS:
        yt = clean_df[p].astype(float).values
        yp = preds[p].astype(float).values
        rmse = float(np.sqrt(np.mean((yt - yp) ** 2)))
        mae = float(np.mean(np.abs(yt - yp)))
        r2 = r2_score_np(yt, yp)
        print(f"  {p:<10} {rmse:8.3f} {mae:8.3f} {r2:8.3f}")

    ref_path = BASE / "data" / "runtime_test_metrics_per_pollutant.csv"
    if ref_path.exists():
        print("\n  Reference held-out test metrics (runtime_test_metrics_per_pollutant.csv):")
        ref_df = pd.read_csv(ref_path)
        for _, r in ref_df.iterrows():
            print(f"  {r['Pollutant']:<10} {r['RMSE']:8.3f} {r['MAE']:8.3f} {r['R2']:8.3f}")


def main():
    test_notebooks()
    engine, df = test_weights_and_data()
    clean_df, preds = test_inference(engine, df)
    test_metrics(clean_df, preds)
    print("\nALL CHECKS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
