"""
ETL Loader — Dishub DKI LIDAR + TomTom Area Analysis GeoJSON -> PostgreSQL.

1. Parses Dishub DKI SPLL Murata25 LIDAR JSON/CSV (UTC -> Asia/Jakarta WIB).
2. Parses TomTom Area Analysis GeoJSON (5 SPKU Jakarta 2 km buffers, hourly WIB).
3. Combines TomTom & Dishub by nearest timeframe (`pd.merge_asof(..., direction="nearest")`).
4. Creates tables from `db/init/03_traffic_sources.sql` (idempotent).
5. Upserts into PostgreSQL:
   - `dishub_lidar_hourly`
   - `tomtom_traffic_hourly`
   - `combined_traffic_hourly`
   - `hourly_observations` (updates traffic columns + lag-1 features)
6. Saves standardized CSV snapshots under `data/sources/` and `data/processed/`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

from etl.config import BASE_DIR, get_database_url, load_stations, make_source_path

SPKU_TO_STATION = {
    "SPKU Bundaran HI": "Bundaran_HI",
    "SPKU Kebun Jeruk": "Kebun_Jeruk",
    "SPKU Kelapa Gading": "Kelapa_Gading",
    "SPKU Jagakarsa": "Jagakarsa",
    "SPKU Lubang Buaya": "Lubang_Buaya",
}


def _resolve_station_name(raw_name: str, stations_df: pd.DataFrame) -> str:
    cleaned = str(raw_name or "").strip()
    if cleaned in SPKU_TO_STATION:
        return SPKU_TO_STATION[cleaned]
    norm = cleaned.lower().replace("spku", "").strip().replace(" ", "_")
    for s in stations_df["Station_Name"].tolist():
        if s.lower() == norm or norm in s.lower():
            return str(s)
    raise ValueError(f"Unrecognized SPKU station name in TomTom GeoJSON: {raw_name!r}")


def parse_tomtom_geojson(geojson_path: Path, stations_df: pd.DataFrame) -> pd.DataFrame:
    payload = json.loads(geojson_path.read_text(encoding="utf-8"))
    st_id_map = dict(zip(stations_df["Station_Name"], stations_df["Station_ID"]))
    rows = []

    for feat in payload.get("features", []):
        props = feat.get("properties") or {}
        spku_name = str(props.get("NAME") or props.get("name") or "").strip()
        station_name = _resolve_station_name(spku_name, stations_df)
        station_id = int(st_id_map[station_name])
        buffer_km = float(props.get("BUFF_DIST", 2.0))
        hourly = (props.get("timedData") or {}).get("hourly") or []

        for item in hourly:
            ts = pd.to_datetime(item.get("time"), errors="coerce")
            if pd.isna(ts):
                continue
            rows.append(
                {
                    "station_id": station_id,
                    "station_name": station_name,
                    "spku_name": spku_name,
                    "observed_at": ts.floor("h"),
                    "speed": float(item["v"]) if item.get("v") is not None else np.nan,
                    "free_flow_speed": float(item["fv"]) if item.get("fv") is not None else np.nan,
                    "congestion_level": float(item["c"]) if item.get("c") is not None else np.nan,
                    "travel_time": float(item["t"]) if item.get("t") is not None else np.nan,
                    "distance_driven_km": float(item["s"]) if item.get("s") is not None else np.nan,
                    "network_length_km": float(item["l"]) if item.get("l") is not None else np.nan,
                    "buffer_km": buffer_km,
                    "source_file": geojson_path.name,
                }
            )

    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError(f"No hourly records found in {geojson_path}")
    return df.sort_values(["station_id", "observed_at"]).reset_index(drop=True)


def parse_dishub_source(dishub_path: Path) -> pd.DataFrame:
    if dishub_path.suffix.lower() == ".json":
        payload = json.loads(dishub_path.read_text(encoding="utf-8"))
        records = payload.get("data", []) if isinstance(payload, dict) else payload
        df = pd.DataFrame(records)
        ts_utc = pd.to_datetime(df["ts1h"], utc=True, errors="coerce")
        df["observed_at"] = ts_utc.dt.tz_convert("Asia/Jakarta").dt.tz_localize(None).dt.floor("h")
        df["ts1h_utc"] = df["ts1h"].astype(str)
    else:
        df = pd.read_csv(dishub_path)
        if "observed_at" in df.columns:
            df["observed_at"] = pd.to_datetime(df["observed_at"], errors="coerce").dt.floor("h")
        elif "ts1h" in df.columns:
            ts_utc = pd.to_datetime(df["ts1h"], utc=True, errors="coerce")
            df["observed_at"] = ts_utc.dt.tz_convert("Asia/Jakarta").dt.tz_localize(None).dt.floor("h")
        if "ts1h_utc" not in df.columns:
            df["ts1h_utc"] = df["ts1h"].astype(str) if "ts1h" in df.columns else ""

    for col in ("kecepatan", "vol_smp"):
        df[col] = pd.to_numeric(df.get(col), errors="coerce")
    for col in ("vol_knd", "vol_mobil", "vol_motor", "vol_bustruk"):
        df[col] = pd.to_numeric(df.get(col), errors="coerce").round().astype("Int64")

    df["location_code"] = df["location_code"].astype(str).str.strip()
    df["source_file"] = dishub_path.name

    cols = [
        "location_code",
        "observed_at",
        "ts1h_utc",
        "kecepatan",
        "vol_knd",
        "vol_mobil",
        "vol_motor",
        "vol_bustruk",
        "vol_smp",
        "source_file",
    ]
    return (
        df[cols]
        .dropna(subset=["location_code", "observed_at"])
        .drop_duplicates(subset=["location_code", "observed_at"], keep="last")
        .sort_values(["observed_at", "location_code"])
        .reset_index(drop=True)
    )


def combine_nearest_timeframe(
    tomtom_df: pd.DataFrame,
    dishub_df: pd.DataFrame,
    tolerance_hours: float = 2.0,
) -> pd.DataFrame:
    """
    Aggregate 81 Dishub LIDAR sensors per hour (WIB) and join onto TomTom hourly
    station rows using nearest-timeframe matching (`pd.merge_asof(..., direction="nearest")`).
    """
    dishub_hourly = (
        dishub_df.groupby("observed_at", as_index=False)
        .agg(
            dishub_sensor_count=("location_code", "nunique"),
            dishub_avg_speed_kmh=("kecepatan", "mean"),
            dishub_total_vol_knd=("vol_knd", "sum"),
            dishub_avg_vol_knd=("vol_knd", "mean"),
            dishub_avg_vol_mobil=("vol_mobil", "mean"),
            dishub_avg_vol_motor=("vol_motor", "mean"),
            dishub_avg_vol_bustruk=("vol_bustruk", "mean"),
            dishub_avg_vol_smp=("vol_smp", "mean"),
        )
        .sort_values("observed_at")
        .rename(columns={"observed_at": "dishub_matched_at"})
    )

    tt_sorted = tomtom_df.sort_values("observed_at").copy()
    merged = pd.merge_asof(
        tt_sorted,
        dishub_hourly,
        left_on="observed_at",
        right_on="dishub_matched_at",
        direction="nearest",
        tolerance=pd.Timedelta(hours=tolerance_hours),
    )

    merged["time_diff_minutes"] = (
        (merged["observed_at"] - merged["dishub_matched_at"]).abs().dt.total_seconds() / 60.0
    )

    combined = pd.DataFrame(
        {
            "station_id": merged["station_id"].astype(int),
            "station_name": merged["station_name"],
            "observed_at": merged["observed_at"],
            "dishub_matched_at": merged["dishub_matched_at"],
            "time_diff_minutes": merged["time_diff_minutes"].round(2),
            "tomtom_speed_kmh": merged["speed"].round(2),
            "tomtom_free_flow_kmh": merged["free_flow_speed"].round(2),
            "tomtom_congestion_pct": merged["congestion_level"].round(2),
            "tomtom_travel_time": merged["travel_time"].round(2),
            "tomtom_distance_driven_km": merged["distance_driven_km"].round(3),
            "tomtom_network_length_km": merged["network_length_km"].round(3),
            "dishub_sensor_count": merged["dishub_sensor_count"].astype("Int64"),
            "dishub_avg_speed_kmh": merged["dishub_avg_speed_kmh"].round(2),
            "dishub_total_vol_knd": merged["dishub_total_vol_knd"].round().astype("Int64"),
            "dishub_avg_vol_knd": merged["dishub_avg_vol_knd"].round(1),
            "dishub_avg_vol_mobil": merged["dishub_avg_vol_mobil"].round(1),
            "dishub_avg_vol_motor": merged["dishub_avg_vol_motor"].round(1),
            "dishub_avg_vol_bustruk": merged["dishub_avg_vol_bustruk"].round(1),
            "dishub_avg_vol_smp": merged["dishub_avg_vol_smp"].round(2),
            "speed_delta_tomtom_vs_dishub": (merged["speed"] - merged["dishub_avg_speed_kmh"]).round(2),
        }
    )
    return combined.sort_values(["station_id", "observed_at"]).reset_index(drop=True)


def _clean_record(rec: dict) -> dict:
    out = {}
    for k, v in rec.items():
        if pd.isna(v):
            out[k] = None
        elif isinstance(v, pd.Timestamp):
            out[k] = v.to_pydatetime()
        elif isinstance(v, (np.integer,)):
            out[k] = int(v)
        elif isinstance(v, (np.floating,)):
            out[k] = float(v)
        else:
            out[k] = v
    return out


TRAFFIC_SOURCES_DDL = """
CREATE TABLE IF NOT EXISTS dishub_lidar_hourly (
    id SERIAL PRIMARY KEY,
    location_code VARCHAR(64) NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    ts1h_utc VARCHAR(40),
    kecepatan DOUBLE PRECISION,
    vol_knd INTEGER,
    vol_mobil INTEGER,
    vol_motor INTEGER,
    vol_bustruk INTEGER,
    vol_smp DOUBLE PRECISION,
    source_file VARCHAR(255),
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (location_code, observed_at)
);
CREATE INDEX IF NOT EXISTS idx_dishub_lidar_time ON dishub_lidar_hourly (observed_at);

