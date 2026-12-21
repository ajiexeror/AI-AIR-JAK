"""
Integration Adapter for GAT-BiLSTM-AT (Single-Pollutant Independent Models).

Supports TWO execution modes seamlessly:
1. `live_torch`: Full on-the-fly PyTorch inference via `AirJakModel` when `torch`,
   `scikit-learn`, artifact ZIP/folder, and `AQI_Jakarta_2024_2025_No_Congestion.csv`
   are all available.
2. `artifact_zip`: Instant zero-PyTorch mode reading verified GAT-BiLSTM-AT outputs
   directly from the packaged ZIP/folder (`predictions_all_splits.csv`, Grouped
   Signed-SHAP CSVs, `metrics_each_pollutant.csv`, `metrics_by_station_pollutant.csv`,
   `metric_overall.csv`, and `graph_attention_prior.csv`).
"""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
from typing import Any, Optional
import zipfile
import numpy as np
import pandas as pd

from src.transformer_numpy import POLLUTANTS

# Standard Jakarta Station_ID <-> Station_Name mapping
DEFAULT_ID_TO_NAME = {
    "1": "Bundaran_HI",
    "2": "Kebun_Jeruk",
    "3": "Kelapa_Gading",
    "4": "Jagakarsa",
    "5": "Lubang_Buaya",
}


def _find_gat_artifacts(base_dir: Path) -> Optional[Path]:
    model_dir = base_dir / "model"
    if not model_dir.exists():
        return None
    # Match any GAT_BiLSTM artifact ZIP (e.g., GAT_BiLSTM_AT_Single_Grouped_SHAP_Fix-*.zip or results_GAT_BiLSTM*.zip)
    zips = sorted(
        p for p in model_dir.glob("*.zip")
        if "gat_bilstm" in p.name.lower() or "gat-bilstm" in p.name.lower()
    )
    if zips:
        return zips[-1]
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
    """Return readiness status for GAT-BiLSTM-AT (both artifact mode and live PyTorch mode)."""
    torch_ok = importlib.util.find_spec("torch") is not None
    sklearn_ok = importlib.util.find_spec("sklearn") is not None
    artifacts_path = _find_gat_artifacts(base_dir)
    dataset_path = _find_gat_dataset(base_dir)

    live_missing = []
    if not torch_ok:
        live_missing.append("PyTorch (`make install-gat`)")
    if not sklearn_ok:
        live_missing.append("`scikit-learn`")
    if artifacts_path is None:
        live_missing.append("Artifact ZIP `*GAT_BiLSTM*.zip` di `model/`")
    if dataset_path is None:
        live_missing.append("Dataset `data/AQI_Jakarta_2024_2025_No_Congestion.csv`")

    live_ready = len(live_missing) == 0
    artifact_ready = artifacts_path is not None

    mode = "live_torch" if live_ready else ("artifact_zip" if artifact_ready else "unavailable")

    return {
        "ready": artifact_ready,
        "live_ready": live_ready,
        "mode": mode,
        "torch_installed": torch_ok,
        "sklearn_installed": sklearn_ok,
        "artifacts_path": artifacts_path,
        "dataset_path": dataset_path,
        "missing": live_missing,
    }


def _pollutant_folder_name(pollutant: str) -> str:
    return "PM2_5" if pollutant == "PM2.5" else pollutant


