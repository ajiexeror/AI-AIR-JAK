# AI AIR-JAK — Dokumen Arsitektur Project (Lengkap dengan Diagram)

**AI AIR-JAK** (*Explainable Traffic-Informed Urban Air Quality Forecasting & Decision Support System for Jakarta*) adalah sistem analitik, pemetaan spasial, dan prakiraan kualitas udara perkotaan Jakarta (6 polutan: `PM10`, `PM2.5`, `SO2`, `CO`, `O3`, `NO2`) yang mengintegrasikan data **AQMS (DLH DKI/KLHK)**, **Traffic (TomTom & Dishub DKI)**, dan **Meteorologi (ERA5 Copernicus CDS)** dengan model **Transformer**, **Explainable AI (SHAP)**, dan **Causal Lag Analysis (PCMCI)**.

---

## 1. Arsitektur Sistem & Deployment (End-to-End)

Sistem dirancang secara modular sehingga dapat dijalankan dalam **2 mode deployment**:
1. **Mode Full Stack (Docker Compose):** Menjalankan 3 container terintegrasi (`jakair_postgres`, `jakair_api`, `jakair_app`) dengan backend PostgreSQL 16 dan FastAPI ETL Gateway.
2. **Mode Ringan / Presentasi (Streamlit Community Cloud / Local CSV):** Cukup menjalankan `app.py` dengan `DATA_BACKEND=csv` (tanpa dependensi database atau TensorFlow saat runtime).

```mermaid
flowchart TB
    subgraph Users["Stakeholders & Clients"]
        U1["Executive / DLH DKI / Dishub DKI<br/>Web Browser"]
        U2["Data Engineer / Scheduler<br/>REST Client / Swagger UI"]
    end

    subgraph Presentation["Presentation & API Layer"]
        APP["Streamlit Web Dashboard<br/>app.py (:8501)<br/>6 Modul Interaktif"]
        API["FastAPI Data & ETL Gateway<br/>api/main.py (:8000)<br/>Swagger /api/v1/*"]
    end

    subgraph Core["Core AI, Spatial & Analytics Layer (src/)"]
        DS["data_service.py<br/>Switch DATA_BACKEND: csv | postgres"]
        TF["transformer_numpy.py<br/>Pure-NumPy Transformer Engine<br/>(22 Fitur -> 6 Polutan)"]
        FC["forecast_service.py<br/>Recursive 1-6h Forecast<br/>Skenario Traffic & Early Warning"]
        TR["traffic_corridors.py<br/>20 Koridor Jalan 2 km<br/>Pola Diurnal 24 Jam"]
        SP["spatial_analysis.py<br/>3-Tier GeoJSON Dispersion Polygons<br/>IDW + Gaussian Traffic Plume"]
    end

    subgraph ETL["Modular ETL Layer (etl/)"]
        E1["fetch_era5.py (xarray UTC->WIB)"]
        E2["fetch_tomtom.py (Flow API)"]
        E3["ingest_aqms_dishub.py (DLH & Dishub)"]
        E4["merge_to_postgres.py (Join + Lag + Upsert)"]
    end

    subgraph Storage["Storage & Artifacts Layer"]
        PG[("PostgreSQL 16<br/>jakair_db (9 Tabel)")]
        CSV[("Operational CSV & Staging<br/>data/sources/* & data/processed/*")]
        MOD[("Trained Weights<br/>model/best_model_Transformer.weights.h5")]
    end

    U1 --> APP
    U2 --> API
    APP --> DS
    APP --> TF
    APP --> FC
    APP --> TR
    APP --> SP
    FC --> TF
    SP --> TR
    TF --> MOD
    DS -->|"DATA_BACKEND=postgres"| PG
    DS -->|"DATA_BACKEND=csv"| CSV
    API --> E1 & E2 & E3 & E4
    API --> PG
    E1 & E2 & E3 --> CSV
    CSV --> E4
    E4 --> PG
```

---

## 2. Arsitektur Data Pipeline & Spatial-Temporal Fusion (`etl/`)

Seluruh 4 sumber data eksternal mendukung toggle **`DATA_SOURCE_MODE=dummy | live`** melalui `.env`, dengan penyimpanan snapshot standar per sumber menggunakan pola nama **`SourceNameData_yyyymmdd_HH24miSS.<ext>`** (WIB / `UTC+7`).

