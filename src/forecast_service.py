"""
1-to-6 Hour Traffic-Informed Recursive Multi-Step Forecasting Engine.

Uses the trained TransformerNumpyEngine (22 features, 1-timestep autoregressive
pathway) to roll out hourly air-quality forecasts for lead times h = 1..6 hours
ahead, conditioned on station diurnal meteorology and traffic trajectories
(baseline vs traffic scenario perturbations).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd

from src.data_service import relative_risk
from src.transformer_numpy import FEATURES, POLLUTANTS, TransformerNumpyEngine

METEO_COLS = ["Temperature", "Dew Point", "Humidity", "Wind Speed", "Pressure"]
TRAFFIC_COLS = ["Speed", "Congestion Level"]

# Default per-pollutant 1-hour test RMSE (fallback if runtime_test_metrics_per_pollutant.csv is absent)
DEFAULT_RMSE_1H = {
    "PM10": 10.6,
    "PM2.5": 8.9,
    "SO2": 6.2,
    "CO": 4.8,
    "O3": 7.5,
    "NO2": 7.8,
}

TRAFFIC_SCENARIOS: dict[str, dict] = {
    "Baseline (Pola Normal)": {
        "speed_pct": 0.0,
        "congestion_pct": 0.0,
        "description": "Mengikuti pola diurnal lalu lintas normal stasiun untuk 1–6 jam ke depan.",
    },
    "Lonjakan Macet (+40% Congestion)": {
        "speed_pct": -30.0,
        "congestion_pct": 40.0,
        "description": "Simulasi kepadatan tinggi (jam sibuk padat / hujan / antrean gerbang tol).",
    },
    "Kemacetan Ekstrem (+80% Congestion)": {
        "speed_pct": -50.0,
        "congestion_pct": 80.0,
        "description": "Simulasi kemacetan berat (insiden jalan / genangan / bottleneck koridor utama).",
    },
    "Intervensi Dishub (-30% Congestion)": {
        "speed_pct": 20.0,
        "congestion_pct": -30.0,
        "description": "Simulasi rekayasa lalu lintas / ganjil-genap / pengalihan arus oleh Dishub DKI.",
    },
    "Custom Traffic": {
        "speed_pct": 0.0,
        "congestion_pct": 0.0,
        "description": "Atur perubahan kecepatan dan kemacetan secara manual.",
    },
}


def load_pollutant_rmse(metrics_csv: Optional[Path] = None) -> dict[str, float]:
    rmse_map = dict(DEFAULT_RMSE_1H)
    if metrics_csv and Path(metrics_csv).exists():
        try:
            mdf = pd.read_csv(metrics_csv)
            for _, r in mdf.iterrows():
                p = str(r["Pollutant"])
                if p in rmse_map and pd.notna(r["RMSE"]):
                    rmse_map[p] = float(r["RMSE"])
        except Exception:
            pass
    return rmse_map


def _build_diurnal_lookup(station_df: pd.DataFrame) -> pd.DataFrame:
    """Compute station average meteorology & traffic per (is_weekend, hour)."""
    tmp = station_df.dropna(subset=["datetime"]).copy()
    tmp["hour"] = tmp["datetime"].dt.hour
    tmp["is_weekend"] = (tmp["datetime"].dt.dayofweek >= 5).astype(int)
    cols = METEO_COLS + TRAFFIC_COLS
    for c in cols:
        tmp[c] = pd.to_numeric(tmp[c], errors="coerce")
    prof = tmp.groupby(["is_weekend", "hour"], as_index=False)[cols].mean()
    return prof


def _lookup_diurnal(prof: pd.DataFrame, is_weekend: int, hour: int, fallback: dict[str, float]) -> dict[str, float]:
    sub = prof[(prof["is_weekend"] == is_weekend) & (prof["hour"] == hour)]
    if sub.empty:
        sub = prof[prof["hour"] == hour]
    if sub.empty:
        return dict(fallback)
    row = sub.iloc[0]
    out = {}
    for k, fb in fallback.items():
        v = row.get(k)
        out[k] = float(v) if pd.notna(v) else float(fb)
    return out


def _project_step_state(
    obs_t0: dict[str, float],
    diurnal_t0: dict[str, float],
    diurnal_th: dict[str, float],
    step_h: int,
    decay: float = 0.72,
) -> dict[str, float]:
    """
    Smooth diurnal anomaly-persistence projection:
      x_hat(t + h) = diurnal(t + h) + (decay^h) * (obs(t0) - diurnal(t0))
    """
    w = decay ** step_h
    proj = {}
    for k in METEO_COLS + TRAFFIC_COLS:
        val = diurnal_th[k] + w * (obs_t0[k] - diurnal_t0[k])
        if k == "Humidity":
            val = float(np.clip(val, 15.0, 100.0))
        elif k == "Wind Speed":
            val = float(max(0.2, val))
        elif k == "Speed":
            val = float(np.clip(val, 5.0, 80.0))
        elif k == "Congestion Level":
            val = float(max(0.0, val))
        proj[k] = float(val)
    return proj


def _apply_traffic_perturbation(
    state: dict[str, float],
    speed_delta_pct: float,
    congestion_delta_pct: float,
) -> dict[str, float]:
    out = dict(state)
    base_spd = float(state["Speed"])
    base_cong = float(state["Congestion Level"])

    new_spd = float(np.clip(base_spd * (1.0 + speed_delta_pct / 100.0), 5.0, 80.0))
    # If baseline congestion is near 0 (e.g. off-peak), ensure positive shock still adds realistic congestion
    if congestion_delta_pct > 0 and base_cong < 5.0:
        new_cong = float(base_cong + congestion_delta_pct * 0.45)
    else:
        new_cong = float(max(0.0, base_cong * (1.0 + congestion_delta_pct / 100.0)))

    out["Speed"] = round(new_spd, 2)
    out["Congestion Level"] = round(new_cong, 2)
    return out


def _rollout_path(
    engine: TransformerNumpyEngine,
    base_row: pd.Series,
    station_df: pd.DataFrame,
    diurnal_prof: pd.DataFrame,
    horizon: int,
    speed_delta_pct: float,
    congestion_delta_pct: float,
) -> tuple[pd.DataFrame, list[dict]]:
    t0 = pd.Timestamp(base_row["datetime"])
    x_km = float(base_row["x_km"])
    y_km = float(base_row["y_km"])

    obs_t0 = {c: float(pd.to_numeric(base_row.get(c), errors="coerce")) for c in METEO_COLS + TRAFFIC_COLS}
    for c in METEO_COLS + TRAFFIC_COLS:
        if np.isnan(obs_t0[c]):
            obs_t0[c] = float(pd.to_numeric(station_df[c], errors="coerce").mean())

    prev_pol = {p: float(pd.to_numeric(base_row.get(p), errors="coerce")) for p in POLLUTANTS}
    for p in POLLUTANTS:
        if np.isnan(prev_pol[p]):
            prev_pol[p] = float(pd.to_numeric(station_df[p], errors="coerce").mean())

    diurnal_t0 = _lookup_diurnal(diurnal_prof, int(t0.dayofweek >= 5), int(t0.hour), obs_t0)
    prev_state = _apply_traffic_perturbation(obs_t0, speed_delta_pct, congestion_delta_pct)

    records = []
    audit_rows = []
    for h in range(1, horizon + 1):
        th = t0 + pd.Timedelta(hours=h)
        diurnal_th = _lookup_diurnal(diurnal_prof, int(th.dayofweek >= 5), int(th.hour), obs_t0)
        cur_state_base = _project_step_state(obs_t0, diurnal_t0, diurnal_th, step_h=h)
        cur_state = _apply_traffic_perturbation(cur_state_base, speed_delta_pct, congestion_delta_pct)

        feat_dict = {
            "Temperature": cur_state["Temperature"],
            "Dew Point": cur_state["Dew Point"],
            "Humidity": cur_state["Humidity"],
            "Wind Speed": cur_state["Wind Speed"],
            "Pressure": cur_state["Pressure"],
            "x_km": x_km,
            "y_km": y_km,
            "hour": int(th.hour),
            "dayofweek": int(th.dayofweek),
            "PM10_lag_1": prev_pol["PM10"],
            "PM2.5_lag_1": prev_pol["PM2.5"],
            "SO2_lag_1": prev_pol["SO2"],
            "CO_lag_1": prev_pol["CO"],
            "O3_lag_1": prev_pol["O3"],
            "NO2_lag_1": prev_pol["NO2"],
            "Temperature_lag_1": prev_state["Temperature"],
            "Dew Point_lag_1": prev_state["Dew Point"],
            "Humidity_lag_1": prev_state["Humidity"],
            "Wind Speed_lag_1": prev_state["Wind Speed"],
            "Pressure_lag_1": prev_state["Pressure"],
            "Speed_lag_1": prev_state["Speed"],
            "Congestion Level_lag_1": prev_state["Congestion Level"],
        }

        X_step = pd.DataFrame([feat_dict])[FEATURES]
        y_hat = engine.predict_frame(X_step).iloc[0].to_dict()
        # Keep physical pollutant predictions non-negative
        y_hat = {p: float(max(0.0, y_hat[p])) for p in POLLUTANTS}

        rec = {
            "lead_h": h,
            "lead_label": f"t+{h}h",
            "forecast_dt": th,
            "Speed_kmh": round(cur_state["Speed"], 1),
            "Congestion_pct": round(cur_state["Congestion Level"], 1),
            "Temperature": round(cur_state["Temperature"], 1),
            "Humidity": round(cur_state["Humidity"], 1),
            "Wind_Speed": round(cur_state["Wind Speed"], 1),
        }
        for p in POLLUTANTS:
            rec[p] = round(y_hat[p], 2)
        records.append(rec)

        audit = {"lead_label": f"t+{h}h", "forecast_dt": th.strftime("%Y-%m-%d %H:%M")}
        audit.update({k: round(float(v), 2) for k, v in feat_dict.items()})
        audit_rows.append(audit)

        # Advance autoregressive state
        prev_pol = y_hat
        prev_state = cur_state

    return pd.DataFrame(records), audit_rows


def forecast_traffic_air_1_to_6h(
    engine: TransformerNumpyEngine,
    station_df: pd.DataFrame,
    base_row: pd.Series,
    quantiles: dict,
    horizon: int = 6,
    speed_delta_pct: float = 0.0,
    congestion_delta_pct: float = 0.0,
    rmse_map: Optional[dict[str, float]] = None,
) -> dict:
    """
    Generate paired 1-to-6 hour forecasts (Baseline vs Traffic Scenario), attach
    lead-time uncertainty bands, compute traffic-induced deltas, and match actual
    future observations when available (for historical backtest validation).
    """
    horizon = int(np.clip(horizon, 1, 6))
    rmse = rmse_map or DEFAULT_RMSE_1H
    diurnal_prof = _build_diurnal_lookup(station_df)

    base_fc, _ = _rollout_path(
        engine=engine,
        base_row=base_row,
        station_df=station_df,
        diurnal_prof=diurnal_prof,
        horizon=horizon,
        speed_delta_pct=0.0,
        congestion_delta_pct=0.0,
    )
    scen_fc, audit_rows = _rollout_path(
        engine=engine,
        base_row=base_row,
        station_df=station_df,
        diurnal_prof=diurnal_prof,
        horizon=horizon,
        speed_delta_pct=speed_delta_pct,
        congestion_delta_pct=congestion_delta_pct,
    )

    # Check if actual ground-truth exists in station_df for backtest verification
    actual_lookup = station_df.dropna(subset=["datetime"]).set_index("datetime")

    combined = scen_fc.copy()
    for p in POLLUTANTS:
        combined[f"{p}_baseline"] = base_fc[p]
        combined[f"{p}_delta"] = (scen_fc[p] - base_fc[p]).round(2)
        half_band = np.sqrt(combined["lead_h"].to_numpy(dtype=float)) * float(rmse.get(p, 8.0)) * 0.65
        combined[f"{p}_low"] = np.maximum(0.0, scen_fc[p].to_numpy(dtype=float) - half_band).round(2)
        combined[f"{p}_high"] = (scen_fc[p].to_numpy(dtype=float) + half_band).round(2)
        combined[f"{p}_risk"] = [relative_risk(v, quantiles[p]) for v in scen_fc[p]]

        actuals = []
        for ts in combined["forecast_dt"]:
            if ts in actual_lookup.index:
                val = actual_lookup.loc[ts, p]
                if isinstance(val, pd.Series):
                    val = val.iloc[-1]
                actuals.append(float(val) if pd.notna(val) else np.nan)
            else:
                actuals.append(np.nan)
        combined[f"{p}_actual"] = actuals

    combined["Speed_baseline"] = base_fc["Speed_kmh"]
    combined["Congestion_baseline"] = base_fc["Congestion_pct"]

    return {
        "forecast_df": combined,
        "audit_df": pd.DataFrame(audit_rows),
        "origin_dt": pd.Timestamp(base_row["datetime"]),
        "horizon": horizon,
    }


def evaluate_early_warning(forecast_df: pd.DataFrame, pollutant: str, quantiles: dict) -> dict:
    """Produce operational early-warning level and DLH/Dishub recommendations for 1-6h horizon."""
    peak_idx = forecast_df[pollutant].idxmax()
    peak_row = forecast_df.loc[peak_idx]
    peak_val = float(peak_row[pollutant])
    peak_lead = str(peak_row["lead_label"])
    peak_time = pd.Timestamp(peak_row["forecast_dt"]).strftime("%H:%M WIB")
    peak_cong = float(forecast_df["Congestion_pct"].max())
    avg_delta = float(forecast_df[f"{pollutant}_delta"].mean())
    risk_lvl = relative_risk(peak_val, quantiles[pollutant])

    if risk_lvl == "Very High" or peak_cong >= 90.0:
        status = "SIAGA"
        badge_cls = "risk-very-high"
        action = (
            f"Puncak {pollutant} diprediksi mencapai {peak_val:.1f} pada {peak_lead} ({peak_time}) "
            f"dengan kemacetan puncak {peak_cong:.1f}%. Disarankan: aktivasi rekayasa lalu lintas Dishub "
            f"(pengalihan arus / optimalisasi sinyal ATCS) dan peringatan publik DLH DKI."
        )
    elif risk_lvl == "High" or peak_cong >= 60.0:
        status = "WASPADA"
        badge_cls = "risk-high"
        action = (
            f"Tren {pollutant} meningkat hingga {peak_val:.1f} pada {peak_lead} ({peak_time}) "
            f"seiring kepadatan lalu lintas ({peak_cong:.1f}%). Disarankan: pemantauan intensif koridor 2 km "
            f"dan imbauan kelompok rentan."
        )
    elif risk_lvl == "Moderate":
        status = "NORMAL – PANTAU"
        badge_cls = "risk-moderate"
        action = (
            f"Konsentrasi {pollutant} berada di level moderat (puncak {peak_val:.1f} pada {peak_lead}). "
            f"Pemantauan rutin stasiun AQMS dan kelancaran arus lalu lintas tetap dijalankan."
        )
    else:
        status = "AMAN"
        badge_cls = "risk-low"
        action = (
            f"Kualitas udara 1–6 jam ke depan diprakirakan rendah/aman untuk {pollutant} "
            f"(puncak {peak_val:.1f} pada {peak_lead}). Tidak diperlukan intervensi darurat."
        )

    return {
        "status": status,
        "badge_cls": badge_cls,
        "peak_val": peak_val,
        "peak_lead": peak_lead,
        "peak_time": peak_time,
        "peak_cong": peak_cong,
        "avg_delta": avg_delta,
        "risk_lvl": risk_lvl,
        "action": action,
    }
