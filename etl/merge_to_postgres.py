"""
ETL Module 4 — Spatial-Temporal Merger, Lag Feature Builder & PostgreSQL Upserter.

Capabilities:
1. Reads the latest snapshot files from:
   - data/sources/aqms/AQMSData_*.csv
   - data/sources/era5/ERA5Data_*.csv
   - data/sources/tomtom/TomTomData_*.csv
   - data/sources/dishub/DishubData_*.csv
2. Joins all 4 sources on (station_id, station_name, observed_at) anchored to stations.csv.
3. Computes temporal features (obs_date, obs_time, hour, dayofweek) and lag-1 features.
4. Writes merged snapshot to data/processed/MergedAQIData_yyyymmdd_HH24miSS.csv.
5. Upserts into PostgreSQL `hourly_observations` (ON CONFLICT DO UPDATE).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

from etl.config import (
    get_database_url,
    latest_source_file,
    load_stations,
    make_source_path,
)

LAG_SOURCE_COLS = [
    "pm10",
    "pm2_5",
    "so2",
    "co",
    "o3",
    "no2",
    "temperature",
    "dew_point",
    "humidity",
    "wind_speed",
    "pressure",
    "speed",
    "congestion_level",
]

DB_COLUMNS = [
    "station_id",
    "station_name",
    "observed_at",
    "obs_date",
    "obs_time",
    "speed",
    "congestion_level",
    "vehicle_number",
    "temperature",
    "dew_point",
    "humidity",
    "wind_speed",
    "wind_direction",
    "pressure",
    "precipitation",
    "cloud_cover",
    "boundary_layer_height",
    "solar_radiation",
    "x_km",
    "y_km",
    "hour",
    "dayofweek",
    "pm10",
    "pm2_5",
    "so2",
    "co",
    "o3",
    "no2",
    "pm10_lag_1",
    "pm2_5_lag_1",
    "so2_lag_1",
    "co_lag_1",
    "o3_lag_1",
    "no2_lag_1",
    "temperature_lag_1",
    "dew_point_lag_1",
    "humidity_lag_1",
    "wind_speed_lag_1",
    "pressure_lag_1",
    "speed_lag_1",
    "congestion_level_lag_1",
]


def _read_source(source_key: str) -> pd.DataFrame | None:
    fpath = latest_source_file(source_key, ext="csv")
    if fpath is None:
        return None
    df = pd.read_csv(fpath)
    df["observed_at"] = pd.to_datetime(df["observed_at"], errors="coerce").dt.floor("h")
    if "station_id" not in df.columns:
        # e.g. Dishub LIDAR snapshot uses location_code (81 sensors) without AQMS station_id mapping yet
        if source_key == "dishub" and "vehicle_number" in df.columns:
            hourly_city = (
                df.dropna(subset=["observed_at"])
                .groupby("observed_at", as_index=False)["vehicle_number"]
                .mean()
            )
            hourly_city["vehicle_number"] = hourly_city["vehicle_number"].round(0).astype(int)
            stations = load_stations()[["Station_ID"]].rename(columns={"Station_ID": "station_id"})
            return stations.merge(hourly_city, how="cross")
        return None
    df["station_id"] = df["station_id"].astype(int)
    return df.dropna(subset=["station_id", "observed_at"])


def merge_sources() -> pd.DataFrame:
    stations_df = load_stations()
    st_meta = stations_df[["Station_ID", "Station_Name", "x_km", "y_km"]].rename(
        columns={"Station_ID": "station_id", "Station_Name": "station_name"}
    )

    aqms_df = _read_source("aqms")
    era5_df = _read_source("era5")
    tomtom_df = _read_source("tomtom")
    dishub_df = _read_source("dishub")

    available = [d for d in (aqms_df, era5_df, tomtom_df, dishub_df) if d is not None and not d.empty]
    if not available:
        raise FileNotFoundError(
            "No source snapshot files found in data/sources/{aqms,era5,tomtom,dishub}/. "
            "Run fetch_era5, fetch_tomtom, and ingest_aqms_dishub first."
        )

    # Build unified spine of (station_id, observed_at) across all available sources
    spine = (
        pd.concat([d[["station_id", "observed_at"]] for d in available], ignore_index=True)
        .drop_duplicates()
        .merge(st_meta, on="station_id", how="inner")
        .sort_values(["station_id", "observed_at"])
        .reset_index(drop=True)
    )

    merged = spine
    for src_df in (aqms_df, era5_df, tomtom_df, dishub_df):
        if src_df is None or src_df.empty:
            continue
        drop_cols = [c for c in ["station_name", "free_flow_speed"] if c in src_df.columns]
        merged = merged.merge(
            src_df.drop(columns=drop_cols),
            on=["station_id", "observed_at"],
            how="left",
        )

    # Temporal features (WIB)
    merged["obs_date"] = merged["observed_at"].dt.date
    merged["obs_time"] = merged["observed_at"].dt.strftime("%H:%M")
    merged["hour"] = merged["observed_at"].dt.hour.astype(int)
    merged["dayofweek"] = merged["observed_at"].dt.dayofweek.astype(int)

    # Chronological lag-1 per station
    merged = merged.sort_values(["station_id", "observed_at"]).reset_index(drop=True)
    for col in LAG_SOURCE_COLS:
        if col in merged.columns:
            merged[f"{col}_lag_1"] = merged.groupby("station_id")[col].shift(1)
        else:
            merged[col] = None
            merged[f"{col}_lag_1"] = None

    for col in DB_COLUMNS:
        if col not in merged.columns:
            merged[col] = None

    return merged[DB_COLUMNS]


def upsert_to_postgres(df: pd.DataFrame) -> int:
    engine = create_engine(get_database_url())
    col_list = ", ".join(DB_COLUMNS)
    val_list = ", ".join(f":{c}" for c in DB_COLUMNS)
    update_cols = [c for c in DB_COLUMNS if c not in ("station_name", "observed_at")]
    update_stmt = ", ".join(f"{c} = COALESCE(EXCLUDED.{c}, hourly_observations.{c})" for c in update_cols)

    sql = text(
        f"""
        INSERT INTO hourly_observations ({col_list})
        VALUES ({val_list})
        ON CONFLICT (station_name, observed_at) DO UPDATE SET
            {update_stmt}
        """
    )

    records = []
    for _, row in df.iterrows():
        rec = {}
        for c in DB_COLUMNS:
            val = row[c]
            if pd.isna(val):
                rec[c] = None
            elif c == "observed_at":
                rec[c] = pd.Timestamp(val).to_pydatetime()
            elif c in ("station_id", "hour", "dayofweek", "vehicle_number"):
                rec[c] = int(val)
            else:
                rec[c] = val
        records.append(rec)

    with engine.begin() as conn:
        conn.execute(sql, records)

    return len(records)


def run(upsert_db: bool = True) -> dict:
    merged = merge_sources()
    out_path = make_source_path("processed", ext="csv")
    merged.to_csv(out_path, index=False)

    upserted = 0
    if upsert_db:
        upserted = upsert_to_postgres(merged)

    print(f"[Merge] Saved {len(merged)} rows -> {out_path} (DB upserted: {upserted})")
    return {
        "rows_merged": len(merged),
        "rows_upserted": upserted,
        "processed_file": str(out_path),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Merge 4 sources, build lags, and upsert to PostgreSQL")
    parser.add_argument("--no-db", action="store_true", help="Skip PostgreSQL upsert (CSV export only)")
    args = parser.parse_args()
    run(upsert_db=not args.no_db)
