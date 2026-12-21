"""
Integration Adapter for GAT-BiLSTM-AT (Single-Pollutant Independent Models).

Bridges `src/gat_bilstm_model.py` (`AirJakModel` from galuhanjanis/AI-AIR-JAK-NEW)
into the AI AIR-JAK dashboard with:
- Safe auto-detection of PyTorch (`torch`), trained artifact ZIP/directory, and
  the 2024-2025 hourly dataset CSV (never crashes when files are not yet placed).
- Unified Station_Name <-> Station_ID mapping and 6-pollutant prediction helpers.
- Grouped Signed-SHAP and per-station/per-pollutant metrics accessors.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Optional
import pandas as pd

from src.transformer_numpy import POLLUTANTS


def _find_gat_artifacts(base_dir: Path) -> Optional[Path]:
    model_dir = base_dir / "model"
    if not model_dir.exists():
        return None
    # 1. Check ZIP packages (newest first)
    zips = sorted(model_dir.glob("results_GAT_BiLSTM_AT_Single*.zip"))
    if zips:
        return zips[-1]
    # 2. Check extracted folder(s) containing graph_attention_prior.csv
    priors = sorted(model_dir.rglob("graph_attention_prior.csv"))
    if priors:
        return priors[-1].parent
    return None


def _find_gat_dataset(base_dir: Path) -> Optional[Path]:
    data_dir = base_dir / "data"
    if not data_dir.exists():
        return None
    exact = data_dir / "AQI_Jakarta_2024_2025_No_Congestion.csv"
    if exact.is_file():
        return exact
    candidates = sorted(data_dir.glob("AQI_Jakarta_2024_2025*.csv"))
    return candidates[-1] if candidates else None


def get_gat_bilstm_status(base_dir: Path) -> dict[str, Any]:
    """Return readiness status for the GAT-BiLSTM-AT engine without importing torch."""
    torch_ok = importlib.util.find_spec("torch") is not None
    sklearn_ok = importlib.util.find_spec("sklearn") is not None
    artifacts_path = _find_gat_artifacts(base_dir)
    dataset_path = _find_gat_dataset(base_dir)

    missing = []
    if not torch_ok:
        missing.append("PyTorch (`torch>=2.0`) belum ter-install")
    if not sklearn_ok:
        missing.append("`scikit-learn` belum ter-install")
    if artifacts_path is None:
        missing.append("Artifact model `model/results_GAT_BiLSTM_AT_Single*.zip` (atau folder hasil ekstrak)")
    if dataset_path is None:
        missing.append("Dataset `data/AQI_Jakarta_2024_2025_No_Congestion.csv`")

    return {
        "ready": len(missing) == 0,
        "torch_installed": torch_ok,
        "sklearn_installed": sklearn_ok,
        "artifacts_path": artifacts_path,
        "dataset_path": dataset_path,
        "missing": missing,
    }


def load_gat_bilstm_service(artifacts_path: Path, dataset_path: Path):
    """Instantiate AirJakModel on CPU."""
    from src.gat_bilstm_model import AirJakModel

    return AirJakModel(artifacts=artifacts_path, data_csv=dataset_path, device="cpu")


def resolve_station_id(service, station_name: str) -> str:
    """Map dashboard Station_Name (e.g. 'Bundaran_HI') to AirJakModel station_id (e.g. '1')."""
    if str(station_name) in service.stations:
        return str(station_name)
    target = station_name.strip().lower().replace("_", " ")
    for sid, sname in service.station_names.items():
        norm = str(sname).strip().lower().replace("_", " ")
        if norm == target or str(sname) == station_name:
            return str(sid)
    return str(service.stations[0])


def predict_six_pollutants(service, station_name: str, target_dt=None) -> tuple[dict[str, float], dict[str, Any]]:
    """Run all 6 independent GAT-BiLSTM-AT models for the selected station and timestamp."""
    sid = resolve_station_id(service, station_name)
    preds: dict[str, float] = {}
    meta: dict[str, Any] = {
        "station_id": sid,
        "station_name": service.station_names.get(sid, station_name),
        "lookback": service.lookback,
        "horizon": service.horizon,
        "forecast_time": None,
        "last_observed_time": None,
    }

    for pol in POLLUTANTS:
        if pol in service.pollutants:
            res = service.predict(sid, pol, last_observed_at=target_dt)
            preds[pol] = float(max(0.0, res.prediction))
            meta["forecast_time"] = res.forecast_time
            meta["last_observed_time"] = res.last_observed_time
            meta["available_obs"] = res.available_observations_last_window
            meta["expected_obs"] = res.expected_observations_last_window
        else:
            preds[pol] = 0.0
    return preds, meta


def get_grouped_shap(service, station_name: str, pollutant: str, aggregate: bool = False) -> Optional[pd.DataFrame]:
    try:
        if aggregate:
            return service.get_shap_all_stations(pollutant)
        sid = resolve_station_id(service, station_name)
        return service.get_shap(sid, pollutant)
    except Exception:
        return None


def get_gat_metrics(service) -> Optional[pd.DataFrame]:
    try:
        return service.historical_metrics()
    except Exception:
        return None
