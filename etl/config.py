"""Shared configuration and helpers for the JAK-AIR AI ETL pipeline."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SOURCES_DIR = DATA_DIR / "sources"
PROCESSED_DIR = DATA_DIR / "processed"
STATIONS_CSV = DATA_DIR / "stations.csv"

WIB = timezone(timedelta(hours=7))

SOURCE_DIRS = {
    "era5": SOURCES_DIR / "era5",
    "tomtom": SOURCES_DIR / "tomtom",
    "aqms": SOURCES_DIR / "aqms",
    "dishub": SOURCES_DIR / "dishub",
    "processed": PROCESSED_DIR,
}

SOURCE_PREFIX = {
    "era5": "ERA5Data",
    "tomtom": "TomTomData",
    "aqms": "AQMSData",
    "dishub": "DishubData",
    "processed": "MergedAQIData",
}

# Jakarta bounding box [North, West, South, East] covering all 5 AQMS stations
JAKARTA_BBOX = [-6.05, 106.65, -6.45, 107.00]


def load_env(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env into os.environ without overwriting existing vars."""
    path = env_path or (BASE_DIR / ".env")
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


load_env()


def get_mode(override: str | None = None) -> str:
    mode = (override or os.environ.get("DATA_SOURCE_MODE", "dummy")).strip().lower()
    if mode not in ("dummy", "live"):
        raise ValueError(f"Unsupported DATA_SOURCE_MODE '{mode}'. Expected 'dummy' or 'live'.")
    return mode


def get_database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg2://jakair:jakair_secret@localhost:5432/jakair_db",
    )


def now_wib() -> datetime:
    return datetime.now(WIB)


def make_source_path(source_key: str, ext: str = "csv", ts: datetime | None = None) -> Path:
    """
    Build standardized snapshot path:
        data/sources/<source_key>/<SourceName>Data_yyyymmdd_HH24miSS.<ext>
    """
    if source_key not in SOURCE_DIRS:
        raise ValueError(f"Unknown source_key: {source_key}")
    folder = SOURCE_DIRS[source_key]
    folder.mkdir(parents=True, exist_ok=True)
    stamp = (ts or now_wib()).strftime("%Y%m%d_%H%M%S")
    prefix = SOURCE_PREFIX[source_key]
    return folder / f"{prefix}_{stamp}.{ext.lstrip('.')}"


def latest_source_file(source_key: str, ext: str = "csv") -> Path | None:
    folder = SOURCE_DIRS[source_key]
    if not folder.exists():
        return None
    prefix = SOURCE_PREFIX[source_key]
    matches = sorted(folder.glob(f"{prefix}_*.{ext.lstrip('.')}"))
    return matches[-1] if matches else None


def load_stations() -> pd.DataFrame:
    df = pd.read_csv(STATIONS_CSV)
    df["Station_ID"] = df["Station_ID"].astype(int)
    return df


def generate_hourly_window(hours: int = 24, end_wib: datetime | None = None) -> list[datetime]:
    """Return `hours` aligned WIB hourly timestamps ending at the current floored hour (tz-naive)."""
    anchor = (end_wib or now_wib()).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    return [anchor - timedelta(hours=i) for i in reversed(range(hours))]
