"""
JAK-AIR AI — FastAPI Data Ingestion & Observation API Gateway.

Swagger docs: http://localhost:8000/docs
"""

from __future__ import annotations

import os
from typing import Literal, Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from etl import fetch_era5, fetch_tomtom, ingest_aqms_dishub, merge_to_postgres
from etl.config import SOURCE_DIRS, get_database_url, get_mode, load_stations

app = FastAPI(
    title="AI AIR-JAK SaaS Data & ETL API",
    version="1.1.0",
    description="Multi-tenant REST API Gateway untuk ingestion 4 sumber data (ERA5, TomTom, AQMS DLH/KLHK, Dishub DKI), sinkronisasi PostgreSQL, dan observasi kualitas udara Jakarta.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> None:
    """Enforce X-API-Key header on write/ETL endpoints when SAAS_API_KEY is configured in .env."""
    expected = os.environ.get("SAAS_API_KEY", "").strip()
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header")


class IngestRequest(BaseModel):
    mode: Optional[Literal["dummy", "live"]] = Field(
        default=None,
        description="Override DATA_SOURCE_MODE ('dummy' atau 'live'). Default mengikuti .env.",
    )
    hours: int = Field(default=24, ge=1, le=720, description="Jumlah jam untuk mode dummy.")
    file_path: Optional[str] = Field(
        default=None,
        description="Opsional: path lokal .nc (ERA5) atau .csv (AQMS/Dishub).",
    )
    year: Optional[str] = Field(default=None, description="Opsional (ERA5 live): tahun, misal '2025'.")
    month: Optional[str] = Field(default=None, description="Opsional (ERA5 live): bulan, misal '01'.")
    days: Optional[list[str]] = Field(default=None, description="Opsional (ERA5 live): daftar tanggal, misal ['15'].")
    date: Optional[str] = Field(
        default=None,
        description="Opsional (Dishub LIDAR live): tanggal tunggal YYYY-MM-DD (WIB), misal '2026-12-21'.",
    )


class MergeRequest(BaseModel):
    upsert_db: bool = Field(default=True, description="Upsert hasil gabungan ke PostgreSQL.")


class RunAllRequest(BaseModel):
    mode: Optional[Literal["dummy", "live"]] = None
    hours: int = Field(default=24, ge=1, le=720)
    upsert_db: bool = True


@app.get("/", tags=["System"])
def root():
    return {
        "service": "AI AIR-JAK Data & ETL API",
        "version": "1.0.0",
        "status": "running",
        "data_source_mode": get_mode(),
        "docs": "/docs",
        "health": "/health",
        "endpoints": [
            "GET  /health",
            "GET  /api/v1/stations",
            "GET  /api/v1/observations",
            "GET  /api/v1/sources/files",
            "POST /api/v1/ingest/era5",
            "POST /api/v1/ingest/tomtom",
            "POST /api/v1/ingest/aqms",
            "POST /api/v1/ingest/dishub",
            "POST /api/v1/etl/merge",
            "POST /api/v1/etl/run-all",
        ],
    }


@app.get("/health", tags=["System"])
def health():
    db_ok = False
    try:
        engine = create_engine(get_database_url())
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok",
        "data_source_mode": get_mode(),
        "database_connected": db_ok,
    }


@app.get("/api/v1/tenants", tags=["SaaS"])
def list_tenants():
    return {
        "tenants": [
            {"tenant_id": "pemprov-dki", "name": "Executive Pemprov DKI", "plan": "Enterprise Gov", "default_guideline": "ISPU (KLHK)"},
            {"tenant_id": "dlh-dki", "name": "DLH DKI Jakarta", "plan": "Municipal Ops", "default_guideline": "ISPU (KLHK)"},
            {"tenant_id": "dishub-dki", "name": "Dishub DKI Jakarta", "plan": "Mobility Ops", "default_guideline": "ISPU (KLHK)"},
            {"tenant_id": "research-lab", "name": "Research & Validation Lab", "plan": "Research Pro", "default_guideline": "WHO"},
        ]
    }