class GatArtifactService:
    """Lightweight reader for packaged GAT-BiLSTM-AT ZIP or extracted folder (no PyTorch required)."""

    def __init__(self, artifact_path: Path):
        self.artifact_path = Path(artifact_path)
        self.is_zip = self.artifact_path.is_file() and zipfile.is_zipfile(self.artifact_path)
        self.mode = "artifact_zip"
        self._index: dict[str, str] = {}

        if self.is_zip:
            with zipfile.ZipFile(self.artifact_path, "r") as zf:
                for name in zf.namelist():
                    if not name.endswith("/"):
                        self._index[name] = name
        else:
            for p in self.artifact_path.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(self.artifact_path).as_posix()
                    self._index[rel] = str(p)

        self.manifest = self._read_json_ending("run_manifest.json") or {}
        self.lookback = int(self.manifest.get("lookback", 48))
        self.horizon = int(self.manifest.get("horizon", 1))
        self.stations = [str(s) for s in self.manifest.get("stations", ["1", "2", "3", "4", "5"])]
        self.station_names = dict(DEFAULT_ID_TO_NAME)
        self.pollutants = list(POLLUTANTS)

        # Preload compact summary CSVs & predictions table
        self._preds_df: Optional[pd.DataFrame] = None
        self.metric_overall = self._read_csv_ending("metric_overall.csv")
        self.metrics_each_pollutant = self._read_csv_ending("metrics_each_pollutant.csv")
        self.metrics_by_station = self._read_csv_ending("/metrics_by_station_pollutant.csv", root_only=True)
        self.graph_prior = self._read_csv_ending("graph_attention_prior.csv", index_col=0)

    def _find_entry(self, suffix: str, root_only: bool = False) -> Optional[str]:
        clean = suffix.lstrip("/")
        matches = [k for k in self._index if k.endswith(clean)]
        if not matches:
            return None
        if root_only:
            # Prefer shallowest path (e.g., <root>/metrics_by_station_pollutant.csv over <root>/NO2/...)
            matches.sort(key=lambda s: s.count("/"))
        return matches[0]

    def _read_bytes(self, entry: str) -> bytes:
        if self.is_zip:
            with zipfile.ZipFile(self.artifact_path, "r") as zf:
                return zf.read(entry)
        return Path(self._index[entry]).read_bytes()

    def _read_json_ending(self, suffix: str) -> Optional[dict]:
        entry = self._find_entry(suffix, root_only=True)
        if not entry:
            return None
        return json.loads(self._read_bytes(entry).decode("utf-8"))

    def _read_csv_ending(self, suffix: str, root_only: bool = False, index_col=None) -> Optional[pd.DataFrame]:
        entry = self._find_entry(suffix, root_only=root_only)
        if not entry:
            return None
        return pd.read_csv(io.BytesIO(self._read_bytes(entry)), index_col=index_col)

    def get_predictions_df(self) -> pd.DataFrame:
        if self._preds_df is None:
            df = self._read_csv_ending("predictions_all_splits.csv", root_only=True)
            if df is None:
                df = pd.DataFrame(columns=["datetime", "Station_ID", "Pollutant", "actual", "predicted", "Split"])
            else:
                df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
                df["Station_ID"] = df["Station_ID"].astype(str)
            self._preds_df = df
        return self._preds_df

    def get_shap(self, station_id: str, pollutant: str) -> Optional[pd.DataFrame]:
        pf = _pollutant_folder_name(pollutant)
        fname = f"{pf}/SHAP/Per_Station_Per_Pollutant/SHAP_grouped_{station_id}_{pollutant}.csv"
        df = self._read_csv_ending(fname)
        if df is None and pollutant == "PM2.5":
            df = self._read_csv_ending(f"{pf}/SHAP/Per_Station_Per_Pollutant/SHAP_grouped_{station_id}_PM2_5.csv")
        if df is not None and "Mean_abs_grouped_SHAP" in df.columns:
            df = df.sort_values("Mean_abs_grouped_SHAP", ascending=False).reset_index(drop=True)
        return df

    def get_shap_all_stations(self, pollutant: str) -> Optional[pd.DataFrame]:
        pf = _pollutant_folder_name(pollutant)
        fname = f"{pf}/SHAP/Aggregated_All_Stations/SHAP_aggregated_all_stations_{pollutant}.csv"
        df = self._read_csv_ending(fname)
        if df is None and pollutant == "PM2.5":
            df = self._read_csv_ending(f"{pf}/SHAP/Aggregated_All_Stations/SHAP_aggregated_all_stations_PM2_5.csv")
        if df is not None and "Mean_abs_grouped_SHAP" in df.columns:
            df = df.sort_values("Mean_abs_grouped_SHAP", ascending=False).reset_index(drop=True)
        return df

    def historical_metrics(self) -> Optional[pd.DataFrame]:
        return self.metrics_by_station


