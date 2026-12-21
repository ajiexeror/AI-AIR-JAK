"""
Spatial Distribution Analysis for Jakarta AQMS Station Coverage Areas.

Models smooth spatial pollutant dispersion (Green -> Yellow -> Orange -> Red)
driven by real-time/same-hour traffic intensity along road corridors within the
coverage area of each Jakarta AQMS station, combined with Inverse Distance
Weighting (IDW) across the 5 AQMS stations.
"""

from __future__ import annotations

import math
import numpy as np
import pandas as pd

from src.traffic_corridors import AQMS_CORRIDORS

STATION_LAND_USE: dict[str, dict[str, str]] = {
    "Bundaran_HI": {
        "land_use": "CBD / High-Density Commercial",
        "urban_zone": "Jakarta Pusat",
        "traffic_influence": "Very High (Arteri CBD)",
    },
    "Kebun_Jeruk": {
        "land_use": "Urban Residential & Toll Corridor",
        "urban_zone": "Jakarta Barat",
        "traffic_influence": "High (Tol Jakarta–Tangerang)",
    },
    "Kelapa_Gading": {
        "land_use": "Commercial Hub & Port-Access Arterial",
        "urban_zone": "Jakarta Utara",
        "traffic_influence": "High (Boulevard & Tol Wiyoto)",
    },
    "Jagakarsa": {
        "land_use": "Suburban Residential & Green Buffer",
        "urban_zone": "Jakarta Selatan",
        "traffic_influence": "Moderate (Arteri Lenteng Agung)",
    },
    "Lubang_Buaya": {
        "land_use": "Mixed Suburban & Toll Fringe",
        "urban_zone": "Jakarta Timur",
        "traffic_influence": "Moderate–High (Pondok Gede & Jagorawi)",
    },
}

