#!/usr/bin/env python3
"""
Generate a professionally styled Microsoft Word (.docx) Project Architecture Document:
`docs/Dokumen_Arsitektur_Project_AI_AIR_JAK.docx`.

Includes structured layered architecture diagrams, ETL flow diagrams, AI/Spatial
pipeline diagrams, database schema tables, API route specifications, and deployment guide.
Pure Python standard library (zero external dependencies).
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape
import zipfile

BASE = Path(__file__).resolve().parent.parent
OUT_DOCX = BASE / "docs" / "Dokumen_Arsitektur_Project_AI_AIR_JAK.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
BRAND_DARK = "163D47"
BRAND_ACCENT = "1D7A74"
TEXT_DARK = "1E293B"
TEXT_MUTED = "475569"
BG_SOFT = "F4F7F9"
BG_CALLOUT = "E6F4F1"
BORDER_LIGHT = "CBD5E1"


def _p_heading(text: str, level: int = 1) -> str:
    size = 30 if level == 1 else 23
    color = BRAND_DARK if level == 1 else BRAND_ACCENT
    before = 280 if level == 1 else 180
    after = 90
    border = (
        f'<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="{BRAND_ACCENT}"/></w:pBdr>'
        if level == 1
        else ""
    )
    return (
        f"<w:p><w:pPr><w:spacing w:before=\"{before}\" w:after=\"{after}\"/>{border}</w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:b/><w:color w:val=\"{color}\"/><w:sz w:val=\"{size}\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>"
    )


def _p_body(text: str, bold_prefix: str = "", space_after: int = 100) -> str:
    runs = []
    if bold_prefix:
        runs.append(
            f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
            f"<w:b/><w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"20\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(bold_prefix)}</w:t></w:r>"
        )
    runs.append(
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"20\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r>"
    )
    return (
        f"<w:p><w:pPr><w:spacing w:before=\"30\" w:after=\"{space_after}\" w:line=\"270\" w:lineRule=\"auto\"/></w:pPr>"
        f"{''.join(runs)}</w:p>"
    )


def _p_diagram_box(title: str, lines: list[str]) -> str:
    """Render a clean, bordered architectural block diagram with caption."""
    code_runs = []
    for i, ln in enumerate(lines):
        br = "<w:br/>" if i < len(lines) - 1 else ""
        code_runs.append(
            f"<w:r><w:rPr><w:rFonts w:ascii=\"Courier New\" w:hAnsi=\"Courier New\"/>"
            f"<w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"16\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(ln)}</w:t>{br}</w:r>"
        )
    borders = (
        f"<w:tblBorders>"
        f"<w:top w:val=\"single\" w:sz=\"6\" w:space=\"0\" w:color=\"{BRAND_ACCENT}\"/>"
        f"<w:bottom w:val=\"single\" w:sz=\"6\" w:space=\"0\" w:color=\"{BRAND_ACCENT}\"/>"
        f"<w:left w:val=\"single\" w:sz=\"6\" w:space=\"0\" w:color=\"{BRAND_ACCENT}\"/>"
        f"<w:right w:val=\"single\" w:sz=\"6\" w:space=\"0\" w:color=\"{BRAND_ACCENT}\"/>"
        f"</w:tblBorders>"
    )
    return (
        f"<w:tbl><w:tblPr><w:tblW w:w=\"9360\" w:type=\"dxa\"/>{borders}</w:tblPr>"
        f"<w:tblGrid><w:gridCol w:w=\"9360\"/></w:tblGrid>"
        f"<w:tr><w:tc><w:tcPr><w:tcW w:w=\"9360\" w:type=\"dxa\"/>"
        f"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{BG_CALLOUT}\"/>"
        f"<w:tcMar><w:top w:w=\"80\" w:type=\"dxa\"/><w:bottom w:w=\"80\" w:type=\"dxa\"/>"
        f"<w:left w:w=\"140\" w:type=\"dxa\"/><w:right w:w=\"140\" w:type=\"dxa\"/></w:tcMar></w:tcPr>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"0\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/><w:b/><w:color w:val=\"{BRAND_DARK}\"/><w:sz w:val=\"19\"/></w:rPr>"
        f"<w:t>{escape(title)}</w:t></w:r></w:p></w:tc></w:tr>"
        f"<w:tr><w:tc><w:tcPr><w:tcW w:w=\"9360\" w:type=\"dxa\"/>"
        f"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{BG_SOFT}\"/>"
        f"<w:tcMar><w:top w:w=\"120\" w:type=\"dxa\"/><w:bottom w:w=\"120\" w:type=\"dxa\"/>"
        f"<w:left w:w=\"140\" w:type=\"dxa\"/><w:right w:w=\"140\" w:type=\"dxa\"/></w:tcMar></w:tcPr>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"0\" w:line=\"220\" w:lineRule=\"auto\"/></w:pPr>"
        f"{''.join(code_runs)}</w:p></w:tc></w:tr></w:tbl>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"100\"/></w:pPr></w:p>"
    )


def _table(headers: list[str], rows: list[list[str]], col_widths: list[int]) -> str:
    grid_cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths)

    def _cell(text: str, width: int, fill: str | None = None, bold: bool = False, color: str = TEXT_DARK) -> str:
        shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
        b_tag = "<w:b/>" if bold else ""
        lines = text.split("\n")
        runs_xml = []
        for idx_l, ln in enumerate(lines):
            br = "<w:br/>" if idx_l < len(lines) - 1 else ""
            runs_xml.append(
                f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
                f"{b_tag}<w:color w:val=\"{color}\"/><w:sz w:val=\"18\"/></w:rPr>"
                f"<w:t xml:space=\"preserve\">{escape(ln)}</w:t>{br}</w:r>"
            )
        return (
            f"<w:tc><w:tcPr><w:tcW w:w=\"{width}\" w:type=\"dxa\"/>{shd}"
            f"<w:tcMar><w:top w:w=\"80\" w:type=\"dxa\"/><w:bottom w:w=\"80\" w:type=\"dxa\"/>"
            f"<w:left w:w=\"105\" w:type=\"dxa\"/><w:right w:w=\"105\" w:type=\"dxa\"/></w:tcMar></w:tcPr>"
            f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"0\" w:line=\"232\" w:lineRule=\"auto\"/></w:pPr>"
            f"{''.join(runs_xml)}</w:p></w:tc>"
        )

    hdr_cells = "".join(_cell(h, w, fill=BRAND_DARK, bold=True, color="FFFFFF") for h, w in zip(headers, col_widths))
    tr_list = [f"<w:tr><w:trPr><w:tblHeader/></w:trPr>{hdr_cells}</w:tr>"]

    for r_idx, row in enumerate(rows):
        bg = BG_SOFT if r_idx % 2 == 1 else "FFFFFF"
        cells = "".join(_cell(val, w, fill=bg, bold=(c_idx == 0)) for c_idx, (val, w) in enumerate(zip(row, col_widths)))
        tr_list.append(f"<w:tr>{cells}</w:tr>")

    borders = (
        f"<w:tblBorders>"
        f"<w:top w:val=\"single\" w:sz=\"6\" w:space=\"0\" w:color=\"{BRAND_DARK}\"/>"
        f"<w:bottom w:val=\"single\" w:sz=\"6\" w:space=\"0\" w:color=\"{BRAND_DARK}\"/>"
        f"<w:insideH w:val=\"single\" w:sz=\"4\" w:space=\"0\" w:color=\"{BORDER_LIGHT}\"/>"
        f"<w:left w:val=\"none\"/><w:right w:val=\"none\"/><w:insideV w:val=\"none\"/>"
        f"</w:tblBorders>"
    )
    return (
        f"<w:tbl><w:tblPr><w:tblW w:w=\"{sum(col_widths)}\" w:type=\"dxa\"/>{borders}</w:tblPr>"
        f"<w:tblGrid>{grid_cols}</w:tblGrid>{''.join(tr_list)}</w:tbl>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"90\"/></w:pPr></w:p>"
    )


def _banner() -> str:
    return (
        f"<w:tbl><w:tblPr><w:tblW w:w=\"9360\" w:type=\"dxa\"/>"
        f"<w:tblBorders><w:top w:val=\"none\"/><w:bottom w:val=\"none\"/><w:left w:val=\"none\"/>"
        f"<w:right w:val=\"none\"/><w:insideH w:val=\"none\"/><w:insideV w:val=\"none\"/></w:tblBorders></w:tblPr>"
        f"<w:tblGrid><w:gridCol w:w=\"9360\"/></w:tblGrid>"
        f"<w:tr><w:tc><w:tcPr><w:tcW w:w=\"9360\" w:type=\"dxa\"/>"
        f"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{BRAND_DARK}\"/>"
        f"<w:tcMar><w:top w:w=\"240\" w:type=\"dxa\"/><w:bottom w:w=\"240\" w:type=\"dxa\"/>"
        f"<w:left w:w=\"280\" w:type=\"dxa\"/><w:right w:w=\"280\" w:type=\"dxa\"/></w:tcMar></w:tcPr>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"60\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/><w:b/><w:color w:val=\"A7F3D0\"/><w:sz w:val=\"20\"/></w:rPr>"
        f"<w:t>DOKUMEN ARSITEKTUR SISTEM &amp; DATA</w:t></w:r></w:p>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"60\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/><w:b/><w:color w:val=\"FFFFFF\"/><w:sz w:val=\"38\"/></w:rPr>"
        f"<w:t>AI AIR-JAK</w:t></w:r></w:p>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"0\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/><w:color w:val=\"E2E8F0\"/><w:sz w:val=\"20\"/></w:rPr>"
        f"<w:t>Explainable Traffic-Informed Urban Air Quality Forecasting &amp; Decision Support System for Jakarta</w:t></w:r></w:p>"
        f"</w:tc></w:tr></w:tbl>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"100\"/></w:pPr></w:p>"
    )


def build_document_xml() -> str:
    parts = [
        _banner(),
        _p_body(
            "Dokumen ini memaparkan rancangan arsitektur menyeluruh sistem AI AIR-JAK yang mencakup arsitektur "
            "end-to-end dan deployment, alur ETL 4 sumber data, skema basis data PostgreSQL (ERD), arsitektur "
            "mesin inferensi Transformer & forecasting 1–6 jam, pemodelan dispersi spasial berbasis lalu lintas, "
            "spesifikasi endpoint FastAPI, serta struktur repositori. Diagram Mermaid interaktif juga tersedia di "
            "docs/PROJECT_ARCHITECTURE.md."
        ),

        _p_heading("1. Arsitektur Sistem & Deployment (End-to-End)", 1),
        _p_body(
            "AI AIR-JAK dirancang berlapis (layered architecture) agar mendukung dua mode operasi: "
            "(1) Full-Stack Docker Compose (PostgreSQL 16 + FastAPI Gateway + Streamlit Dashboard) dan "
            "(2) Lightweight Cloud / Presentation Mode (Streamlit Community Cloud dengan DATA_BACKEND=csv)."
        ),
        _p_diagram_box(
            "Diagram 1 — End-to-End Layered System & Deployment Architecture",
            [
                "  +-----------------------------------------------------------------------------+",
                "  |  STAKEHOLDERS: Executive | DLH DKI Jakarta | Dishub DKI | Data Engineers    |",
                "  +--------------------------------------+--------------------------------------+",
                "                                         |                                      ",
                "            +----------------------------+----------------------------+         ",
                "            v                                                         v         ",
                "  +-----------------------------+                         +-------------------+",
                "  |  Streamlit Web App (:8501)  |                         | FastAPI (:8000)   |",
                "  |  app.py (6 Modul Dashboard) |                         | api/main.py       |",
                "  |  - Map & Overview (2 km)    |                         | /api/v1/ingest/*  |",
                "  |  - Spatial Analysis (GIS)   |                         | /api/v1/etl/*     |",
                "  |  - AI Forecast (1-6 Jam)    |                         | /api/v1/stations  |",
                "  |  - SHAP | PCMCI | Evidence  |                         +---------+---------+",
                "  +--------------+--------------+                                   |           ",
                "                 v                                                  v           ",
                "  +-----------------------------------------+             +-------------------+",
                "  |   CORE AI & ANALYTICS ENGINES (src/)    |             |  ETL PIPELINE     |",
                "  |  - data_service.py (csv | postgres)     |             |  (etl/*.py)       |",
                "  |  - transformer_numpy.py (Pure NumPy)    |             |  1. fetch_era5    |",
                "  |  - forecast_service.py (1-6h Rollout)   |             |  2. fetch_tomtom  |",
                "  |  - traffic_corridors.py (20 Corridors)  |             |  3. ingest_aqms   |",
                "  |  - spatial_analysis.py (GeoJSON + IDW)  |             |  4. merge_to_pg   |",
                "  +--------------------+--------------------+             +---------+---------+",
                "                       |                                            |           ",
                "            +----------+---------------------+----------------------+           ",
                "            v                                v                                  ",
                "  +-----------------------------+  +------------------------------------------+",
                "  | PostgreSQL 16 (jakair_db)   |  | Local Storage & Model Artifacts          |",
                "  | 9 Tables (Research Schema)  |  | - data/sources/{era5,tomtom,aqms,dishub} |",
                "  | hourly_observations (UPSERT)|  | - data/processed/MergedAQIData_*.csv     |",
                "  +-----------------------------+  | - model/best_model_Transformer.weights.h5|",
                "                                   +------------------------------------------+",
            ],
        ),

        _p_heading("2. Arsitektur Pipeline ETL & Penamaan File Sumber Data", 1),
        _p_body(
            "Keempat sumber data mendukung switch DATA_SOURCE_MODE=dummy|live melalui .env. Setiap proses "
            "ingestion menyimpan snapshot ke folder khusus dengan pola baku SourceNameData_yyyymmdd_HH24miSS (WIB)."
        ),
        _p_diagram_box(
            "Diagram 2 — Multi-Source Data Ingestion & Spatial-Temporal Fusion Pipeline",
            [
                "  [1] Copernicus CDS (ERA5 .nc)  --> etl/fetch_era5.py         --> data/sources/era5/",
                "      (xarray bilinear + UTC->WIB)                                 ERA5Data_yyyymmdd_HH24miSS.csv",
                "  [2] TomTom Traffic Flow API    --> etl/fetch_tomtom.py       --> data/sources/tomtom/",
                "      (Speed & Congestion/AQMS)                                    TomTomData_yyyymmdd_HH24miSS.csv",
                "  [3] DLH DKI / KLHK (AQMS)      --> etl/ingest_aqms_dishub.py --> data/sources/aqms/",
                "      (6 Polutan: PM10..NO2)                                       AQMSData_yyyymmdd_HH24miSS.csv",
                "  [4] Dishub DKI (ATCS/CCTV)     --> etl/ingest_aqms_dishub.py --> data/sources/dishub/",
                "      (Vehicle Number / Jam)                                       DishubData_yyyymmdd_HH24miSS.csv",
                "                                                                          |",
                "                                        +---------------------------------+",
                "                                        v",
                "                        etl/merge_to_postgres.py",
                "          (Spatial Anchor: stations.csv | Key: station_id + observed_at WIB",
                "           Hitung Temporal hour/dayofweek + 13 Fitur Lag-1 per Stasiun)",
                "                       /                                 \\",
                "                      v                                   v",
                "     data/processed/MergedAQIData_*.csv        PostgreSQL: hourly_observations",
                "                                               (ON CONFLICT DO UPDATE / UPSERT)",
            ],
        ),

        _p_heading("3. Arsitektur Database PostgreSQL (9 Tabel Metodologi Riset)", 1),
        _p_body(
            "Skema database di db/init/01_schema.sql dirancang mengikuti 5 tahapan metodologi riset Transformer "
            "(Data Collection, Preprocessing, Model Development, Model Evaluation, dan Model Interpretation):"
        ),
        _table(
            ["Tahap Riset", "Nama Tabel", "Primary / Foreign Key", "Fungsi & Kolom Utama"],
            [
                ["01 Data Collection", "aqms_stations", "PK: station_id", "Master 5 stasiun AQMS (nama, lat, lon, x_km, y_km, land_use_context)."],
                ["01 Data Collection", "hourly_observations", "PK: id\nFK: station_id\nUK: (station_name, observed_at)", "Dataset multivariat per jam: traffic (speed, congestion, vehicle_number), 10 variabel meteorologi ERA5, 6 polutan, & 13 fitur lag-1."],
                ["02 Preprocessing", "preprocessing_runs", "PK: run_id", "Metadata cleaning, normalization, sequence_length, feature_count, rasio train/val/test."],
                ["03 Model Dev", "model_registry", "PK: model_id\nFK: preprocessing_run_id", "Versi arsitektur Transformer, input_shape, dan path bobot (.h5)."],
                ["03 Model Dev", "model_predictions", "PK: prediction_id\nFK: model_id, station_id", "Penyimpanan output prediksi 6 polutan per timestamp & skenario."],
                ["04 Evaluation", "model_evaluation_splits", "PK: id\nFK: model_id", "Metrik agregat Training / Validation / Test (RMSE, MAE, R², sMAPE)."],
                ["04 Evaluation", "model_evaluation_metrics", "PK: id\nFK: model_id, station_id", "Metrik evaluasi held-out test per polutan dan per stasiun."],
                ["05 Interpretation", "shap_feature_importance", "PK: id\nFK: model_id", "Global feature attribution SHAP (Mean_Abs_SHAP) per polutan & fitur."],
                ["05 Interpretation", "pcmci_causal_summary", "PK: id", "Ringkasan hubungan kausal lag-1 PCMCI (target, source, lag_h, strength, p-value)."],
            ],
            [1650, 2150, 1950, 3610],
        ),

        _p_heading("4. Arsitektur Engine AI, Forecasting 1–6 Jam & Spasial", 1),
        _p_diagram_box(
            "Diagram 3 — Inference Engine, Recursive Forecast (1-6h) & Spatial Dispersion Flow",
            [
                "  Observasi (t0: 22 Fitur) ---------> TransformerNumpyEngine (.h5 Weights)",
                "       |                              [MHA 2-Head -> LN -> FFN -> Dense(16) -> Dense(6)]",
                "       |                                       |                    ^",
                "       |                                       v                    | (feed y_hat(t+h-1)",
                "       +--> forecast_service.py --------> Prediksi 6 Polutan        |  sebagai lag_1)",
                "       |    - Diurnal Anomaly-Persistence (t+1..t+6) ---------------+",
                "       |    - Traffic Scenario Perturbation (Delta Speed/Congestion)",
                "       |    - Uncertainty Band (0.65 * RMSE_1h * sqrt(h)) + Early Warning",
                "       |",
                "       +--> traffic_corridors.py + spatial_analysis.py",
                "            - 20 Koridor Jalan Nyata Jakarta (radius <= 2 km per AQMS)",
                "            - 3-Tier Organic GeoJSON Polygons (Yellow -> Orange -> Pink/Red)",
                "            - Same-Hour IDW + Gaussian Traffic Corridor Plume (GIS Contour)",
            ],
        ),

        _p_heading("5. Spesifikasi Route FastAPI Gateway (api/main.py — Port 8000)", 1),
        _table(
            ["Method", "Endpoint Route", "Parameter Utama", "Fungsi"],
            [
                ["GET", "/health", "—", "Cek kesehatan API, DATA_SOURCE_MODE, & konektivitas PostgreSQL."],
                ["POST", "/api/v1/ingest/era5", "mode, hours, file_path (.nc)", "Tarik & interpolasi meteorologi ERA5 (xarray) ke 5 stasiun AQMS."],
                ["POST", "/api/v1/ingest/tomtom", "mode, hours", "Tarik kecepatan & tingkat kemacetan TomTom per koordinat AQMS."],
                ["POST", "/api/v1/ingest/aqms", "mode, hours, file_path (.csv)", "Ingest 6 polutan udara dari DLH DKI / KLHK."],
                ["POST", "/api/v1/ingest/dishub", "mode, hours, file_path (.csv)", "Ingest jumlah kendaraan (vehicle_number) dari Dishub DKI."],
                ["POST", "/api/v1/etl/merge", "upsert_db (bool)", "Gabungkan 4 sumber terbaru, hitung lag-1, simpan CSV & upsert DB."],
                ["POST", "/api/v1/etl/run-all", "mode, hours, upsert_db", "Menjalankan seluruh pipeline ETL (4 sumber + merge & upsert)."],
                ["GET", "/api/v1/stations", "—", "Mengambil daftar metadata 5 stasiun AQMS Jakarta."],
                ["GET", "/api/v1/observations", "station_name, limit", "Query observasi gabungan terbaru dari PostgreSQL."],
                ["GET", "/api/v1/sources/files", "source (opsional)", "Daftar file snapshot tersimpan pada data/sources/* & data/processed/."],
            ],
            [900, 2400, 2200, 3860],
        ),

        _p_heading("6. Peta Modul Dashboard & Technology Stack", 1),
        _table(
            ["Modul / Lapisan", "File Implementasi", "Teknologi & Peran"],
            [
                ["Map & Overview", "app.py, src/traffic_corridors.py, src/spatial_analysis.py", "Peta CARTO Voyager (PyDeck), 3 lapis zona dispersi GeoJSON 2 km, koridor jalan, grafik 6 polutan (ISPU/WHO), & pola diurnal traffic 24 jam."],
                ["Spatial Analysis", "app.py, src/spatial_analysis.py", "Analisis sebaran polutan berbasis traffic pada tanggal & jam sama (GIS Contour Hijau–Merah + PyDeck overlay + matriks jarak stasiun)."],
                ["AI Forecast (1–6h)", "app.py, src/forecast_service.py, src/transformer_numpy.py", "Prakiraan rekursif 1–6 jam (Baseline vs Skenario Traffic), pita ketidakpastian, backtest aktual otomatis, Early Warning, & audit 22 fitur."],
                ["SHAP & PCMCI", "app.py, data/shap_*.csv, data/PCMCI_*.csv", "Explainable AI global feature importance (SHAP) & hubungan kondisional lag-1 lintas stasiun (PCMCI)."],
                ["Backend & Ops", "Dockerfile, docker-compose.yml, Makefile, .env", "Docker Compose 3 service (db, api, app), toggle DATA_BACKEND=csv|postgres, serta siap deploy di Streamlit Community Cloud."],
            ],
            [1850, 2850, 4660],
        ),
    ]

    sect_pr = (
        '<w:sectPr>'
        '<w:headerReference w:type="default" r:id="rId1"/>'
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1000" w:right="1200" w:bottom="1000" w:left="1200" w:header="500" w:footer="500" w:gutter="0"/>'
        '</w:sectPr>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{''.join(parts)}{sect_pr}</w:body></w:document>"
    )


def generate_docx(out_path: Path = OUT_DOCX) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
        '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
        "</Relationships>"
    )
    header_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:hdr xmlns:w="{W_NS}">'
        '<w:p><w:pPr><w:jc w:val="right"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="16"/></w:rPr>'
        "<w:t>AI AIR-JAK • Dokumen Arsitektur Sistem &amp; Data</w:t></w:r></w:p></w:hdr>"
    )
    footer_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{W_NS}">'
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="16"/></w:rPr>'
        "<w:t xml:space=\"preserve\">AI AIR-JAK — Project Architecture Document   |   Halaman </w:t></w:r>"
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        '<w:r><w:t>1</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        "</w:p></w:ftr>"
    )

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", build_document_xml())
        zf.writestr("word/header1.xml", header_xml)
        zf.writestr("word/footer1.xml", footer_xml)

    print(f"Generated: {out_path} ({out_path.stat().st_size} bytes)")
    return out_path


if __name__ == "__main__":
    generate_docx()
