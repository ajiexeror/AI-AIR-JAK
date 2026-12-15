"""
ETL Module 3 — DLH DKI / KLHK AQMS (6 Pollutants) & Dishub DKI (Vehicle Volume) Ingestor.

Capabilities:
- AQMS (DLH/KLHK): Reads 6 pollutants (PM10, PM2.5, SO2, CO, O3, NO2) from API (`live`),
  dropped-in CSV (`csv_path`), or generates realistic dummy observations (`dummy`).
  Saves to: data/sources/aqms/AQMSData_yyyymmdd_HH24miSS.csv
- Dishub DKI: Reads `vehicle_number` (hourly traffic counts) from API (`live`),
  dropped-in CSV (`csv_path`), or generates realistic dummy counts (`dummy`).
  Saves to: data/sources/dishub/DishubData_yyyymmdd_HH24miSS.csv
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
)


def _fetch_json_api(url: str, token: str | None = None) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    payload = resp.json()
    return payload["data"] if isinstance(payload, dict) and "data" in payload else payload


def _normalize_aqms_df(df: pd.DataFrame, stations_df: pd.DataFrame) -> pd.DataFrame:
    rename_map = {
        "Station_ID": "station_id",
        "Station_Name": "station_name",
        "datetime": "observed_at",
        "PM10": "pm10",
        "PM2.5": "pm2_5",
        "SO2": "so2",
        "CO": "co",
        "O3": "o3",
        "NO2": "no2",
    }
    df = df.rename(columns=rename_map).copy()
    if "station_id" not in df.columns and "station_name" in df.columns:
        st_map = dict(zip(stations_df["Station_Name"], stations_df["Station_ID"]))
        df["station_id"] = df["station_name"].map(st_map)
    df["observed_at"] = pd.to_datetime(df["observed_at"]).dt.floor("h")
    cols = ["station_id", "station_name", "observed_at", "pm10", "pm2_5", "so2", "co", "o3", "no2"]
    return df[cols].dropna(subset=["station_id", "observed_at"])


def generate_dummy_aqms(stations_df: pd.DataFrame, hours: int = 24) -> pd.DataFrame:
    rng = np.random.default_rng(202)
    timestamps = generate_hourly_window(hours=hours)
    rows = []
    for _, st in stations_df.iterrows():
        sname = str(st["Station_Name"])
        sid = int(st["Station_ID"])
        urban_bias = 1.15 if sname in ("Bundaran_HI", "Kebun_Jeruk") else 0.95
        for ts in timestamps:
            h = ts.hour
            traffic_bump = 1.25 if h in (7, 8, 9, 17, 18, 19, 20) else 0.92
            o3_solar = 1.55 if 11 <= h <= 15 else 0.75
            rows.append(
                {
                    "station_id": sid,
                    "station_name": sname,
                    "observed_at": ts,
                    "pm10": round(float(np.clip(52 * urban_bias * traffic_bump + rng.normal(0, 6), 12, 180)), 1),
                    "pm2_5": round(float(np.clip(74 * urban_bias * traffic_bump + rng.normal(0, 8), 16, 160)), 1),
                    "so2": round(float(np.clip(48 * urban_bias + rng.normal(0, 5), 8, 95)), 1),
                    "co": round(float(np.clip(18 * urban_bias * traffic_bump + rng.normal(0, 3), 2, 75)), 1),
                    "o3": round(float(np.clip(26 * o3_solar + rng.normal(0, 4), 4, 90)), 1),
                    "no2": round(float(np.clip(28 * urban_bias * traffic_bump + rng.normal(0, 5), 4, 100)), 1),
                }
            )
    return pd.DataFrame(rows)


def generate_dummy_dishub(stations_df: pd.DataFrame, hours: int = 24) -> pd.DataFrame:
    rng = np.random.default_rng(303)
    timestamps = generate_hourly_window(hours=hours)
    base_vol = {
        "Bundaran_HI": 3600,
        "Kebun_Jeruk": 3100,
        "Kelapa_Gading": 2800,
        "Lubang_Buaya": 2200,
        "Jagakarsa": 1900,
    }
    rows = []
    for _, st in stations_df.iterrows():
        sname = str(st["Station_Name"])
        sid = int(st["Station_ID"])
        vol = base_vol.get(sname, 2400)
        for ts in timestamps:
            h = ts.hour
            if 7 <= h <= 9 or 17 <= h <= 20:
                mult = 1.35
            elif 10 <= h <= 16:
                mult = 0.90
            elif 0 <= h <= 4:
                mult = 0.22
            else:
                mult = 0.55
            count = int(max(120, vol * mult + rng.normal(0, 180)))
            rows.append(
                {
                    "station_id": sid,
                    "station_name": sname,
                    "observed_at": ts,
                    "vehicle_number": count,
                }
            )
    return pd.DataFrame(rows)


def run_aqms(mode: str | None = None, hours: int = 24, csv_path: str | None = None) -> Path:
    effective_mode = get_mode(mode)
    stations_df = load_stations()

    if csv_path:
        raw_df = pd.read_csv(csv_path)
        df = _normalize_aqms_df(raw_df, stations_df)
    elif effective_mode == "live":
        api_url = os.environ.get("AQMS_API_URL", "").strip()
        if not api_url:
            raise RuntimeError("AQMS_API_URL is missing in environment / .env")
        records = _fetch_json_api(api_url, os.environ.get("AQMS_API_TOKEN"))
        df = _normalize_aqms_df(pd.DataFrame(records), stations_df)
    else:
        df = generate_dummy_aqms(stations_df, hours=hours)

    out_path = make_source_path("aqms", ext="csv")
    df.to_csv(out_path, index=False)
    print(f"[AQMS:{effective_mode}] Saved {len(df)} rows -> {out_path}")
    return out_path


def run_dishub(mode: str | None = None, hours: int = 24, csv_path: str | None = None) -> Path:
    effective_mode = get_mode(mode)
    stations_df = load_stations()

    if csv_path:
        df = pd.read_csv(csv_path)
        df["observed_at"] = pd.to_datetime(df["observed_at"]).dt.floor("h")
    elif effective_mode == "live":
        api_url = os.environ.get("DISHUB_API_URL", "").strip()
        if not api_url:
            raise RuntimeError("DISHUB_API_URL is missing in environment / .env")
        records = _fetch_json_api(api_url, os.environ.get("DISHUB_API_TOKEN"))
        df = pd.DataFrame(records)
        df["observed_at"] = pd.to_datetime(df["observed_at"]).dt.floor("h")
    else:
        df = generate_dummy_dishub(stations_df, hours=hours)

    out_path = make_source_path("dishub", ext="csv")
    df.to_csv(out_path, index=False)
    print(f"[Dishub:{effective_mode}] Saved {len(df)} rows -> {out_path}")
    return out_path


def run(
    mode: str | None = None,
    hours: int = 24,
    aqms_csv: str | None = None,
    dishub_csv: str | None = None,
) -> dict[str, Path]:
    return {
        "aqms": run_aqms(mode=mode, hours=hours, csv_path=aqms_csv),
        "dishub": run_dishub(mode=mode, hours=hours, csv_path=dishub_csv),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest DLH/KLHK AQMS & Dishub DKI traffic data")
    parser.add_argument("--mode", choices=["dummy", "live"], default=None)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--aqms-csv", type=str, default=None)
    parser.add_argument("--dishub-csv", type=str, default=None)
    args = parser.parse_args()
    run(mode=args.mode, hours=args.hours, aqms_csv=args.aqms_csv, dishub_csv=args.dishub_csv)