# Continuous Green -> Yellow -> Orange -> Red Plotly colorscale (matching GIS heatmap reference)
GIS_TRAFFIC_COLORSCALE = [
    [0.00, "#00d930"],
    [0.25, "#a6f000"],
    [0.50, "#ffe100"],
    [0.75, "#ff7b00"],
    [1.00, "#e60000"],
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def continuous_gyor_rgba(norm_val: float, alpha: int = 175) -> list[int]:
    """Interpolate a normalized value in [0, 1] along Green -> Yellow -> Orange -> Red."""
    t = float(np.clip(norm_val, 0.0, 1.0))
    stops = [
        (0.00, (0, 217, 48)),
        (0.30, (180, 240, 0)),
        (0.55, (255, 215, 0)),
        (0.78, (255, 120, 0)),
        (1.00, (230, 0, 0)),
    ]
    for (t0, c0), (t1, c1) in zip(stops[:-1], stops[1:]):
        if t <= t1:
            f = (t - t0) / max(t1 - t0, 1e-6)
            r = int(round(c0[0] + f * (c1[0] - c0[0])))
            g = int(round(c0[1] + f * (c1[1] - c0[1])))
            b = int(round(c0[2] + f * (c1[2] - c0[2])))
            return [r, g, b, alpha]
    return [230, 0, 0, alpha]


def _point_to_segment_dist_km(
    pts_lat: np.ndarray,
    pts_lon: np.ndarray,
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> np.ndarray:
    """Vectorized shortest distance (km) from grid points to a road polyline segment."""
    cos_lat = math.cos(math.radians(-6.2))
    px = pts_lon * 111.32 * cos_lat
    py = pts_lat * 111.32
    x1, y1 = lon1 * 111.32 * cos_lat, lat1 * 111.32
    x2, y2 = lon2 * 111.32 * cos_lat, lat2 * 111.32

    dx, dy = x2 - x1, y2 - y1
    seg_len2 = dx * dx + dy * dy
    if seg_len2 < 1e-9:
        return np.sqrt((px - x1) ** 2 + (py - y1) ** 2)

    proj = np.clip(((px - x1) * dx + (py - y1) * dy) / seg_len2, 0.0, 1.0)
    cx = x1 + proj * dx
    cy = y1 + proj * dy
    return np.sqrt((px - cx) ** 2 + (py - cy) ** 2)


def _derive_congestion_pct(speed: float, raw_cong: float, hour: int, is_weekend: bool) -> float:
    """Derive a consistent 0-100% traffic congestion index from observed Speed + Congestion Level + hour."""
    base_raw = raw_cong * 10.0 if raw_cong <= 10.0 else raw_cong
    speed_implied = float(np.clip((48.0 - speed) / 48.0 * 100.0, 8.0, 88.0))
    # Modulate gently with Jakarta diurnal traffic rhythm so same-hour shifts are realistic
    diurnal_bump = 0.0
    if not is_weekend:
        if 7 <= hour <= 9:
            diurnal_bump = 12.0
        elif 17 <= hour <= 20:
            diurnal_bump = 16.0
        elif 0 <= hour <= 4:
            diurnal_bump = -14.0
    else:
        if 0 <= hour <= 5:
            diurnal_bump = -16.0
    return float(np.clip(max(base_raw, speed_implied * 0.9) + diurnal_bump, 5.0, 95.0))


def get_same_hour_station_snapshot(df: pd.DataFrame, target_dt: pd.Timestamp, pollutant: str) -> pd.DataFrame:
    """
    Extract each AQMS station's pollutant & traffic snapshot at the exact target
    date & hour (falling back to the closest available observation within +-24h
    or latest observation if a station has a gap at that timestamp).
    """
    ts = pd.Timestamp(target_dt)
    hour = int(ts.hour)
    is_weekend = bool(ts.weekday() >= 5)

    rows = []
    for sname, grp in df.groupby("Station_Name"):
        g = grp.dropna(subset=["datetime"]).sort_values("datetime")
        if g.empty:
            continue
        exact = g[g["datetime"] == ts]
        if not exact.empty:
            rec = exact.iloc[-1]
            match_type = "Exact hour"
        else:
            diffs = (g["datetime"] - ts).abs()
            idx = diffs.idxmin()
            rec = g.loc[idx]
            hrs_off = int(round(diffs.loc[idx].total_seconds() / 3600.0))
            match_type = f"Nearest ({hrs_off}h offset)"

        pol_val = float(pd.to_numeric(rec.get(pollutant), errors="coerce"))
        speed = float(pd.to_numeric(rec.get("Speed"), errors="coerce"))
        raw_cong = float(pd.to_numeric(rec.get("Congestion Level"), errors="coerce"))
        if np.isnan(speed):
            speed = 30.0
        if np.isnan(raw_cong):
            raw_cong = 25.0
        cong_pct = _derive_congestion_pct(speed, raw_cong, hour=hour, is_weekend=is_weekend)

        rows.append(
            {
                "Station_Name": str(sname),
                "Latitude": float(rec["Latitude"]),
                "Longitude": float(rec["Longitude"]),
                "x_km": float(rec["x_km"]),
                "y_km": float(rec["y_km"]),
                "Observed_At": pd.Timestamp(rec["datetime"]),
                "Match_Type": match_type,
                "Pollutant_Value": pol_val,
                "Speed_kmh": round(speed, 1),
                "Congestion_pct": round(cong_pct, 1),
                "Land_Use": STATION_LAND_USE.get(str(sname), {}).get("land_use", "Urban"),
                "Urban_Zone": STATION_LAND_USE.get(str(sname), {}).get("urban_zone", "DKI Jakarta"),
            }
        )

    snap = pd.DataFrame(rows).dropna(subset=["Pollutant_Value"]).sort_values("Pollutant_Value", ascending=False).reset_index(drop=True)
    if not snap.empty:
        net_mean = float(snap["Pollutant_Value"].mean())
        snap["Spatial_Anomaly"] = (snap["Pollutant_Value"] - net_mean).round(2)
        snap["Anomaly_Pct"] = ((snap["Pollutant_Value"] - net_mean) / max(net_mean, 1e-6) * 100.0).round(1)
        snap["Dist_Center_km"] = np.sqrt(snap["x_km"] ** 2 + snap["y_km"] ** 2).round(2)
    return snap


def build_traffic_driven_spatial_surface(
    station_snap: pd.DataFrame,
    selected_station: str = "All Stations",
    radius_km: float = 2.0,
    power: float = 2.0,
    traffic_weight: float = 0.45,
    grid_n: int = 55,
) -> dict:
    """
    Build a continuous 2D spatial pollutant surface driven by:
      1) IDW interpolation of same-hour AQMS station pollutant observations, AND
      2) Gaussian line-source traffic plume along real road corridors within the
         coverage area, weighted by the same-hour traffic congestion level.

    Returns dict with:
      - `lat_vec`, `lon_vec`, `z_matrix` (2D array with NaN outside coverage radius, for smooth Plotly Contour)
      - `traffic_matrix` (2D traffic intensity index 0-100)
      - `grid_df` (flattened valid points with continuous Green->Yellow->Orange->Red RGBA for PyDeck)
      - `z_min`, `z_max`, `peak_val`, `traffic_boost_pct`
    """
    if station_snap.empty:
        return {"grid_df": pd.DataFrame()}

    st_lats = station_snap["Latitude"].to_numpy(dtype=float)
    st_lons = station_snap["Longitude"].to_numpy(dtype=float)
    st_vals = station_snap["Pollutant_Value"].to_numpy(dtype=float)
    st_cong_map = dict(zip(station_snap["Station_Name"], station_snap["Congestion_pct"]))

    deg_pad = radius_km / 111.0
    if selected_station != "All Stations" and selected_station in station_snap["Station_Name"].values:
        sel = station_snap[station_snap["Station_Name"] == selected_station].iloc[0]
        focus_lats = np.array([float(sel["Latitude"])])
        focus_lons = np.array([float(sel["Longitude"])])
        lat_min, lat_max = focus_lats[0] - deg_pad, focus_lats[0] + deg_pad
        lon_min, lon_max = focus_lons[0] - deg_pad, focus_lons[0] + deg_pad
        target_stations = [selected_station]
    else:
        focus_lats, focus_lons = st_lats, st_lons
        lat_min, lat_max = float(st_lats.min()) - deg_pad, float(st_lats.max()) + deg_pad
        lon_min, lon_max = float(st_lons.min()) - deg_pad, float(st_lons.max()) + deg_pad
        target_stations = station_snap["Station_Name"].tolist()

    lat_vec = np.linspace(lat_min, lat_max, grid_n)
    lon_vec = np.linspace(lon_min, lon_max, grid_n)
    lon_grid, lat_grid = np.meshgrid(lon_vec, lat_vec)
    pts_lat = lat_grid.ravel()
    pts_lon = lon_grid.ravel()

    cos_lat = math.cos(math.radians(-6.2))
    dlat_all = (pts_lat[:, None] - st_lats[None, :]) * 111.32
    dlon_all = (pts_lon[:, None] - st_lons[None, :]) * 111.32 * cos_lat
    dist_all = np.maximum(np.sqrt(dlat_all**2 + dlon_all**2), 0.05)

    dlat_f = (pts_lat[:, None] - focus_lats[None, :]) * 111.32
    dlon_f = (pts_lon[:, None] - focus_lons[None, :]) * 111.32 * cos_lat
    min_focus_dist = np.sqrt(dlat_f**2 + dlon_f**2).min(axis=1)
    in_coverage = min_focus_dist <= radius_km

    # 1. IDW background pollutant concentration at the exact hour
    weights = 1.0 / (dist_all ** power)
    idw_flat = (weights @ st_vals) / weights.sum(axis=1)

    # 2. Same-hour traffic-corridor Gaussian dispersion field (sigma = 0.45 km)
    sigma_km = 0.45 if radius_km <= 2.5 else 0.70
    traffic_plume = np.zeros_like(pts_lat, dtype=float)
    for sname in target_stations:
        st_cong = float(st_cong_map.get(sname, 40.0))
        for cor in AQMS_CORRIDORS.get(sname, []):
            pts = cor["path"]
            cor_cong = float(np.clip(st_cong * cor["congestion_bias"], 5.0, 98.0))
            cor_weight = (cor_cong / 100.0) * (cor["base_veh_hr"] / 4000.0)
            seg_min_d = np.full_like(pts_lat, 999.0)
            for (lo1, la1), (lo2, la2) in zip(pts[:-1], pts[1:]):
                d_seg = _point_to_segment_dist_km(pts_lat, pts_lon, la1, lo1, la2, lo2)
                seg_min_d = np.minimum(seg_min_d, d_seg)
            traffic_plume += cor_weight * np.exp(-(seg_min_d ** 2) / (2.0 * sigma_km ** 2))

    # Normalize traffic intensity inside coverage area to 0..100
    valid_plume = traffic_plume[in_coverage]
    p_max = float(valid_plume.max()) if valid_plume.size > 0 and valid_plume.max() > 0 else 1.0
    traffic_idx = np.clip((traffic_plume / p_max) * 100.0, 0.0, 100.0)

    # Combine IDW background with traffic-driven local uplift/attenuation
    mean_trf = float(traffic_idx[in_coverage].mean()) if np.any(in_coverage) else 50.0
    # Radial slight decay near outer edge + strong uplift along congested corridors
    trf_factor = 1.0 + traffic_weight * ((traffic_idx - mean_trf) / 100.0)
    radial_decay = 1.0 - 0.06 * np.minimum(min_focus_dist / max(radius_km, 0.5), 1.0)
    est_flat = np.maximum(0.0, idw_flat * trf_factor * radial_decay)

    z_matrix = np.where(in_coverage, est_flat, np.nan).reshape(grid_n, grid_n)
    trf_matrix = np.where(in_coverage, traffic_idx, np.nan).reshape(grid_n, grid_n)

    valid_vals = est_flat[in_coverage]
    z_min = float(valid_vals.min()) if valid_vals.size else 0.0
    z_max = float(valid_vals.max()) if valid_vals.size else 100.0
    z_span = max(z_max - z_min, 1e-6)
    peak_boost = ((z_max - float(idw_flat[in_coverage].mean())) / max(float(idw_flat[in_coverage].mean()), 1e-6)) * 100.0

    # Keep circle radius compact & alpha light so stacked grid cells stay airy over the street map
    cell_radius_m = int(max(65, (radius_km * 1000.0) / (grid_n * 0.78)))
    v_lats = pts_lat[in_coverage]
    v_lons = pts_lon[in_coverage]
    v_est = est_flat[in_coverage]
    v_trf = traffic_idx[in_coverage]
    v_dist = min_focus_dist[in_coverage]

    step = max(1, len(v_est) // 1600)
    rows = []
    for lat, lon, val, trf, r_km in zip(v_lats[::step], v_lons[::step], v_est[::step], v_trf[::step], v_dist[::step]):
        norm = (float(val) - z_min) / z_span
        rows.append(
            {
                "Latitude": float(lat),
                "Longitude": float(lon),
                "Estimated_Value": round(float(val), 2),
                "Traffic_Index": round(float(trf), 1),
                "Distance_km": round(float(r_km), 2),
                "cell_radius_m": cell_radius_m,
                "fill_color": continuous_gyor_rgba(norm, alpha=90),
            }
        )

    return {
        "lat_vec": lat_vec,
        "lon_vec": lon_vec,
        "z_matrix": z_matrix,
        "traffic_matrix": trf_matrix,
        "grid_df": pd.DataFrame(rows),
        "z_min": round(z_min, 2),
        "z_max": round(z_max, 2),
        "peak_boost_pct": round(float(peak_boost), 1),
    }


def build_concentric_ring_analysis(
    grid_df: pd.DataFrame,
    max_radius_km: float = 2.0,
    station_count: int = 1,
) -> pd.DataFrame:
    """Aggregate estimated pollutant & traffic intensity across concentric distance rings."""
    ring_edges = [0.0, 0.5, 1.0, 2.0, 3.5, 5.0]
    ring_edges = [e for e in ring_edges if e < max_radius_km] + [max_radius_km]
    ring_edges = sorted(set(ring_edges))

    rows = []
    for r0, r1 in zip(ring_edges[:-1], ring_edges[1:]):
        ring_area = math.pi * (r1**2 - r0**2) * station_count
        sub = grid_df[(grid_df["Distance_km"] >= r0) & (grid_df["Distance_km"] <= r1)] if not grid_df.empty else pd.DataFrame()
        if sub.empty:
            continue
        rows.append(
            {
                "Ring": f"{r0:.1f} – {r1:.1f} km",
                "Ring_Area_km2": round(ring_area, 2),
                "Mean_Est": round(float(sub["Estimated_Value"].mean()), 2),
                "Max_Est": round(float(sub["Estimated_Value"].max()), 2),
                "Mean_Traffic_Idx": round(float(sub["Traffic_Index"].mean()), 1) if "Traffic_Index" in sub else 0.0,
            }
        )
    return pd.DataFrame(rows)


def build_interstation_distance_matrix(station_snap: pd.DataFrame) -> pd.DataFrame:
    names = station_snap["Station_Name"].tolist()
    coords = list(zip(station_snap["Latitude"], station_snap["Longitude"]))
    mat = np.zeros((len(names), len(names)), dtype=float)
    for i, (la1, lo1) in enumerate(coords):
        for j, (la2, lo2) in enumerate(coords):
            mat[i, j] = round(haversine_km(la1, lo1, la2, lo2), 2)
    return pd.DataFrame(mat, index=names, columns=names)


def _angular_diff(a: np.ndarray, b: float) -> np.ndarray:
    """Shortest signed angular distance in [-pi, pi]."""
    return np.arctan2(np.sin(a - b), np.cos(a - b))


def _polygon_area_km2(coords_lon_lat: list[list[float]], ref_lat: float = -6.2) -> float:
    """Shoelace polygon area in km^2."""
    if len(coords_lon_lat) < 3:
        return 0.0
    cos_lat = math.cos(math.radians(ref_lat))
    pts = np.asarray(coords_lon_lat, dtype=float)
    x = pts[:, 0] * 111.32 * cos_lat
    y = pts[:, 1] * 111.32
    return float(0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def build_traffic_dispersion_polygons(
    df: pd.DataFrame,
    selected_station: str = "All Stations",
    pollutant: str = "PM2.5",
    max_radius_km: float = 2.0,
    agg_fn: str = "mean",
    guideline: str = "ISPU (KLHK)",
) -> pd.DataFrame:
    """
    Build 3 nested, organic, traffic-corridor-stretched dispersion polygons
    around each Jakarta AQMS station (Outer Yellow -> Moderate Orange -> High Impact Pink/Red).

    Polygon extent dynamically scales with BOTH:
      1) Pollutant intensity (`pol_val` relative to active ISPU/WHO guideline scale) —
         smaller pollutant values produce compact zones, larger values expand the plume!
      2) Real road corridor traffic congestion along `AQMS_CORRIDORS`.
    """
    stations_meta = (
        df[["Station_Name", "Latitude", "Longitude"]]
        .dropna()
        .drop_duplicates("Station_Name")
        .set_index("Station_Name")
    )

    target_stations = (
        [selected_station]
        if selected_station != "All Stations" and selected_station in AQMS_CORRIDORS
        else [s for s in AQMS_CORRIDORS.keys() if s in stations_meta.index]
    )

    # Guideline reference scale (value at which dispersion reaches full 1.0x nominal 2 km footprint)
    if guideline == "WHO":
        ref_scale_map = {"PM2.5": 45.0, "PM10": 75.0, "NO2": 50.0, "SO2": 60.0, "O3": 70.0, "CO": 35.0}
    else:
        ref_scale_map = {p: 85.0 for p in ("PM2.5", "PM10", "NO2", "SO2", "O3", "CO")}
    ref_val = float(ref_scale_map.get(pollutant, 85.0))

    # 3 nested tiers ordered Outer -> Middle -> Inner (translucent light alphas so basemap stays bright & crisp)
    zone_specs = [
        {
            "tier": 3,
            "zone_name": "Outer Dispersion Zone (Low–Moderate)",
            "base_frac": 0.68,
            "corridor_amp": 0.36,
            "lobe_sigma": 0.34,
            "val_mult": 0.84,
            "pol_exp": 0.65,
            "fill_color": [250, 232, 80, 68],     # Soft Translucent Yellow
            "line_color": [37, 117, 232, 200],    # Crisp GIS Blue outer border
            "line_width_m": 35,
        },
        {
            "tier": 2,
            "zone_name": "Moderate Traffic Dispersion Zone",
            "base_frac": 0.43,
            "corridor_amp": 0.35,
            "lobe_sigma": 0.25,
            "val_mult": 1.00,
            "pol_exp": 0.80,
            "fill_color": [248, 174, 82, 82],     # Soft Translucent Orange
            "line_color": [224, 130, 35, 145],
            "line_width_m": 20,
        },
        {
            "tier": 1,
            "zone_name": "High Traffic Impact Core",
            "base_frac": 0.20,
            "corridor_amp": 0.38,
            "lobe_sigma": 0.14,
            "val_mult": 1.18,
            "pol_exp": 0.95,
            "fill_color": [238, 92, 126, 98],     # Soft Translucent Coral Pink/Red
            "line_color": [204, 48, 86, 170],
            "line_width_m": 20,
        },
    ]

    thetas = np.linspace(0.0, 2.0 * math.pi, 160, endpoint=False)
    cos_lat_global = math.cos(math.radians(-6.2))
    rows = []

    for sname in target_stations:
        if sname not in stations_meta.index:
            continue
        st_lat = float(stations_meta.loc[sname, "Latitude"])
        st_lon = float(stations_meta.loc[sname, "Longitude"])

        st_obs = df[df["Station_Name"] == sname]
        pol_series = pd.to_numeric(st_obs[pollutant], errors="coerce").dropna() if not st_obs.empty and pollutant in st_obs else pd.Series(dtype=float)
        if not pol_series.empty:
            pol_val = float(getattr(pol_series, agg_fn)())
        else:
            pol_val = 0.0

        # Skip drawing dispersion plume if station has no observations for this pollutant in the period
        if pol_val <= 0.0:
            continue

        obs_speed = float(pd.to_numeric(st_obs["Speed"], errors="coerce").mean()) if not st_obs.empty and "Speed" in st_obs else 30.0
        obs_cong = float(pd.to_numeric(st_obs["Congestion Level"], errors="coerce").mean()) if not st_obs.empty and "Congestion Level" in st_obs else 35.0
        if np.isnan(obs_speed):
            obs_speed = 30.0
        if np.isnan(obs_cong):
            obs_cong = 35.0

        base_cong = obs_cong * 10.0 if obs_cong <= 10.0 else obs_cong
        spd_cong = float(np.clip((48.0 - obs_speed) / 48.0 * 100.0, 12.0, 88.0))
        st_cong_pct = max(base_cong, spd_cong * 0.88)

        # Normalized pollutant severity ratio (0.1 -> compact, 1.0 -> full 2 km, >1.0 -> expanded)
        pol_ratio = float(np.clip(pol_val / max(ref_val, 1.0), 0.12, 1.55))

        # Extract directional bearings & traffic weights for all corridor branches extending from station
        lobes: list[tuple[float, float]] = []
        for cor in AQMS_CORRIDORS.get(sname, []):
            cor_weight = float(np.clip((st_cong_pct / 100.0) * cor["congestion_bias"], 0.25, 1.25))
            pts = cor["path"]
            for lo, la in [pts[0], pts[-1], pts[len(pts) // 2]]:
                dx = (lo - st_lon) * 111.32 * cos_lat_global
                dy = (la - st_lat) * 111.32
                dist = math.hypot(dx, dy)
                if dist >= 0.12:
                    ang = math.atan2(dy, dx)
                    reach_w = min(dist / max(max_radius_km, 0.5), 1.15)
                    lobes.append((ang, cor_weight * (0.65 + 0.35 * reach_w)))

        seed_phase = (sum(ord(ch) for ch in sname) % 17) * 0.37
        organic_wobble = (
            0.055 * np.sin(3.0 * thetas + seed_phase)
            + 0.035 * np.cos(5.0 * thetas - seed_phase * 0.7)
            + 0.020 * np.sin(7.0 * thetas + 1.1)
        )

        cos_lat = math.cos(math.radians(st_lat))
        for spec in zone_specs:
            # Dynamic radius scale driven by pollutant level (small pollutant -> small zone, large -> large zone)
            pol_scale = float(np.clip(pol_ratio ** spec["pol_exp"], 0.24, 1.32))
            eff_radius = max_radius_km * pol_scale

            r_km = np.full_like(thetas, eff_radius * spec["base_frac"], dtype=float)
            lobe_sum = np.zeros_like(thetas, dtype=float)
            for ang, w in lobes:
                d_ang = _angular_diff(thetas, ang)
                lobe_sum = np.maximum(lobe_sum, w * np.exp(-(d_ang ** 2) / (2.0 * (spec["lobe_sigma"] ** 2))))

            r_km = r_km + (eff_radius * spec["corridor_amp"]) * lobe_sum
            r_km = r_km * (1.0 + organic_wobble)
            r_km = np.clip(r_km, 0.08, max_radius_km * 1.40)

            poly_coords = []
            for th, rk in zip(thetas, r_km):
                d_lat = (rk * math.sin(th)) / 111.32
                d_lon = (rk * math.cos(th)) / (111.32 * cos_lat)
                poly_coords.append([round(st_lon + d_lon, 6), round(st_lat + d_lat, 6)])
            poly_coords.append(poly_coords[0])

            area_km2 = _polygon_area_km2(poly_coords, ref_lat=st_lat)
            est_val = round(pol_val * spec["val_mult"], 1)
            max_reach = round(float(r_km.max()), 2)

            rows.append(
                {
                    "Station_Name": sname,
                    "Tier": spec["tier"],
                    "Zone_Name": spec["zone_name"],
                    "Pollutant": pollutant,
                    "Est_Value": est_val,
                    "Congestion_pct": round(st_cong_pct, 1),
                    "Area_km2": round(area_km2, 2),
                    "Max_Reach_km": max_reach,
                    "polygon": poly_coords,
                    "fill_color": spec["fill_color"],
                    "line_color": spec["line_color"],
                    "line_width_m": spec["line_width_m"],
                }
            )

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(["Tier", "Station_Name"], ascending=[False, True]).reset_index(drop=True)


def polygons_df_to_geojson(disp_df: pd.DataFrame) -> dict:
    """Convert dispersion polygon DataFrame into a standard RFC 7946 GeoJSON FeatureCollection."""
    features = []
    if disp_df.empty:
        return {"type": "FeatureCollection", "features": features}

    for _, r in disp_df.iterrows():
        title = str(r["Zone_Name"])
        line1 = f"Station: {r['Station_Name']}"
        line2 = f"Est. {r['Pollutant']}: {r['Est_Value']} | Congestion: {r['Congestion_pct']}%"
        line3 = f"Area: {r['Area_km2']} km² | Max Reach: {r['Max_Reach_km']} km"
        features.append(
            {
                "type": "Feature",
                "tooltip_title": title,
                "tooltip_line1": line1,
                "tooltip_line2": line2,
                "tooltip_line3": line3,
                "properties": {
                    "Station_Name": str(r["Station_Name"]),
                    "Zone_Name": title,
                    "Tier": int(r["Tier"]),
                    "fill_color": list(r["fill_color"]),
                    "line_color": list(r["line_color"]),
                    "line_width_m": float(r["line_width_m"]),
                    "tooltip_title": title,
                    "tooltip_line1": line1,
                    "tooltip_line2": line2,
                    "tooltip_line3": line3,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [r["polygon"]],
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}

