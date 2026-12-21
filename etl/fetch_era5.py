"""
ETL Module 1 — ERA5 Meteorology Fetcher & xarray NetCDF Interpolator.

Capabilities:
- Mode `live`: Downloads ERA5 hourly single-level NetCDF (.nc) from Copernicus CDS API
  using CDS_API_URL & CDS_API_KEY from .env, interpolates to the 5 Jakarta AQMS station
  coordinates via xarray (bilinear), harmonizes physical units, and converts UTC -> WIB.
- Mode `dummy`: Generates realistic Jakarta diurnal meteorological series for all 5 stations.
- Saves output to: data/sources/era5/ERA5Data_yyyymmdd_HH24miSS.csv
"""

from __future__ import annotations

import argparse
import math
import os
import tempfile
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd

from etl.config import (
    JAKARTA_BBOX,
    generate_hourly_window,
    get_mode,
    load_stations,
    make_source_path,
    now_wib,
)

ERA5_VARIABLES = [
    "2m_temperature",
    "2m_dewpoint_temperature",
    "surface_pressure",
    "10m_u_component_of_wind",
    "10m_v_component_of_wind",
    "total_precipitation",
    "total_cloud_cover",
    "boundary_layer_height",
    "surface_solar_radiation_downwards",
]


def ensure_cdsapirc() -> Path:
    cds_url = os.environ.get("CDS_API_URL", "https://cds.climate.copernicus.eu/api")
    cds_key = os.environ.get("CDS_API_KEY", "")
    if not cds_key:
        raise RuntimeError("CDS_API_KEY is missing in environment / .env")
    rc_path = Path.home() / ".cdsapirc"
    rc_path.write_text(f"url: {cds_url}\nkey: {cds_key}\n", encoding="utf-8")
    os.chmod(rc_path, 0o600)
    return rc_path


def _relative_humidity_pct(temp_c: np.ndarray, dewpoint_c: np.ndarray) -> np.ndarray:
    """Magnus-Tetens approximation for Relative Humidity (%)."""
    a, b = 17.625, 243.04
    num = np.exp((a * dewpoint_c) / (b + dewpoint_c))
    den = np.exp((a * temp_c) / (b + temp_c))
    return np.clip(100.0 * (num / den), 0.0, 100.0)


def _open_era5_dataset(nc_path: Path):
    """
    Open an ERA5 NetCDF file with xarray.
    Handles CDS-2 responses that wrap multiple stream NetCDF files (instant + accum)
    inside a ZIP archive even when the filename ends with .nc.
    """
    import xarray as xr

    if zipfile.is_zipfile(nc_path):
        tmp_dir = tempfile.TemporaryDirectory()
        with zipfile.ZipFile(nc_path, "r") as zf:
            zf.extractall(tmp_dir.name)
        nc_files = sorted(Path(tmp_dir.name).rglob("*.nc"))
        if not nc_files:
            tmp_dir.cleanup()
            raise RuntimeError(f"ZIP archive {nc_path} contains no .nc files")
        datasets = [xr.open_dataset(f) for f in nc_files]
        merged = xr.merge(datasets, compat="override")
        return merged, datasets, tmp_dir

    ds = xr.open_dataset(nc_path)
    return ds, [ds], None


def _bilinear_interp_point(ds, lat: float, lon: float) -> pd.DataFrame:
    """
    Pure-NumPy bilinear interpolation of an ERA5 xarray Dataset at (lat, lon),
    avoiding hard dependency on SciPy inside slim Docker containers.
    """
    lats = np.asarray(ds["latitude"].to_numpy(), dtype=float)
    lons = np.asarray(ds["longitude"].to_numpy(), dtype=float)

    # Sort ascending indices for clean bracketing (ERA5 latitude is typically descending)
    lat_order = np.argsort(lats)
    lon_order = np.argsort(lons)
    lats_s = lats[lat_order]
    lons_s = lons[lon_order]

    lat_c = float(np.clip(lat, lats_s[0], lats_s[-1]))
    lon_c = float(np.clip(lon, lons_s[0], lons_s[-1]))

    i1 = int(np.searchsorted(lats_s, lat_c))
    i1 = max(1, min(i1, len(lats_s) - 1)) if len(lats_s) > 1 else 0
    i0 = max(0, i1 - 1)

    j1 = int(np.searchsorted(lons_s, lon_c))
    j1 = max(1, min(j1, len(lons_s) - 1)) if len(lons_s) > 1 else 0
    j0 = max(0, j1 - 1)

    wy = (lat_c - lats_s[i0]) / (lats_s[i1] - lats_s[i0]) if i1 != i0 else 0.0
    wx = (lon_c - lons_s[j0]) / (lons_s[j1] - lons_s[j0]) if j1 != j0 else 0.0

    # Map back to original dataset index positions
    oi0, oi1 = int(lat_order[i0]), int(lat_order[i1])
    oj0, oj1 = int(lon_order[j0]), int(lon_order[j1])

    time_coord = "valid_time" if "valid_time" in ds.coords else "time"
    out = {time_coord: ds[time_coord].to_numpy()}
    for var in ds.data_vars:
        da = ds[var]
        if "latitude" in da.dims and "longitude" in da.dims:
            v00 = np.asarray(da.isel(latitude=oi0, longitude=oj0).to_numpy(), dtype=float)
            v01 = np.asarray(da.isel(latitude=oi0, longitude=oj1).to_numpy(), dtype=float)
            v10 = np.asarray(da.isel(latitude=oi1, longitude=oj0).to_numpy(), dtype=float)
            v11 = np.asarray(da.isel(latitude=oi1, longitude=oj1).to_numpy(), dtype=float)
            val = (1 - wy) * ((1 - wx) * v00 + wx * v01) + wy * ((1 - wx) * v10 + wx * v11)
            out[var] = val
    return pd.DataFrame(out)