```mermaid
flowchart LR
    subgraph Ext["4 Sumber Data Eksternal (Dummy / Live API)"]
        S1["Copernicus CDS API<br/>ERA5 Meteorology (.nc)"]
        S2["TomTom Traffic API<br/>Speed & Congestion"]
        S3["DLH DKI / KLHK<br/>AQMS 6 Polutan"]
        S4["Dishub DKI<br/>ATCS / Vehicle Count"]
    end

    subgraph Ingest["Stage 1: Ingestion & Standardization"]
        M1["etl/fetch_era5.py<br/>xarray bilinear interp<br/>K->C, Pa->hPa, UTC->WIB"]
        M2["etl/fetch_tomtom.py<br/>Query per lat/lon AQMS"]
        M3["etl/ingest_aqms_dishub.py<br/>API / CSV Drop-in"]
    end

    subgraph Staging["Stage 2: Source Staging Folders"]
        F1["data/sources/era5/<br/>ERA5Data_yyyymmdd_HH24miSS.csv"]
        F2["data/sources/tomtom/<br/>TomTomData_yyyymmdd_HH24miSS.csv"]
        F3["data/sources/aqms/<br/>AQMSData_yyyymmdd_HH24miSS.csv"]
        F4["data/sources/dishub/<br/>DishubData_yyyymmdd_HH24miSS.csv"]
    end

    subgraph Fusion["Stage 3: Merge, Lag Engineering & Upsert"]
        M4["etl/merge_to_postgres.py<br/>Anchor: stations.csv (5 AQMS)<br/>Key: (station_id, observed_at)<br/>Build Temporal + 13 Lag-1 Features"]
        FP["data/processed/<br/>MergedAQIData_yyyymmdd_HH24miSS.csv"]
        DB[("PostgreSQL 16<br/>hourly_observations<br/>ON CONFLICT DO UPDATE")]
    end

    S1 --> M1 --> F1
    S2 --> M2 --> F2
    S3 --> M3 --> F3
    S4 --> M3 --> F4
    F1 & F2 & F3 & F4 --> M4
    M4 --> FP
    M4 --> DB
```

---

## 3. Arsitektur Database PostgreSQL (Entity-Relationship Diagram)

