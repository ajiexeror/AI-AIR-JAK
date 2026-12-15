
import os
from pathlib import Path
import pandas as pd
import numpy as np
from .transformer_numpy import FEATURES, POLLUTANTS

_DB_TO_APP_COLS = {
    "station_id": "Station_ID",
    "station_name": "Station_Name",
    "observed_at": "datetime",
    "obs_date": "Date",
    "obs_time": "Waktu",
    "speed": "Speed",
    "congestion_level": "Congestion Level",
    "temperature": "Temperature",
    "dew_point": "Dew Point",
    "humidity": "Humidity",
    "wind_speed": "Wind Speed",
    "pressure": "Pressure",
    "pm10": "PM10",
    "pm2_5": "PM2.5",
    "so2": "SO2",
    "co": "CO",
    "o3": "O3",
    "no2": "NO2",
    "pm10_lag_1": "PM10_lag_1",
    "pm2_5_lag_1": "PM2.5_lag_1",
    "so2_lag_1": "SO2_lag_1",
    "co_lag_1": "CO_lag_1",
    "o3_lag_1": "O3_lag_1",
    "no2_lag_1": "NO2_lag_1",
    "temperature_lag_1": "Temperature_lag_1",
    "dew_point_lag_1": "Dew Point_lag_1",
    "humidity_lag_1": "Humidity_lag_1",
    "wind_speed_lag_1": "Wind Speed_lag_1",
    "pressure_lag_1": "Pressure_lag_1",
    "speed_lag_1": "Speed_lag_1",
    "congestion_level_lag_1": "Congestion Level_lag_1",
}

def load_data(path):
    backend = os.environ.get("DATA_BACKEND", "csv").strip().lower()
    db_url = os.environ.get("DATABASE_URL")
    if backend == "postgres" and db_url:
        try:
            from sqlalchemy import create_engine
            engine = create_engine(db_url)
            query = """
                SELECT o.*, s.latitude AS "Latitude", s.longitude AS "Longitude"
                FROM hourly_observations o
                LEFT JOIN aqms_stations s ON o.station_id = s.station_id
                ORDER BY o.station_name, o.observed_at
            """
            df = pd.read_sql(query, engine)
            if not df.empty:
                df = df.rename(columns=_DB_TO_APP_COLS)
                df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
                return df
        except Exception:
            pass

    df = pd.read_csv(path)
    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
    return df

def station_rows(df, station):
    return df[df["Station_Name"] == station].sort_values("datetime").copy()

def feature_row(row):
    X = pd.DataFrame([{f: pd.to_numeric(row.get(f), errors="coerce") for f in FEATURES}])
    missing = X.columns[X.isna().any()].tolist()
    if missing:
        raise ValueError("Missing feature(s): " + ", ".join(missing))
    return X

def historical_quantiles(df):
    q = {}
    for p in POLLUTANTS:
        s = pd.to_numeric(df[p], errors="coerce").dropna()
        q[p] = {
            "q50": float(s.quantile(.50)),
            "q75": float(s.quantile(.75)),
            "q90": float(s.quantile(.90)),
        }
    return q

def relative_risk(v, q):
    if v >= q["q90"]: return "Very High"
    if v >= q["q75"]: return "High"
    if v >= q["q50"]: return "Moderate"
    return "Low"