def extract_era5_netcdf(nc_path: Path, stations_df: pd.DataFrame) -> pd.DataFrame:
    """
    Read an ERA5 NetCDF file with xarray, bilinear-interpolate to each AQMS station,
    convert units (K->C, Pa->hPa, u/v->wind_speed & wind_direction), and shift UTC -> WIB (+7h).
    """
    ds, opened_list, tmp_dir = _open_era5_dataset(nc_path)
    time_coord = "valid_time" if "valid_time" in ds.coords else "time"

    records = []
    try:
        for _, st in stations_df.iterrows():
            lat = float(st["Latitude"])
            lon = float(st["Longitude"])
            pdf = _bilinear_interp_point(ds, lat, lon)

            # Convert UTC -> WIB (+7h, tz-naive)
            utc_ts = pd.to_datetime(pdf[time_coord], utc=True)
            wib_ts = (utc_ts + pd.Timedelta(hours=7)).dt.tz_localize(None)

            temp_c = pdf["t2m"].to_numpy(dtype=float) - 273.15 if "t2m" in pdf else np.nan
            dew_c = pdf["d2m"].to_numpy(dtype=float) - 273.15 if "d2m" in pdf else np.nan
            rh = _relative_humidity_pct(temp_c, dew_c) if "t2m" in pdf and "d2m" in pdf else np.nan
            pressure_hpa = pdf["sp"].to_numpy(dtype=float) / 100.0 if "sp" in pdf else np.nan

            if "u10" in pdf and "v10" in pdf:
                u10 = pdf["u10"].to_numpy(dtype=float)
                v10 = pdf["v10"].to_numpy(dtype=float)
                wind_speed = np.sqrt(u10**2 + v10**2)
                wind_dir = (np.degrees(np.arctan2(-u10, -v10)) + 360.0) % 360.0
            else:
                wind_speed = np.nan
                wind_dir = np.nan

            precip_mm = pdf["tp"].to_numpy(dtype=float) * 1000.0 if "tp" in pdf else np.nan
            cloud = pdf["tcc"].to_numpy(dtype=float) if "tcc" in pdf else np.nan
            blh = pdf["blh"].to_numpy(dtype=float) if "blh" in pdf else np.nan
            ssrd = pdf["ssrd"].to_numpy(dtype=float) / 3600.0 if "ssrd" in pdf else np.nan

            out = pd.DataFrame(
                {
                    "station_id": int(st["Station_ID"]),
                    "station_name": str(st["Station_Name"]),
                    "observed_at": wib_ts,
                    "temperature": np.round(temp_c, 2),
                    "dew_point": np.round(dew_c, 2),
                    "humidity": np.round(rh, 2),
                    "wind_speed": np.round(wind_speed, 2),
                    "wind_direction": np.round(wind_dir, 1),
                    "pressure": np.round(pressure_hpa, 2),
                    "precipitation": np.round(precip_mm, 3),
                    "cloud_cover": np.round(cloud, 3),
                    "boundary_layer_height": np.round(blh, 1),
                    "solar_radiation": np.round(ssrd, 2),
                }
            )
            records.append(out)
    finally:
        for d in opened_list:
            try:
                d.close()
            except Exception:
                pass
        if tmp_dir is not None:
            tmp_dir.cleanup()

    return pd.concat(records, ignore_index=True).sort_values(["station_id", "observed_at"])


