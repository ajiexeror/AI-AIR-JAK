# JAK-AIR AI — Project Architecture, Data Storage & API Route Schema

## 1. Struktur Direktori Project

```text
AI-AIR-JAK/
├── api/                                # REST API Gateway & ETL Orchestrator (FastAPI)
│   ├── __init__.py
│   └── main.py                         # Route endpoints (/api/v1/ingest/*, /api/v1/etl/*, /api/v1/observations)
├── etl/                                # Modular ETL Pipeline (Dummy & Live API ready)
│   ├── __init__.py
│   ├── config.py                       # Shared settings, .env loader, naming format helper
│   ├── fetch_era5.py                   # Copernicus CDS API + xarray NetCDF interpolation (UTC -> WIB)
│   ├── fetch_tomtom.py                 # TomTom Traffic Flow API per koordinat AQMS
│   ├── ingest_aqms_dishub.py           # DLH/KLHK AQMS (6 polutan) + Dishub DKI (vehicle_number)
│   └── merge_to_postgres.py            # Spatial-temporal merge, lag features, upsert ke PostgreSQL
├── data/
│   ├── stations.csv                    # Master 5 stasiun AQMS Jakarta (spatial anchor)
│   ├── AQI_Jakarta_2024_operational.csv
│   ├── sources/                        # Raw/staging per sumber (Format: SourceNameData_yyyymmdd_HH24miSS)
│   │   ├── era5/                       # ERA5Data_yyyymmdd_HH24miSS.csv (& .nc)
│   │   ├── tomtom/                     # TomTomData_yyyymmdd_HH24miSS.csv
│   │   ├── aqms/                       # AQMSData_yyyymmdd_HH24miSS.csv
│   │   └── dishub/                     # DishubData_yyyymmdd_HH24miSS.csv
│   └── processed/                      # MergedAQIData_yyyymmdd_HH24miSS.csv
├── db/
│   ├── init/01_schema.sql              # PostgreSQL schema (5 tahapan Research Methodology)
│   └── seed_db.py                      # Seeder awal dataset operasional & evaluasi
├── model/
│   └── best_model_Transformer.weights.h5
├── src/
│   ├── data_service.py                 # Data loader (PostgreSQL + CSV fallback)
│   └── transformer_numpy.py            # Pure-NumPy Transformer inference engine
├── research_reference/
│   ├── Transformer_AQI_Jakarta_2024_L.ipynb
│   ├── Transformer_AQI_Jakarta_2024_Local.ipynb
│   └── Transformer_AQI_Jakarta_2025_L.ipynb
├── scripts/
│   └── test_model_and_notebook.py
├── app.py                              # Streamlit Dashboard (Air Aware UI)
├── Dockerfile
├── docker-compose.yml                  # Services: db (Postgres 16), api (FastAPI :8000), app (Streamlit :8501)
├── Makefile
├── .env / .env.example
└── docs/
```

---

## 2. Konvensi Penyimpanan File per Sumber Data

Setiap kali proses ingestion berjalan (baik mode `dummy` maupun `live`), hasilnya disimpan sebagai snapshot file di folder masing-masing dengan format baku:

**`SourceNameData_yyyymmdd_HH24miSS.<ext>`** (zona waktu WIB / `Asia/Jakarta`)

| Sumber Data | Folder Penyimpanan | Contoh Nama File |
|---|---|---|
| **ERA5 (Copernicus CDS)** | `data/sources/era5/` | `ERA5Data_20261214_104500.csv` & `ERA5Data_20261214_104500.nc` |
| **TomTom Traffic** | `data/sources/tomtom/` | `TomTomData_20261214_104500.csv` |
| **AQMS (DLH DKI / KLHK)** | `data/sources/aqms/` | `AQMSData_20261214_104500.csv` |
| **Dishub DKI** | `data/sources/dishub/` | `DishubData_20261214_104500.csv` |
| **Merged Output** | `data/processed/` | `MergedAQIData_20261214_104500.csv` |

---

## 3. Arsitektur Alur Data (ETL + API + Dashboard)