Skema database di [db/init/01_schema.sql](file:///Users/ajiex.eror/Downloads/project/workspace/AI-AIR-JAK/db/init/01_schema.sql) terdiri dari **9 tabel** yang dipetakan langsung ke 5 tahapan *Research Methodology | Transformer* (`01 Data Collection` → `02 Data Preprocessing` → `03 Model Development` → `04 Model Evaluation` → `05 Model Interpretation`).

```mermaid
erDiagram
    aqms_stations ||--o{ hourly_observations : "records"
    aqms_stations ||--o{ model_predictions : "receives"
    aqms_stations ||--o{ model_evaluation_metrics : "evaluated_at"
    preprocessing_runs ||--o{ model_registry : "configures"
    model_registry ||--o{ model_predictions : "generates"
    model_registry ||--o{ model_evaluation_splits : "scored_on"
    model_registry ||--o{ model_evaluation_metrics : "evaluated_in"
    model_registry ||--o{ shap_feature_importance : "explained_by"

    aqms_stations {
        int station_id PK
        varchar station_name UK
        double latitude
        double longitude
        double x_km
        double y_km
        varchar land_use_context
    }

    hourly_observations {
        int id PK
        int station_id FK
        varchar station_name
        timestamp observed_at
        double speed
        double congestion_level
        int vehicle_number
        double temperature
        double humidity
        double wind_speed
        double pressure
        double pm10
        double pm2_5
        double so2
        double co
        double o3
        double no2
    }

    preprocessing_runs {
        int run_id PK
        varchar dataset_name
        int sequence_length
        int feature_count
        varchar normalization_method
        double train_ratio
    }

    model_registry {
        int model_id PK
        varchar model_name UK
        varchar architecture_type
        varchar input_shape
        varchar weights_path
        int preprocessing_run_id FK
    }

    model_predictions {
        int prediction_id PK
        int model_id FK
        int station_id FK
        timestamp observed_at
        varchar scenario_type
        double pm10_pred
        double pm2_5_pred
        double no2_pred
    }

    model_evaluation_splits {
        int id PK
        int model_id FK
        varchar split_name
        double rmse
        double mae
        double r2_flattened
    }

    model_evaluation_metrics {
        int id PK
        int model_id FK
        varchar pollutant
        int station_id FK
        double rmse
        double mae
        double r2
    }

    shap_feature_importance {
        int id PK
        int model_id FK
        varchar pollutant
        varchar feature_name
        double mean_abs_shap
    }

    pcmci_causal_summary {
        int id PK
        varchar target_pollutant
        varchar source_feature
        int lag_h
        int stations_significant
        double mean_strength
        double mean_p_value
    }
```

---

## 4. Arsitektur Engine AI, Forecasting 1–6 Jam & Analisis Spasial

```mermaid
flowchart LR
    IN["Input Observasi Stasiun (t0)<br/>5 Meteorologi + 4 Spasial/Temporal<br/>+ 6 Polutan Lag-1 + 5 Meteo Lag-1 + 2 Traffic Lag-1"] --> ENG["TransformerNumpyEngine<br/>MHA (2 Head) -> LayerNorm -> FFN -> Dense(16) -> Dense(6)"]
    ENG --> Y0["Estimasi 6 Polutan (t0)<br/>PM10, PM2.5, SO2, CO, O3, NO2"]

    IN --> FC["forecast_service.py<br/>Diurnal Anomaly-Persistence<br/>+ Traffic Perturbation (Δ Speed, Δ Cong)"]
    FC -->|"Loop Rekursif h = 1..6"| ENG
    ENG -->|"Feed y_hat(t+h-1) sbg lag_1"| FC
    FC --> OUT1["Forecast 1-6 Jam + Uncertainty Band<br/>+ Delta Traffic + Early Warning (DLH/Dishub)"]

    IN --> SP["spatial_analysis.py + traffic_corridors.py<br/>20 Koridor Jalan (<=2 km)<br/>IDW + Gaussian Corridor Plume"]
    SP --> OUT2["3-Tier Organic GeoJSON Polygons<br/>(Kuning/Oranye/Merah) + GIS Contour Heatmap"]
```

---

## 5. Alur Interaksi Layanan (Sequence Diagram)

```mermaid
sequenceDiagram
    actor User as Pengguna (DLH / Dishub)
    participant UI as Streamlit App (:8501)
    participant Core as Core Engines (src/)
    participant API as FastAPI Gateway (:8000)
    participant ETL as ETL Pipeline (etl/)
    participant DB as PostgreSQL / CSV

    Note over API,DB: Alur Ingestion Data Periodik (Dummy / Live API)
    API->>ETL: POST /api/v1/etl/run-all
    ETL->>ETL: Fetch ERA5, TomTom, AQMS, Dishub
    ETL->>DB: Simpan Snapshot CSV & Upsert hourly_observations
    DB-->>API: Rows upserted summary

    Note over User,DB: Alur Interaksi Dashboard & AI Forecast
    User->>UI: Buka Dashboard / Spatial / AI Forecast (1-6h)
    UI->>Core: load_data() (DATA_BACKEND = csv | postgres)
    Core->>DB: Query observasi & metadata 5 stasiun AQMS
    DB-->>Core: DataFrame multivariat per jam
    UI->>Core: build_traffic_dispersion_polygons() & forecast_traffic_air_1_to_6h()
    Core-->>UI: GeoJSON 3-tier zones, Forecast 1-6h, Early Warning, SHAP/PCMCI
    UI-->>User: Render Peta Interaktif, Grafik 6 Polutan, & Rekomendasi Aksi
```

---

## 6. Struktur Direktori Project

```text
AI-AIR-JAK/
├── app.py                                      # Aplikasi utama Streamlit (6 modul dashboard)
├── .streamlit/config.toml                      # Tema terang Air Aware (#163d47 / #f4f7f9)
├── api/
│   └── main.py                                 # FastAPI Gateway (:8000) — route ingest, ETL & query
├── etl/
│   ├── config.py                               # Loader .env, mode dummy|live, penamaan file WIB
│   ├── fetch_era5.py                           # CDS API + xarray interpolasi NetCDF (UTC -> WIB)
│   ├── fetch_tomtom.py                         # TomTom Traffic Flow API per titik AQMS
│   ├── ingest_aqms_dishub.py                   # Ingest DLH/KLHK AQMS & Dishub DKI
│   └── merge_to_postgres.py                    # Join spasio-temporal, lag-1 & PostgreSQL upsert
├── src/
│   ├── data_service.py                         # Abstraction layer CSV / PostgreSQL (DATA_BACKEND)
│   ├── transformer_numpy.py                    # Pure-NumPy Transformer forward-pass (.h5)
│   ├── traffic_corridors.py                    # 20 koridor jalan 2 km & profil diurnal 24 jam
│   ├── spatial_analysis.py                     # 3-tier GeoJSON polygons + IDW/Gaussian GIS heatmap
│   └── forecast_service.py                     # Engine recursive forecast 1-6 jam & Early Warning
├── db/
│   ├── init/01_schema.sql                      # DDL PostgreSQL 16 (9 tabel)
│   └── seed_db.py                              # Seeder idempoten dari data/*.csv ke PostgreSQL
├── data/
│   ├── stations.csv                            # Master koordinat 5 stasiun AQMS Jakarta
│   ├── AQI_Jakarta_2024_operational.csv        # Dataset operasional Jakarta 2024 (9.754 baris)
│   ├── shap_importance_*.csv                   # Output SHAP global 6 polutan
│   ├── PCMCI_AQI_Jakarta_2024_Global_Summary.csv
│   ├── runtime_test_metrics_per_pollutant.csv
│   ├── sources/{era5,tomtom,aqms,dishub}/      # Snapshot: SourceNameData_yyyymmdd_HH24miSS.csv
│   └── processed/                              # Output: MergedAQIData_yyyymmdd_HH24miSS.csv
├── model/
│   └── best_model_Transformer.weights.h5       # Bobot Transformer terlatih (129 KB)
├── research_reference/
│   ├── Transformer_AQI_Jakarta_2024_L.ipynb    # Notebook riset asli (Colab)
│   ├── Transformer_AQI_Jakarta_2024_Local.ipynb
│   └── Transformer_AQI_Jakarta_2025_L.ipynb    # Notebook 2025 + CDS ERA5 downloader
├── scripts/
│   ├── test_model_and_notebook.py              # Automated model & notebook verification
│   ├── generate_forecast_docx.py               # Generator dokumen Word AI Forecast
│   ├── generate_p4_testing_docx.py             # Generator dokumen pengujian Skema P4
│   └── generate_architecture_docx.py           # Generator dokumen arsitektur Word
├── Dockerfile / docker-compose.yml / Makefile
├── .env / .env.example / .gitignore
└── docs/                                       # Dokumentasi teknis, UAT, TKT-6 & Word (.docx)
```

---

## 7. Ringkasan Route API (`api/main.py` — Port `8000`)

| Method | Endpoint | Fungsi |
|---|---|---|
| `GET` | `/health` | Cek status API, `DATA_SOURCE_MODE`, dan konektivitas PostgreSQL |
| `POST` | `/api/v1/ingest/era5` | Tarik & interpolasi meteorologi ERA5 (`dummy` / `live` / `.nc`) |
| `POST` | `/api/v1/ingest/tomtom` | Tarik kecepatan & kemacetan TomTom per 5 koordinat AQMS |
| `POST` | `/api/v1/ingest/aqms` | Ingest 6 polutan dari DLH DKI / KLHK (`dummy` / `live` / CSV) |
| `POST` | `/api/v1/ingest/dishub` | Ingest volume kendaraan (`vehicle_number`) Dishub DKI |
| `POST` | `/api/v1/etl/merge` | Gabungkan 4 sumber terbaru, hitung fitur lag-1, & upsert PostgreSQL |
| `POST` | `/api/v1/etl/run-all` | Orkestrasi penuh seluruh 4 ingestor + merge & upsert DB |
| `GET` | `/api/v1/stations` | Daftar metadata 5 stasiun AQMS Jakarta |
| `GET` | `/api/v1/observations` | Query data observasi gabungan terbaru dari PostgreSQL |
| `GET` | `/api/v1/sources/files` | Daftar snapshot file per folder `data/sources/*` & `data/processed/` |

---

## 8. Technology Stack & Konfigurasi Environment

| Lapisan | Teknologi | Catatan |
|---|---|---|
| **Frontend / Dashboard** | Streamlit (`>=1.36`), Plotly, PyDeck (CARTO Voyager OSM) | Tema terang Poppins; siap deploy di Streamlit Cloud |
| **Inference & Analytics** | Python 3.11, NumPy, Pandas, h5py | Pure-NumPy Transformer tanpa TensorFlow runtime |
| **API & ETL** | FastAPI, Uvicorn, Requests, xarray, netCDF4, cdsapi | Dual mode `dummy` / `live` via `.env` |
| **Database** | PostgreSQL 16 (`postgres:16-alpine`), SQLAlchemy, psycopg2 | Dapat di-toggle via `DATA_BACKEND=csv \| postgres` |
| **Container & Ops** | Docker, Docker Compose v2, GNU Make | Hot-reload volume mount & healthcheck otomatis |