def download_era5_from_cds(year: str, month: str, days: list[str] | None = None) -> Path:
    """Download ERA5 single-level NetCDF from Copernicus CDS API into data/sources/era5/."""
    import cdsapi

    ensure_cdsapirc()
    nc_out = make_source_path("era5", ext="nc")
    client = cdsapi.Client()
    client.retrieve(
        "reanalysis-era5-single-levels",
        {
            "product_type": ["reanalysis"],
            "variable": ERA5_VARIABLES,
            "year": [str(year)],
            "month": [f"{int(month):02d}"],
            "day": days or [f"{d:02d}" for d in range(1, 32)],
            "time": [f"{h:02d}:00" for h in range(24)],
            "data_format": "netcdf",
            "download_format": "unarchived",
            "area": JAKARTA_BBOX,
        },
        str(nc_out),
    )
    return nc_out


def generate_dummy_era5(stations_df: pd.DataFrame, hours: int = 24) -> pd.DataFrame:
    """Generate realistic Jakarta diurnal hourly meteorological data for testing."""
    rng = np.random.default_rng(42)
    timestamps = generate_hourly_window(hours=hours)
    rows = []
    for _, st in stations_df.iterrows():
        st_offset = (int(st["Station_ID"]) - 3) * 0.25
        for ts in timestamps:
            h = ts.hour
            diurnal = math.sin((h - 8) * math.pi / 12.0)
            temp_c = 28.5 + 3.2 * diurnal + st_offset + rng.normal(0, 0.35)
            dew_c = 23.2 + 0.6 * diurnal + rng.normal(0, 0.25)
            rh = float(_relative_humidity_pct(np.array([temp_c]), np.array([dew_c]))[0])
            wind_speed = max(0.4, 2.6 + 1.1 * diurnal + rng.normal(0, 0.4))
            wind_dir = float((120 + 25 * diurnal + rng.normal(0, 15)) % 360)
            pressure = 1010.5 - 1.2 * diurnal + rng.normal(0, 0.4)
            precip = max(0.0, rng.exponential(0.3)) if h in (15, 16, 17, 18) and rng.random() < 0.35 else 0.0
            cloud = float(np.clip(0.45 + 0.2 * rng.normal(), 0.05, 1.0))
            blh = max(180.0, 650.0 + 480.0 * max(0.0, diurnal) + rng.normal(0, 45.0))
            solar = max(0.0, 720.0 * max(0.0, math.sin((h - 6) * math.pi / 12.0)) * (1 - 0.35 * cloud)) if 6 <= h <= 18 else 0.0
            rows.append(
                {
                    "station_id": int(st["Station_ID"]),
                    "station_name": str(st["Station_Name"]),
                    "observed_at": ts,
                    "temperature": round(temp_c, 2),
                    "dew_point": round(dew_c, 2),
                    "humidity": round(rh, 2),
                    "wind_speed": round(wind_speed, 2),
                    "wind_direction": round(wind_dir, 1),
                    "pressure": round(pressure, 2),
                    "precipitation": round(precip, 3),
                    "cloud_cover": round(cloud, 3),
                    "boundary_layer_height": round(blh, 1),
                    "solar_radiation": round(solar, 2),
                }
            )
    return pd.DataFrame(rows)


def run(
    mode: str | None = None,
    hours: int = 24,
    nc_path: str | None = None,
    year: str | None = None,
    month: str | None = None,
    days: list[str] | None = None,
) -> Path:
    effective_mode = get_mode(mode)
    stations_df = load_stations()

    if nc_path:
        df = extract_era5_netcdf(Path(nc_path), stations_df)
    elif effective_mode == "live":
        # Default to a known completed ERA5 date if not specified (ERA5 has ~5-day latency)
        ref_dt = now_wib()
        dl_year = year or "2025"
        dl_month = month or "01"
        dl_days = [f"{int(d):02d}" for d in days] if days else ["15"]
        downloaded_nc = download_era5_from_cds(year=dl_year, month=dl_month, days=dl_days)
        df = extract_era5_netcdf(downloaded_nc, stations_df)
    else:
        df = generate_dummy_era5(stations_df, hours=hours)

    out_path = make_source_path("era5", ext="csv")
    df.to_csv(out_path, index=False)
    print(f"[ERA5:{effective_mode}] Saved {len(df)} rows -> {out_path}")
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch ERA5 meteorology for Jakarta AQMS stations")
    parser.add_argument("--mode", choices=["dummy", "live"], default=None)
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--nc-path", type=str, default=None, help="Existing local ERA5 .nc file to interpolate")
    parser.add_argument("--year", type=str, default=None)
    parser.add_argument("--month", type=str, default=None)
    parser.add_argument("--day", type=str, default=None, help="Single day or comma-separated days (e.g. 15 or 15,16)")
    args = parser.parse_args()
    day_list = [d.strip() for d in args.day.split(",") if d.strip()] if args.day else None
    run(mode=args.mode, hours=args.hours, nc_path=args.nc_path, year=args.year, month=args.month, days=day_list)
