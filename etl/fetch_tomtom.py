"""
ETL Module 2 — TomTom Traffic Speed & Congestion Fetcher.

Capabilities:
- Mode `live`: Queries TomTom Traffic Flow Segment Data API around each of the 5 Jakarta
  AQMS station coordinates (requires TOMTOM_API_KEY in .env).
- Mode `dummy`: Generates realistic Jakarta hourly speed & congestion curves with morning
  (07:00-09:00) and evening (17:00-20:00) rush-hour peaks.
- Saves output to: data/sources/tomtom/TomTomData_yyyymmdd_HH24miSS.csv
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import numpy as np
import pandas as pd
import requests

from etl.config import (
    generate_hourly_window,
    get_mode,
    load_stations,
    make_source_path,
    now_wib,
)

TOMTOM_FLOW_URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"


def fetch_tomtom_live(stations_df: pd.DataFrame) -> pd.DataFrame:
    api_key = os.environ.get("TOMTOM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("TOMTOM_API_KEY is missing in environment / .env")

    ts = now_wib().replace(minute=0, second=0, microsecond=0, tzinfo=None)
    rows = []
    for _, st in stations_df.iterrows():
        lat = float(st["Latitude"])
        lon = float(st["Longitude"])
        resp = requests.get(
            TOMTOM_FLOW_URL,
            params={"point": f"{lat},{lon}", "unit": "KMPH", "key": api_key},
            timeout=15,
        )
        resp.raise_for_status()
        seg = resp.json().get("flowSegmentData", {})
        cur_speed = float(seg.get("currentSpeed", 0.0))
        free_speed = max(float(seg.get("freeFlowSpeed", 1.0)), 1.0)
        congestion = max(0.0, min(100.0, (free_speed - cur_speed) / free_speed * 100.0))
        rows.append(
            {
                "station_id": int(st["Station_ID"]),
                "station_name": str(st["Station_Name"]),
                "observed_at": ts,
                "speed": round(cur_speed, 2),
                "free_flow_speed": round(free_speed, 2),
                "congestion_level": round(congestion, 2),
            }
        )
    return pd.DataFrame(rows)


def generate_dummy_tomtom(stations_df: pd.DataFrame, hours: int = 24) -> pd.DataFrame:
    rng = np.random.default_rng(101)
    timestamps = generate_hourly_window(hours=hours)
    # Station congestion profile multiplier (Bundaran_HI busiest, Jagakarsa lighter)
    station_factor = {
        "Bundaran_HI": 1.25,
        "Kebun_Jeruk": 1.10,
        "Kelapa_Gading": 1.05,
        "Lubang_Buaya": 0.90,
        "Jagakarsa": 0.80,
    }
    rows = []
    for _, st in stations_df.iterrows():
        sname = str(st["Station_Name"])
        factor = station_factor.get(sname, 1.0)
        free_flow = 50.0
        for ts in timestamps:
            h = ts.hour
            is_weekend = ts.weekday() >= 5
            base_cong = 10.0
            if not is_weekend:
                if 7 <= h <= 9:
                    base_cong = 58.0
                elif 17 <= h <= 20:
                    base_cong = 68.0
                elif 10 <= h <= 16:
                    base_cong = 35.0
            else:
                if 11 <= h <= 19:
                    base_cong = 38.0

            cong = float(np.clip(base_cong * factor + rng.normal(0, 5.5), 2.0, 92.0))
            speed = max(6.0, free_flow * (1.0 - cong / 100.0) + rng.normal(0, 1.5))
            rows.append(
                {
                    "station_id": int(st["Station_ID"]),
                    "station_name": sname,
                    "observed_at": ts,
                    "speed": round(speed, 2),
                    "free_flow_speed": free_flow,
                    "congestion_level": round(cong, 2),
                }
            )
    return pd.DataFrame(rows)


def run(mode: str | None = None, hours: int = 24) -> Path:
    effective_mode = get_mode(mode)
    stations_df = load_stations()
    df = fetch_tomtom_live(stations_df) if effective_mode == "live" else generate_dummy_tomtom(stations_df, hours=hours)

    out_path = make_source_path("tomtom", ext="csv")
    df.to_csv(out_path, index=False)
    print(f"[TomTom:{effective_mode}] Saved {len(df)} rows -> {out_path}")
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch TomTom traffic speed & congestion")
    parser.add_argument("--mode", choices=["dummy", "live"], default=None)
    parser.add_argument("--hours", type=int, default=24)
    args = parser.parse_args()
    run(mode=args.mode, hours=args.hours)