def load_gat_bilstm_service(artifacts_path: Path, dataset_path: Optional[Path] = None, prefer_live: bool = True):
    """Load AirJakModel (live PyTorch) if available, else return lightweight GatArtifactService."""
    torch_ok = importlib.util.find_spec("torch") is not None
    sklearn_ok = importlib.util.find_spec("sklearn") is not None
    if prefer_live and torch_ok and sklearn_ok and dataset_path is not None and Path(dataset_path).is_file():
        from src.gat_bilstm_model import AirJakModel
        svc = AirJakModel(artifacts=artifacts_path, data_csv=dataset_path, device="cpu")
        svc.mode = "live_torch"
        return svc
    return GatArtifactService(artifacts_path)


def resolve_station_id(service, station_name: str) -> str:
    if str(station_name) in service.stations:
        return str(station_name)
    target = station_name.strip().lower().replace("_", " ")
    for sid, sname in service.station_names.items():
        norm = str(sname).strip().lower().replace("_", " ")
        if norm == target or str(sname) == station_name:
            return str(sid)
    return str(service.stations[0])


def predict_six_pollutants(service, station_name: str, target_dt=None) -> tuple[dict[str, float], dict[str, Any]]:
    """Return 6-pollutant GAT-BiLSTM-AT predictions (live PyTorch or precomputed artifact lookup)."""
    sid = resolve_station_id(service, station_name)

    if getattr(service, "mode", "") == "live_torch":
        preds: dict[str, float] = {}
        meta: dict[str, Any] = {
            "mode": "live_torch",
            "station_id": sid,
            "station_name": service.station_names.get(sid, station_name),
            "lookback": service.lookback,
            "horizon": service.horizon,
            "forecast_time": None,
            "split": "live",
        }
        for pol in POLLUTANTS:
            if pol in service.pollutants:
                res = service.predict(sid, pol, last_observed_at=target_dt)
                preds[pol] = float(max(0.0, res.prediction))
                meta["forecast_time"] = res.forecast_time
            else:
                preds[pol] = 0.0
        return preds, meta

    # Artifact ZIP lookup mode (exact timestamp or nearest timestamp in predictions_all_splits.csv)
    pdf = service.get_predictions_df()
    sub = pdf[pdf["Station_ID"] == sid]
    ts = pd.Timestamp(target_dt) if target_dt is not None else sub["datetime"].max()
    preds = {}
    matched_dt = ts
    matched_split = "test"

    for pol in POLLUTANTS:
        psub = sub[sub["Pollutant"] == pol]
        if psub.empty:
            preds[pol] = 0.0
            continue
        exact = psub[psub["datetime"] == ts]
        if not exact.empty:
            rec = exact.iloc[-1]
        else:
            idx = (psub["datetime"] - ts).abs().idxmin()
            rec = psub.loc[idx]
        preds[pol] = float(max(0.0, rec["predicted"]))
        matched_dt = pd.Timestamp(rec["datetime"])
        matched_split = str(rec.get("Split", "test"))

    meta = {
        "mode": "artifact_zip",
        "station_id": sid,
        "station_name": service.station_names.get(sid, station_name),
        "lookback": service.lookback,
        "horizon": service.horizon,
        "forecast_time": str(matched_dt),
        "split": matched_split,
    }
    return preds, meta


def get_grouped_shap(service, station_name: str, pollutant: str, aggregate: bool = False) -> Optional[pd.DataFrame]:
    try:
        if aggregate:
            return service.get_shap_all_stations(pollutant)
        sid = resolve_station_id(service, station_name)
        return service.get_shap(sid, pollutant)
    except Exception:
        return None


def get_gat_metrics(service) -> dict[str, Optional[pd.DataFrame]]:
    if isinstance(service, GatArtifactService):
        return {
            "overall": service.metric_overall,
            "per_pollutant": service.metrics_each_pollutant,
            "by_station": service.metrics_by_station,
            "graph_prior": service.graph_prior,
        }
    return {
        "overall": None,
        "per_pollutant": None,
        "by_station": service.historical_metrics(),
        "graph_prior": getattr(service, "adjacency_df", None),
    }
