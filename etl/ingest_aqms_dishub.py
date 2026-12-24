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
from datetime import datetime, timedelta, timezone
import json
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

WIB = timezone(timedelta(hours=7))


def _fetch_json_api(url: str, token: str | None = None) -> list[dict]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    payload = resp.json()
    return payload["data"] if isinstance(payload, dict) and "data" in payload else payload


def generate_dishub_token(token_url: str | None = None) -> str:
    """Request a fresh 7-day JWT Bearer token from Dishub DKI SPLL Murata25 API."""
    url = (token_url or os.environ.get("DISHUB_TOKEN_URL", "")).strip()
    if not url:
        raise RuntimeError("DISHUB_TOKEN_URL is missing in environment / .env")
    resp = requests.post(url, headers={"Content-Type": "application/json"}, json={}, timeout=20)
    resp.raise_for_status()
    payload = resp.json()
    token = (
        payload.get("token")
        or payload.get("access_token")
        or (payload.get("data", {}).get("token") if isinstance(payload.get("data"), dict) else None)
    )
    if not token:
        raise RuntimeError(f"Token field not found in Dishub token response keys: {list(payload.keys())}")
    return str(token)


def fetch_dishub_lidar_by_date(
    date_str: str,
    api_url: str | None = None,
    token: str | None = None,
    token_url: str | None = None,
) -> dict:
    """
    Fetch 1 full day (Asia/Jakarta) of Dishub DKI Sensor LIDAR (SPLL Murata25) data.
    Automatically refreshes the JWT token via DISHUB_TOKEN_URL if missing or expired (401).
    """
    url = (api_url or os.environ.get("DISHUB_API_URL", "")).strip()
    if not url:
        raise RuntimeError("DISHUB_API_URL is missing in environment / .env")

    bearer = (token if token is not None else os.environ.get("DISHUB_API_TOKEN", "")).strip()
    if not bearer:
        bearer = generate_dishub_token(token_url)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {bearer}",
    }
    resp = requests.post(url, headers=headers, json={"date": date_str}, timeout=45)
    if resp.status_code == 401 and (token_url or os.environ.get("DISHUB_TOKEN_URL", "").strip()):
        bearer = generate_dishub_token(token_url)
        headers["Authorization"] = f"Bearer {bearer}"
        resp = requests.post(url, headers=headers, json={"date": date_str}, timeout=45)

    resp.raise_for_status()
    return resp.json()


def _normalize_dishub_lidar_df(records: list[dict]) -> pd.DataFrame:
    """Normalize Dishub LIDAR Murata25 records into WIB hourly table preserving all sensor fields."""
    if not records:
        return pd.DataFrame(
            columns=[
                "location_code",
                "observed_at",
                "ts1h_utc",
                "kecepatan",
                "vol_knd",
                "vol_mobil",
                "vol_motor",
                "vol_bustruk",
                "vol_smp",
                "vehicle_number",
                "speed_kmh",
            ]
        )

    df = pd.DataFrame(records).copy()
    if "ts1h" in df.columns:
        ts_utc = pd.to_datetime(df["ts1h"], utc=True, errors="coerce")
        df["observed_at"] = ts_utc.dt.tz_convert("Asia/Jakarta").dt.tz_localize(None).dt.floor("h")
        df["ts1h_utc"] = df["ts1h"]
    elif "observed_at" in df.columns:
        df["observed_at"] = pd.to_datetime(df["observed_at"], errors="coerce").dt.floor("h")
        df["ts1h_utc"] = ""

    if "vol_knd" in df.columns:
        df["vehicle_number"] = pd.to_numeric(df["vol_knd"], errors="coerce")
    if "kecepatan" in df.columns:
        df["speed_kmh"] = pd.to_numeric(df["kecepatan"], errors="coerce")

    ordered = [
        c
        for c in [
            "location_code",
            "observed_at",
            "ts1h_utc",
            "kecepatan",
            "vol_knd",
            "vol_mobil",
            "vol_motor",
            "vol_bustruk",
            "vol_smp",
            "vehicle_number",
            "speed_kmh",
        ]
        if c in df.columns
    ]
    sort_cols = [c for c in ["observed_at", "location_code"] if c in ordered]
    return df[ordered].sort_values(sort_cols).reset_index(drop=True)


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


def run_dishub(
    mode: str | None = None,
    hours: int = 24,
    csv_path: str | None = None,
    date_str: str | None = None,
) -> Path:
    effective_mode = get_mode(mode)
    stations_df = load_stations()

    if csv_path:
        src_p = Path(csv_path)
        if src_p.suffix.lower() == ".json":
            payload = json.loads(src_p.read_text(encoding="utf-8"))
            records = payload.get("data", []) if isinstance(payload, dict) else payload
            df = _normalize_dishub_lidar_df(records)
        else:
            df = pd.read_csv(src_p)
            if "ts1h" in df.columns and "observed_at" not in df.columns:
                df = _normalize_dishub_lidar_df(df.to_dict(orient="records"))
            elif "observed_at" in df.columns:
                df["observed_at"] = pd.to_datetime(df["observed_at"]).dt.floor("h")
    elif effective_mode == "live":
        target_date = date_str or (datetime.now(WIB) - timedelta(days=1)).strftime("%Y-%m-%d")
        payload = fetch_dishub_lidar_by_date(date_str=target_date)
        raw_path = make_source_path("dishub", ext="json")
        raw_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        records = payload.get("data", []) if isinstance(payload, dict) else payload
        df = _normalize_dishub_lidar_df(records)
        print(f"[Dishub:live] Raw JSON ({len(records)} rows, date={target_date}) -> {raw_path}")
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
    date_str: str | None = None,
) -> dict[str, Path]:
    return {
        "aqms": run_aqms(mode=mode, hours=hours, csv_path=aqms_csv),
        "dishub": run_dishub(mode=mode, hours=hours, csv_path=dishub_csv, date_str=date_str),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest DLH/KLHK AQMS & Dishub DKI traffic data")
    parser.add_argument("--mode", choices=["dummy", "live"], default=None)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--date", type=str, default=None, help="Target date YYYY-MM-DD (WIB) for Dishub LIDAR live mode")
    parser.add_argument("--aqms-csv", type=str, default=None)
    parser.add_argument("--dishub-csv", type=str, default=None)
    parser.add_argument("--source", choices=["all", "aqms", "dishub"], default="all")
    args = parser.parse_args()
    if args.source == "dishub":
        run_dishub(mode=args.mode, hours=args.hours, csv_path=args.dishub_csv, date_str=args.date)
    elif args.source == "aqms":
        run_aqms(mode=args.mode, hours=args.hours, csv_path=args.aqms_csv)
    else:
        run(mode=args.mode, hours=args.hours, aqms_csv=args.aqms_csv, dishub_csv=args.dishub_csv, date_str=args.date)