@app.post("/api/v1/ingest/era5", tags=["Ingestion"], dependencies=[Depends(require_api_key)])
def ingest_era5(req: IngestRequest = IngestRequest()):
    try:
        out_path = fetch_era5.run(
            mode=req.mode,
            hours=req.hours,
            nc_path=req.file_path,
            year=req.year,
            month=req.month,
            days=req.days,
        )
        return {"source": "era5", "mode": get_mode(req.mode), "file": str(out_path)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/v1/ingest/tomtom", tags=["Ingestion"], dependencies=[Depends(require_api_key)])
def ingest_tomtom(req: IngestRequest = IngestRequest()):
    try:
        out_path = fetch_tomtom.run(mode=req.mode, hours=req.hours)
        return {"source": "tomtom", "mode": get_mode(req.mode), "file": str(out_path)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/v1/ingest/aqms", tags=["Ingestion"], dependencies=[Depends(require_api_key)])
def ingest_aqms(req: IngestRequest = IngestRequest()):
    try:
        out_path = ingest_aqms_dishub.run_aqms(mode=req.mode, hours=req.hours, csv_path=req.file_path)
        return {"source": "aqms", "mode": get_mode(req.mode), "file": str(out_path)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/v1/ingest/dishub", tags=["Ingestion"], dependencies=[Depends(require_api_key)])
def ingest_dishub(req: IngestRequest = IngestRequest()):
    try:
        out_path = ingest_aqms_dishub.run_dishub(
            mode=req.mode,
            hours=req.hours,
            csv_path=req.file_path,
            date_str=req.date,
        )
        return {"source": "dishub", "mode": get_mode(req.mode), "date": req.date, "file": str(out_path)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/v1/etl/merge", tags=["ETL Pipeline"], dependencies=[Depends(require_api_key)])
def etl_merge(req: MergeRequest = MergeRequest()):
    try:
        return merge_to_postgres.run(upsert_db=req.upsert_db)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/v1/etl/run-all", tags=["ETL Pipeline"], dependencies=[Depends(require_api_key)])
def etl_run_all(req: RunAllRequest = RunAllRequest()):
    try:
        era5_file = fetch_era5.run(mode=req.mode, hours=req.hours)
        tomtom_file = fetch_tomtom.run(mode=req.mode, hours=req.hours)
        aqms_dishub = ingest_aqms_dishub.run(mode=req.mode, hours=req.hours)
        merge_res = merge_to_postgres.run(upsert_db=req.upsert_db)
        return {
            "mode": get_mode(req.mode),
            "files": {
                "era5": str(era5_file),
                "tomtom": str(tomtom_file),
                "aqms": str(aqms_dishub["aqms"]),
                "dishub": str(aqms_dishub["dishub"]),
            },
            "merge": merge_res,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/v1/stations", tags=["Query"])
def get_stations():
    df = load_stations()
    return {"count": len(df), "stations": df.to_dict(orient="records")}


@app.get("/api/v1/observations", tags=["Query"])
def get_observations(
    station_name: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=1000),
):
    try:
        engine = create_engine(get_database_url())
        if station_name:
            query = text(
                """
                SELECT station_id, station_name, observed_at, speed, congestion_level, vehicle_number,
                       temperature, humidity, wind_speed, pressure, pm10, pm2_5, so2, co, o3, no2
                FROM hourly_observations
                WHERE station_name = :station_name
                ORDER BY observed_at DESC
                LIMIT :limit
                """
            )
            params = {"station_name": station_name, "limit": limit}
        else:
            query = text(
                """
                SELECT station_id, station_name, observed_at, speed, congestion_level, vehicle_number,
                       temperature, humidity, wind_speed, pressure, pm10, pm2_5, so2, co, o3, no2
                FROM hourly_observations
                ORDER BY observed_at DESC
                LIMIT :limit
                """
            )
            params = {"limit": limit}

        with engine.connect() as conn:
            rows = [dict(r._mapping) for r in conn.execute(query, params).fetchall()]
        return {"count": len(rows), "observations": rows}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/v1/sources/files", tags=["Storage"])
def list_source_files(source: Optional[Literal["era5", "tomtom", "aqms", "dishub", "processed"]] = None):
    keys = [source] if source else list(SOURCE_DIRS.keys())
    result = {}
    for k in keys:
        folder = SOURCE_DIRS[k]
        files = sorted(p.name for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")) if folder.exists() else []
        result[k] = files
    return {"sources": result}