```mermaid
flowchart LR
    subgraph Sources["4 Data Sources (Dummy / Live API)"]
        S1["Copernicus ERA5 (CDS API / .nc)"]
        S2["TomTom Traffic Flow API"]
        S3["DLH DKI / KLHK AQMS API"]
        S4["Dishub DKI ATCS / Traffic API"]
    end

    subgraph ETL["etl/ Pipeline Modules"]
        E1["fetch_era5.py (xarray + UTC->WIB)"]
        E2["fetch_tomtom.py"]
        E3["ingest_aqms_dishub.py"]
        E4["merge_to_postgres.py (Join + Lag + Upsert)"]
    end

    subgraph Storage["Staging Files (SourceNameData_yyyymmdd_HH24miSS)"]
        F1["data/sources/era5/"]
        F2["data/sources/tomtom/"]
        F3["data/sources/aqms/"]
        F4["data/sources/dishub/"]
        FP["data/processed/"]
    end

    S1 --> E1 --> F1
    S2 --> E2 --> F2
    S3 --> E3 --> F3
    S4 --> E3 --> F4

    F1 --> E4
    F2 --> E4
    F3 --> E4
    F4 --> E4
    E4 --> FP
    E4 -->|"UPSERT"| PG["PostgreSQL 16 (hourly_observations)"]

    API["FastAPI Service (:8000)"] <--> ETL
    API <--> PG
    PG --> UI["Streamlit Dashboard (:8501)"]
```

---

## 4. Skema Endpoint API (FastAPI — Port `8000`)

Swagger UI interaktif tersedia di: `http://localhost:8000/docs`

| Method | Route | Deskripsi | Query / Body Params |
|---|---|---|---|
| `GET` | `/health` | Healthcheck service API & status koneksi DB | — |
| `POST` | `/api/v1/ingest/era5` | Tarik & interpolasi meteorologi ERA5 ke 5 stasiun AQMS | `mode` (`dummy`\|`live`), `hours` (`24`), `nc_path` (opsional) |
| `POST` | `/api/v1/ingest/tomtom` | Tarik speed & congestion level TomTom per koordinat AQMS | `mode` (`dummy`\|`live`), `hours` (`24`) |
| `POST` | `/api/v1/ingest/aqms` | Ingest 6 polutan dari DLH/KLHK AQMS | `mode` (`dummy`\|`live`), `hours` (`24`), `csv_path` (opsional) |
| `POST` | `/api/v1/ingest/dishub` | Ingest volume kendaraan (`vehicle_number`) dari Dishub DKI | `mode` (`dummy`\|`live`), `hours` (`24`), `csv_path` (opsional) |
| `POST` | `/api/v1/etl/merge` | Gabungkan file terbaru dari 4 sumber, hitung lag-1, dan *upsert* ke PostgreSQL | `upsert_db` (`true`\|`false`) |
| `POST` | `/api/v1/etl/run-all` | Jalankan seluruh pipeline (4 ingestor + merge & upsert DB) | `mode` (`dummy`\|`live`), `hours` (`24`), `upsert_db` (`true`) |
| `GET` | `/api/v1/stations` | Daftar metadata 5 stasiun AQMS Jakarta | — |
| `GET` | `/api/v1/observations` | Ambil data observasi gabungan terbaru dari PostgreSQL | `station_name` (opsional), `limit` (`50`) |
| `GET` | `/api/v1/sources/files` | Lihat daftar snapshot file di `data/sources/*` & `data/processed/` | `source` (opsional: `era5`, `tomtom`, `aqms`, `dishub`, `processed`) |

### Perpindahan Mode `dummy` → `live`
Cukup ubah environment variable di `.env`:
```env
DATA_SOURCE_MODE=live
TOMTOM_API_KEY=...
AQMS_API_URL=https://...
DISHUB_API_URL=https://...
CDS_API_URL=https://cds.climate.copernicus.eu/api
CDS_API_KEY=...
```
Tanpa perlu mengubah struktur database maupun route API.
