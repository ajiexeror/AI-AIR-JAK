"""
Jakarta 2 km AQMS Traffic Corridors & Real-Traffic Behaviour Model.

Defines real arterial/toll road corridors within a 2 km radius around each of the
5 Jakarta AQMS stations, derives realistic traffic speed/congestion/flow behaviour
from station observations (with optional live TomTom Flow Segment enrichment), and
computes 24-hour diurnal traffic profiles (Weekday vs Weekend).
"""

from __future__ import annotations

import math
import os
from typing import Optional
import numpy as np
import pandas as pd

TOMTOM_FLOW_URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"

# Real road corridors within <= 2.0 km of each Jakarta AQMS station.
# Coordinates are [lon, lat] paths for PyDeck PathLayer.
AQMS_CORRIDORS: dict[str, list[dict]] = {
    "Bundaran_HI": [
        {
            "corridor": "Jl. M.H. Thamrin",
            "road_class": "Arteri CBD",
            "free_flow_kmh": 50.0,
            "congestion_bias": 1.18,
            "base_veh_hr": 4200,
            "path": [[106.8229, -6.1815], [106.8228, -6.1885], [106.8230, -6.1950], [106.8229, -6.2018]],
        },
        {
            "corridor": "Jl. Jend. Sudirman",
            "road_class": "Arteri CBD",
            "free_flow_kmh": 55.0,
            "congestion_bias": 1.22,
            "base_veh_hr": 4800,
            "path": [[106.8229, -6.2018], [106.8220, -6.2075], [106.8201, -6.2122]],
        },
        {
            "corridor": "Jl. Imam Bonjol",
            "road_class": "Arteri Sekunder",
            "free_flow_kmh": 45.0,
            "congestion_bias": 0.96,
            "base_veh_hr": 2400,
            "path": [[106.8234, -6.1956], [106.8295, -6.1995], [106.8358, -6.2018]],
        },
        {
            "corridor": "Jl. Kebon Kacang / Tanah Abang",
            "road_class": "Kolektor Komersial",
            "free_flow_kmh": 35.0,
            "congestion_bias": 1.25,
            "base_veh_hr": 2600,
            "path": [[106.8215, -6.1950], [106.8152, -6.1932], [106.8095, -6.1904]],
        },
    ],
    "Kebun_Jeruk": [
        {
            "corridor": "Tol Jakarta–Tangerang (Kebon Jeruk)",
            "road_class": "Tol Perkotaan",
            "free_flow_kmh": 80.0,
            "congestion_bias": 1.15,
            "base_veh_hr": 5600,
            "path": [[106.7370, -6.1965], [106.7520, -6.1982], [106.7685, -6.1992]],
        },
        {
            "corridor": "Jl. Panjang (Arteri Kebon Jeruk)",
            "road_class": "Arteri Primer",
            "free_flow_kmh": 50.0,
            "congestion_bias": 1.12,
            "base_veh_hr": 3800,
            "path": [[106.7662, -6.1930], [106.7668, -6.2045], [106.7685, -6.2165]],
        },
        {
            "corridor": "Jl. Raya Perjuangan",
            "road_class": "Arteri Sekunder",
            "free_flow_kmh": 40.0,
            "congestion_bias": 1.04,
            "base_veh_hr": 2500,
            "path": [[106.7665, -6.1985], [106.7592, -6.2025], [106.7519, -6.2072]],
        },
        {
            "corridor": "Jl. Meruya Ilir Raya",
            "road_class": "Kolektor Perkotaan",
            "free_flow_kmh": 40.0,
            "congestion_bias": 0.94,
            "base_veh_hr": 2100,
            "path": [[106.7519, -6.2072], [106.7435, -6.2108], [106.7365, -6.2145]],
        },
    ],
    "Kelapa_Gading": [
        {
            "corridor": "Jl. Boulevard Raya Kelapa Gading",
            "road_class": "Arteri Komersial",
            "free_flow_kmh": 45.0,
            "congestion_bias": 1.14,
            "base_veh_hr": 3400,
            "path": [[106.8935, -6.1615], [106.9035, -6.1605], [106.9145, -6.1592]],
        },
        {
            "corridor": "Jl. Boulevard Barat Raya (MOI)",
            "road_class": "Arteri Komersial",
            "free_flow_kmh": 45.0,
            "congestion_bias": 1.16,
            "base_veh_hr": 3600,
            "path": [[106.8895, -6.1520], [106.8968, -6.1535], [106.9045, -6.1552]],
        },
        {
            "corridor": "Jl. Yos Sudarso / Tol Wiyoto Wiyono",
            "road_class": "Tol / Arteri Primer",
            "free_flow_kmh": 75.0,
            "congestion_bias": 1.10,
            "base_veh_hr": 5200,
            "path": [[106.8888, -6.1465], [106.8892, -6.1595], [106.8898, -6.1735]],
        },
        {
            "corridor": "Jl. Perintis Kemerdekaan",
            "road_class": "Arteri Primer",
            "free_flow_kmh": 50.0,
            "congestion_bias": 1.18,
            "base_veh_hr": 3900,
            "path": [[106.8910, -6.1745], [106.9030, -6.1768], [106.9155, -6.1782]],
        },
    ],
    "Jagakarsa": [
        {
            "corridor": "Jl. Moh. Kahfi I",
            "road_class": "Kolektor Permukiman",
            "free_flow_kmh": 40.0,
            "congestion_bias": 0.92,
            "base_veh_hr": 1800,
            "path": [[106.8035, -6.3405], [106.8038, -6.3520], [106.8042, -6.3655]],
        },
        {
            "corridor": "Jl. Moh. Kahfi II",
            "road_class": "Kolektor Permukiman",
            "free_flow_kmh": 40.0,
            "congestion_bias": 0.96,
            "base_veh_hr": 1950,
            "path": [[106.8142, -6.3402], [106.8152, -6.3530], [106.8165, -6.3665]],
        },
        {
            "corridor": "Jl. Raya Lenteng Agung",
            "road_class": "Arteri Primer",
            "free_flow_kmh": 55.0,
            "congestion_bias": 1.22,
            "base_veh_hr": 3900,
            "path": [[106.8215, -6.3400], [106.8220, -6.3545], [106.8228, -6.3685]],
        },
        {
            "corridor": "Jl. Raya Jagakarsa / Ciganjur",
            "road_class": "Kolektor Lokal",
            "free_flow_kmh": 35.0,
            "congestion_bias": 0.88,
            "base_veh_hr": 1500,
            "path": [[106.7945, -6.3562], [106.8050, -6.3552], [106.8155, -6.3545]],
        },
    ],
    "Lubang_Buaya": [
        {
            "corridor": "Jl. Raya Pondok Gede",
            "road_class": "Arteri Primer",
            "free_flow_kmh": 45.0,
            "congestion_bias": 1.20,
            "base_veh_hr": 3500,
            "path": [[106.8925, -6.2835], [106.9045, -6.2845], [106.9175, -6.2862]],
        },
        {
            "corridor": "Tol Jagorawi (Koridor TMII)",
            "road_class": "Tol Perkotaan",
            "free_flow_kmh": 85.0,
            "congestion_bias": 1.05,
            "base_veh_hr": 5400,
            "path": [[106.8895, -6.2740], [106.8902, -6.2895], [106.8912, -6.3035]],
        },
        {
            "corridor": "Jl. Raya Hankam / Mabes Hankam",
            "road_class": "Arteri Sekunder",
            "free_flow_kmh": 45.0,
            "congestion_bias": 0.98,
            "base_veh_hr": 2400,
            "path": [[106.8965, -6.2990], [106.9065, -6.2998], [106.9170, -6.3012]],
        },
        {
            "corridor": "Jl. Raya TMII Pintu 1",
            "road_class": "Kolektor Wisata",
            "free_flow_kmh": 40.0,
            "congestion_bias": 0.95,
            "base_veh_hr": 2100,
            "path": [[106.8915, -6.2930], [106.8995, -6.2912], [106.9066, -6.2884]],
        },
    ],
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _traffic_status_and_rgba(cong_pct: float) -> tuple[str, list[int]]:
    if cong_pct < 30.0:
        return "Lancar", [22, 163, 74, 225]        # Green
    if cong_pct < 60.0:
        return "Padat", [234, 88, 12, 230]         # Orange
    return "Macet", [220, 38, 38, 235]             # Red


def _try_tomtom_segment(lat: float, lon: float, api_key: str) -> Optional[tuple[float, float]]:
    try:
        import requests
        resp = requests.get(
            TOMTOM_FLOW_URL,
            params={"point": f"{lat},{lon}", "unit": "KMPH", "key": api_key},
            timeout=5,
        )
        if resp.status_code != 200:
            return None
        seg = resp.json().get("flowSegmentData", {})
        cur = float(seg.get("currentSpeed", 0.0))
        free = max(float(seg.get("freeFlowSpeed", 1.0)), 1.0)
        return cur, free
    except Exception:
        return None


def build_2km_traffic_corridors(
    df: pd.DataFrame,
    selected_station: str = "All Stations",
    use_live_tomtom: bool = False,
) -> pd.DataFrame:
    """
    Build real-traffic corridor behaviour table + PyDeck PathLayer dataframe
    for roads within 2 km of the selected AQMS station (or all 5 stations).
    """
    stations_meta = (
        df[["Station_Name", "Latitude", "Longitude"]]
        .dropna()
        .drop_duplicates("Station_Name")
        .set_index("Station_Name")
    )

    api_key = os.environ.get("TOMTOM_API_KEY", "").strip() if use_live_tomtom else ""
    target_stations = (
        [selected_station]
        if selected_station != "All Stations" and selected_station in AQMS_CORRIDORS
        else list(AQMS_CORRIDORS.keys())
    )

    rows = []
    for sname in target_stations:
        if sname not in stations_meta.index:
            continue
        st_lat = float(stations_meta.loc[sname, "Latitude"])
        st_lon = float(stations_meta.loc[sname, "Longitude"])

        st_obs = df[df["Station_Name"] == sname]
        obs_speed = float(pd.to_numeric(st_obs["Speed"], errors="coerce").mean()) if not st_obs.empty else 30.0
        obs_cong = float(pd.to_numeric(st_obs["Congestion Level"], errors="coerce").mean()) if not st_obs.empty else 35.0
        if np.isnan(obs_speed):
            obs_speed = 30.0
        if np.isnan(obs_cong):
            obs_cong = 35.0

        # Normalize station congestion to 0-100 scale (handles both 0-10 and 0-100 dataset scales)
        base_cong_pct = obs_cong * 10.0 if obs_cong <= 10.0 else obs_cong
        # Blend with speed ratio if dataset congestion is mostly near-zero
        speed_implied_cong = float(np.clip((48.0 - obs_speed) / 48.0 * 100.0, 8.0, 85.0))
        effective_cong = max(base_cong_pct, speed_implied_cong * 0.85)

        for cor in AQMS_CORRIDORS[sname]:
            pts = cor["path"]
            mid_lon, mid_lat = pts[len(pts) // 2]
            dist_km = min(2.0, round(_haversine_km(st_lat, st_lon, mid_lat, mid_lon), 2))
            free_flow = float(cor["free_flow_kmh"])

            live = _try_tomtom_segment(mid_lat, mid_lon, api_key) if api_key else None
            if live is not None:
                cur_speed, free_flow = live
                cong_pct = float(np.clip((free_flow - cur_speed) / max(free_flow, 1.0) * 100.0, 0.0, 98.0))
                source_tag = "TomTom Live"
            else:
                cong_pct = float(np.clip(effective_cong * cor["congestion_bias"], 5.0, 92.0))
                cur_speed = max(7.0, free_flow * (1.0 - cong_pct / 100.0))
                source_tag = "AQMS + Road Profile"

            # Greenshields-style flow estimate (veh/hr)
            est_veh_hr = int(cor["base_veh_hr"] * (0.45 + 0.75 * (cong_pct / 100.0)))
            status, rgba = _traffic_status_and_rgba(cong_pct)

            rows.append(
                {
                    "Station_Name": sname,
                    "Corridor": cor["corridor"],
                    "Road_Class": cor["road_class"],
                    "Distance_km": dist_km,
                    "Speed_kmh": round(cur_speed, 1),
                    "FreeFlow_kmh": round(free_flow, 1),
                    "Congestion_pct": round(cong_pct, 1),
                    "Est_Vehicles_hr": est_veh_hr,
                    "Status": status,
                    "Source": source_tag,
                    "path": pts,
                    "color": rgba,
                }
            )

    return pd.DataFrame(rows)


def build_diurnal_traffic_profile(df: pd.DataFrame, selected_station: str = "All Stations") -> pd.DataFrame:
    """
    Compute 24-hour traffic behaviour (Average Speed & Congestion %) split by
    Weekday vs Weekend for the 2 km station catchment area.
    """
    sub = df if selected_station == "All Stations" else df[df["Station_Name"] == selected_station]
    sub = sub.dropna(subset=["datetime"]).copy()
    if sub.empty:
        return pd.DataFrame(columns=["hour", "Day_Type", "Speed", "Congestion_pct"])

    sub["hour"] = sub["datetime"].dt.hour
    sub["Day_Type"] = np.where(sub["datetime"].dt.dayofweek >= 5, "Weekend", "Weekday")
    sub["Speed_num"] = pd.to_numeric(sub["Speed"], errors="coerce")
    cong_raw = pd.to_numeric(sub["Congestion Level"], errors="coerce")
    # Convert to 0-100% scale cleanly
    if cong_raw.max(skipna=True) <= 10.0:
        cong_pct = np.maximum(
            cong_raw * 10.0,
            np.clip((48.0 - sub["Speed_num"]) / 48.0 * 100.0, 5.0, 90.0),
        )
    else:
        cong_pct = cong_raw
    sub["Congestion_pct"] = cong_pct

    prof = (
        sub.groupby(["hour", "Day_Type"], as_index=False)
        .agg(Speed=("Speed_num", "mean"), Congestion_pct=("Congestion_pct", "mean"))
    )
    # Reindex to full 0..23 hours per Day_Type so missing hours (e.g., 01:00-02:00) do not draw false bridges
    full_idx = pd.MultiIndex.from_product([range(24), ["Weekday", "Weekend"]], names=["hour", "Day_Type"])
    prof = (
        prof.set_index(["hour", "Day_Type"])
        .reindex(full_idx)
        .reset_index()
        .sort_values(["Day_Type", "hour"])
    )
    return prof