CREATE TABLE IF NOT EXISTS tomtom_traffic_hourly (
    id SERIAL PRIMARY KEY,
    station_id INTEGER REFERENCES aqms_stations(station_id) ON DELETE CASCADE,
    station_name VARCHAR(100) NOT NULL,
    spku_name VARCHAR(120),
    observed_at TIMESTAMP NOT NULL,
    speed DOUBLE PRECISION,
    free_flow_speed DOUBLE PRECISION,
    congestion_level DOUBLE PRECISION,
    travel_time DOUBLE PRECISION,
    distance_driven_km DOUBLE PRECISION,
    network_length_km DOUBLE PRECISION,
    buffer_km DOUBLE PRECISION DEFAULT 2.0,
    source_file VARCHAR(255),
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (station_name, observed_at)
);
CREATE INDEX IF NOT EXISTS idx_tomtom_traffic_station_time ON tomtom_traffic_hourly (station_name, observed_at);

CREATE TABLE IF NOT EXISTS combined_traffic_hourly (
    id SERIAL PRIMARY KEY,
    station_id INTEGER REFERENCES aqms_stations(station_id) ON DELETE CASCADE,
    station_name VARCHAR(100) NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    dishub_matched_at TIMESTAMP,
    time_diff_minutes DOUBLE PRECISION,
    tomtom_speed_kmh DOUBLE PRECISION,
    tomtom_free_flow_kmh DOUBLE PRECISION,
    tomtom_congestion_pct DOUBLE PRECISION,
    tomtom_travel_time DOUBLE PRECISION,
    tomtom_distance_driven_km DOUBLE PRECISION,
    tomtom_network_length_km DOUBLE PRECISION,
    dishub_sensor_count INTEGER,
    dishub_avg_speed_kmh DOUBLE PRECISION,
    dishub_total_vol_knd INTEGER,
    dishub_avg_vol_knd DOUBLE PRECISION,
    dishub_avg_vol_mobil DOUBLE PRECISION,
    dishub_avg_vol_motor DOUBLE PRECISION,
    dishub_avg_vol_bustruk DOUBLE PRECISION,
    dishub_avg_vol_smp DOUBLE PRECISION,
    speed_delta_tomtom_vs_dishub DOUBLE PRECISION,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (station_name, observed_at)
);
CREATE INDEX IF NOT EXISTS idx_combined_traffic_station_time ON combined_traffic_hourly (station_name, observed_at);
"""


def upsert_all_to_postgres(
    dishub_df: pd.DataFrame,
    tomtom_df: pd.DataFrame,
    combined_df: pd.DataFrame,
    stations_df: pd.DataFrame,
) -> dict:
    engine = create_engine(get_database_url())
    ddl_path = BASE_DIR / "db" / "init" / "03_traffic_sources.sql"
    ddl_sql = ddl_path.read_text(encoding="utf-8") if ddl_path.exists() else TRAFFIC_SOURCES_DDL

    with engine.begin() as conn:
        # 1. Ensure schema tables exist
        for stmt in ddl_sql.split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))

        # 2. Ensure aqms_stations seeded (FK dependency)
        st_sql = text(
            """
            INSERT INTO aqms_stations (station_id, station_name, latitude, longitude, x_km, y_km)
            VALUES (:station_id, :station_name, :latitude, :longitude, :x_km, :y_km)
            ON CONFLICT (station_id) DO NOTHING
            """
        )
        for _, st in stations_df.iterrows():
            conn.execute(
                st_sql,
                {
                    "station_id": int(st["Station_ID"]),
                    "station_name": str(st["Station_Name"]),
                    "latitude": float(st["Latitude"]),
                    "longitude": float(st["Longitude"]),
                    "x_km": float(st["x_km"]),
                    "y_km": float(st["y_km"]),
                },
            )

        # 3. Upsert dishub_lidar_hourly
        dishub_sql = text(
            """
            INSERT INTO dishub_lidar_hourly (
                location_code, observed_at, ts1h_utc, kecepatan,
                vol_knd, vol_mobil, vol_motor, vol_bustruk, vol_smp, source_file
            ) VALUES (
                :location_code, :observed_at, :ts1h_utc, :kecepatan,
                :vol_knd, :vol_mobil, :vol_motor, :vol_bustruk, :vol_smp, :source_file
            )
            ON CONFLICT (location_code, observed_at) DO UPDATE SET
                ts1h_utc = EXCLUDED.ts1h_utc,
                kecepatan = EXCLUDED.kecepatan,
                vol_knd = EXCLUDED.vol_knd,
                vol_mobil = EXCLUDED.vol_mobil,
                vol_motor = EXCLUDED.vol_motor,
                vol_bustruk = EXCLUDED.vol_bustruk,
                vol_smp = EXCLUDED.vol_smp,
                source_file = EXCLUDED.source_file,
                loaded_at = CURRENT_TIMESTAMP
            """
        )
        conn.execute(dishub_sql, [_clean_record(r) for r in dishub_df.to_dict(orient="records")])

        # 4. Upsert tomtom_traffic_hourly
        tomtom_sql = text(
            """
            INSERT INTO tomtom_traffic_hourly (
                station_id, station_name, spku_name, observed_at,
                speed, free_flow_speed, congestion_level, travel_time,
                distance_driven_km, network_length_km, buffer_km, source_file
            ) VALUES (
                :station_id, :station_name, :spku_name, :observed_at,
                :speed, :free_flow_speed, :congestion_level, :travel_time,
                :distance_driven_km, :network_length_km, :buffer_km, :source_file
            )
            ON CONFLICT (station_name, observed_at) DO UPDATE SET
                spku_name = EXCLUDED.spku_name,
                speed = EXCLUDED.speed,
                free_flow_speed = EXCLUDED.free_flow_speed,
                congestion_level = EXCLUDED.congestion_level,
                travel_time = EXCLUDED.travel_time,
                distance_driven_km = EXCLUDED.distance_driven_km,
                network_length_km = EXCLUDED.network_length_km,
                buffer_km = EXCLUDED.buffer_km,
                source_file = EXCLUDED.source_file,
                loaded_at = CURRENT_TIMESTAMP
            """
        )
        conn.execute(tomtom_sql, [_clean_record(r) for r in tomtom_df.to_dict(orient="records")])

        # 5. Upsert combined_traffic_hourly
        combined_sql = text(
            """
            INSERT INTO combined_traffic_hourly (
                station_id, station_name, observed_at, dishub_matched_at, time_diff_minutes,
                tomtom_speed_kmh, tomtom_free_flow_kmh, tomtom_congestion_pct,
                tomtom_travel_time, tomtom_distance_driven_km, tomtom_network_length_km,
                dishub_sensor_count, dishub_avg_speed_kmh, dishub_total_vol_knd,
                dishub_avg_vol_knd, dishub_avg_vol_mobil, dishub_avg_vol_motor,
                dishub_avg_vol_bustruk, dishub_avg_vol_smp, speed_delta_tomtom_vs_dishub
            ) VALUES (
                :station_id, :station_name, :observed_at, :dishub_matched_at, :time_diff_minutes,
                :tomtom_speed_kmh, :tomtom_free_flow_kmh, :tomtom_congestion_pct,
                :tomtom_travel_time, :tomtom_distance_driven_km, :tomtom_network_length_km,
                :dishub_sensor_count, :dishub_avg_speed_kmh, :dishub_total_vol_knd,
                :dishub_avg_vol_knd, :dishub_avg_vol_mobil, :dishub_avg_vol_motor,
                :dishub_avg_vol_bustruk, :dishub_avg_vol_smp, :speed_delta_tomtom_vs_dishub
            )
            ON CONFLICT (station_name, observed_at) DO UPDATE SET
                dishub_matched_at = EXCLUDED.dishub_matched_at,
                time_diff_minutes = EXCLUDED.time_diff_minutes,
                tomtom_speed_kmh = EXCLUDED.tomtom_speed_kmh,
                tomtom_free_flow_kmh = EXCLUDED.tomtom_free_flow_kmh,
                tomtom_congestion_pct = EXCLUDED.tomtom_congestion_pct,
                tomtom_travel_time = EXCLUDED.tomtom_travel_time,
                tomtom_distance_driven_km = EXCLUDED.tomtom_distance_driven_km,
                tomtom_network_length_km = EXCLUDED.tomtom_network_length_km,
                dishub_sensor_count = EXCLUDED.dishub_sensor_count,
                dishub_avg_speed_kmh = EXCLUDED.dishub_avg_speed_kmh,
                dishub_total_vol_knd = EXCLUDED.dishub_total_vol_knd,
                dishub_avg_vol_knd = EXCLUDED.dishub_avg_vol_knd,
                dishub_avg_vol_mobil = EXCLUDED.dishub_avg_vol_mobil,
                dishub_avg_vol_motor = EXCLUDED.dishub_avg_vol_motor,
                dishub_avg_vol_bustruk = EXCLUDED.dishub_avg_vol_bustruk,
                dishub_avg_vol_smp = EXCLUDED.dishub_avg_vol_smp,
                speed_delta_tomtom_vs_dishub = EXCLUDED.speed_delta_tomtom_vs_dishub,
                loaded_at = CURRENT_TIMESTAMP
            """
        )
        conn.execute(combined_sql, [_clean_record(r) for r in combined_df.to_dict(orient="records")])

        # 6. Also upsert traffic fields into main hourly_observations table
        st_xy = stations_df.set_index("Station_Name")[["x_km", "y_km"]].to_dict(orient="index")
        obs_df = combined_df.sort_values(["station_id", "observed_at"]).copy()
        obs_df["speed_lag_1"] = obs_df.groupby("station_id")["tomtom_speed_kmh"].shift(1)
        obs_df["congestion_level_lag_1"] = obs_df.groupby("station_id")["tomtom_congestion_pct"].shift(1)

        obs_rows = []
        for _, r in obs_df.iterrows():
            ts = pd.Timestamp(r["observed_at"])
            xy = st_xy[r["station_name"]]
            obs_rows.append(
                _clean_record(
                    {
                        "station_id": int(r["station_id"]),
                        "station_name": str(r["station_name"]),
                        "observed_at": ts,
                        "obs_date": ts.date(),
                        "obs_time": ts.strftime("%H:%M"),
                        "speed": r["tomtom_speed_kmh"],
                        "congestion_level": r["tomtom_congestion_pct"],
                        "vehicle_number": int(round(r["dishub_avg_vol_knd"])) if pd.notna(r["dishub_avg_vol_knd"]) else None,
                        "x_km": float(xy["x_km"]),
                        "y_km": float(xy["y_km"]),
                        "hour": int(ts.hour),
                        "dayofweek": int(ts.dayofweek),
                        "speed_lag_1": r["speed_lag_1"],
                        "congestion_level_lag_1": r["congestion_level_lag_1"],
                    }
                )
            )

        obs_sql = text(
            """
            INSERT INTO hourly_observations (
                station_id, station_name, observed_at, obs_date, obs_time,
                speed, congestion_level, vehicle_number,
                x_km, y_km, hour, dayofweek, speed_lag_1, congestion_level_lag_1
            ) VALUES (
                :station_id, :station_name, :observed_at, :obs_date, :obs_time,
                :speed, :congestion_level, :vehicle_number,
                :x_km, :y_km, :hour, :dayofweek, :speed_lag_1, :congestion_level_lag_1
            )
            ON CONFLICT (station_name, observed_at) DO UPDATE SET
                speed = COALESCE(EXCLUDED.speed, hourly_observations.speed),
                congestion_level = COALESCE(EXCLUDED.congestion_level, hourly_observations.congestion_level),
                vehicle_number = COALESCE(EXCLUDED.vehicle_number, hourly_observations.vehicle_number),
                speed_lag_1 = COALESCE(EXCLUDED.speed_lag_1, hourly_observations.speed_lag_1),
                congestion_level_lag_1 = COALESCE(EXCLUDED.congestion_level_lag_1, hourly_observations.congestion_level_lag_1)
            """
        )
        conn.execute(obs_sql, obs_rows)

    return {
        "dishub_lidar_hourly": len(dishub_df),
        "tomtom_traffic_hourly": len(tomtom_df),
        "combined_traffic_hourly": len(combined_df),
        "hourly_observations_upserted": len(obs_rows),
    }


def run(
    dishub_path: Path,
    tomtom_geojson: Path,
    tolerance_hours: float = 2.0,
    upsert_db: bool = True,
) -> dict:
    stations_df = load_stations()
    dishub_df = parse_dishub_source(dishub_path)
    tomtom_df = parse_tomtom_geojson(tomtom_geojson, stations_df)
    combined_df = combine_nearest_timeframe(tomtom_df, dishub_df, tolerance_hours=tolerance_hours)

    # Save standardized CSV snapshots
    dishub_csv = make_source_path("dishub", ext="csv")
    dishub_out = dishub_df.copy()
    dishub_out["vehicle_number"] = dishub_out["vol_knd"]
    dishub_out["speed_kmh"] = dishub_out["kecepatan"]
    dishub_out.to_csv(dishub_csv, index=False)

    tomtom_csv = make_source_path("tomtom", ext="csv")
    tomtom_df.to_csv(tomtom_csv, index=False)

    combined_csv = BASE_DIR / "data" / "processed" / f"CombinedTraffic_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.csv"
    combined_csv.parent.mkdir(parents=True, exist_ok=True)
    combined_df.to_csv(combined_csv, index=False)

    db_counts = {}
    if upsert_db:
        db_counts = upsert_all_to_postgres(dishub_df, tomtom_df, combined_df, stations_df)

    result = {
        "files": {
            "dishub_csv": str(dishub_csv),
            "tomtom_csv": str(tomtom_csv),
            "combined_csv": str(combined_csv),
        },
        "rows": {
            "dishub_raw_sensors": len(dishub_df),
            "tomtom_stations_hourly": len(tomtom_df),
            "combined_nearest": len(combined_df),
            "exact_0min_matches": int((combined_df["time_diff_minutes"] == 0).sum()),
            "max_time_diff_minutes": float(combined_df["time_diff_minutes"].max()),
        },
        "postgres_upserted": db_counts,
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load Dishub LIDAR & TomTom GeoJSON into PostgreSQL and combine by nearest timeframe")
    parser.add_argument("--dishub", type=Path, required=True, help="Path to Dishub LIDAR JSON or CSV")
    parser.add_argument("--tomtom", type=Path, required=True, help="Path to TomTom Area Analysis GeoJSON")
    parser.add_argument("--tolerance-hours", type=float, default=2.0, help="Max nearest-timeframe tolerance in hours")
    parser.add_argument("--no-db", action="store_true", help="Skip PostgreSQL upsert (CSV snapshots only)")
    args = parser.parse_args()
    run(
        dishub_path=args.dishub,
        tomtom_geojson=args.tomtom,
        tolerance_hours=args.tolerance_hours,
        upsert_db=not args.no_db,
    )
