# AI AIR-JAK — Panduan Pengujian API (Swagger UI & CLI)

Dokumen ini merupakan panduan praktis pengujian seluruh **12 endpoint REST API** pada service FastAPI **AI AIR-JAK** (`api/main.py`, port `8000`) menggunakan **Swagger UI (Browser)** dan **CLI (`curl` / Docker / `Makefile`)**.

---

## 1. Prasyarat & Persiapan Service

Pastikan seluruh container (`jakair_postgres`, `jakair_api`, `jakair_app`) dalam kondisi aktif:

```bash
make up
make ps
```

Pastikan status `jakair_postgres` = **healthy** dan `jakair_api` = **Up** pada port `0.0.0.0:8000->8000/tcp`.

- **Base URL:** `http://localhost:8000`
- **Swagger UI (Interaktif):** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

## 2. Daftar Lengkap Endpoint API

| ID | Method | Route | Auth (`X-API-Key`) | Fungsi |
|---|---|---|---|---|
| `API-01` | `GET` | `/` | Tidak | Informasi root service & daftar route |
| `API-02` | `GET` | `/health` | Tidak | Healthcheck API, `data_source_mode`, & koneksi PostgreSQL |
| `API-03` | `GET` | `/api/v1/tenants` | Tidak | Daftar workspace tenant SaaS aktif |
| `API-04` | `GET` | `/api/v1/stations` | Tidak | Metadata koordinat 5 stasiun AQMS Jakarta |
| `API-05` | `GET` | `/api/v1/observations` | Tidak | Query observasi gabungan terbaru dari PostgreSQL |
| `API-06` | `GET` | `/api/v1/sources/files` | Tidak | Daftar snapshot file di `data/sources/*` & `data/processed/` |
| `API-07` | `POST` | `/api/v1/ingest/era5` | Opsional* | Tarik & interpolasi meteorologi ERA5 (`dummy` / `live` / `.nc`) |
| `API-08` | `POST` | `/api/v1/ingest/tomtom` | Opsional* | Tarik kecepatan & kemacetan TomTom (`dummy` / `live`) |
| `API-09` | `POST` | `/api/v1/ingest/aqms` | Opsional* | Ingest 6 polutan AQMS DLH/KLHK (`dummy` / `live` / CSV) |
| `API-10` | `POST` | `/api/v1/ingest/dishub` | Opsional* | Ingest volume kendaraan Dishub DKI (`dummy` / `live` / CSV) |
| `API-11` | `POST` | `/api/v1/etl/merge` | Opsional* | Gabungkan 4 snapshot terbaru, hitung lag-1, & upsert PostgreSQL |
| `API-12` | `POST` | `/api/v1/etl/run-all` | Opsional* | Orkestrasi penuh seluruh 4 ingestor + merge & upsert DB |

*\*Jika `SAAS_API_KEY` diisi di `.env`, semua endpoint `POST` wajib menyertakan header `X-API-Key`. Jika kosong, terbuka untuk development lokal.*

---

## 3. Pengujian Menggunakan Swagger UI (Browser)

1. Buka browser dan kunjungi **`http://localhost:8000/docs`**.
2. Uji berurutan sesuai skenario berikut:

### A. Cek Kesehatan & Metadata (`System`, `SaaS`, `Query`)
1. Klik **`GET /health`** → klik **Try it out** → **Execute**.
   - **Expected (`200 OK`):**
     ```json
     {
       "status": "ok",
       "data_source_mode": "dummy",
       "database_connected": true
     }
     ```
2. Klik **`GET /api/v1/tenants`** → **Try it out** → **Execute** → pastikan mengembalikan 4 tenant (`pemprov-dki`, `dlh-dki`, `dishub-dki`, `research-lab`).
3. Klik **`GET /api/v1/stations`** → **Try it out** → **Execute** → pastikan `count: 5` (Bundaran_HI, Kebun_Jeruk, Kelapa_Gading, Jagakarsa, Lubang_Buaya).

### B. Uji Ingestion & Pipeline ETL Mode Dummy (`Ingestion` & `ETL Pipeline`)
1. Klik **`POST /api/v1/etl/run-all`** → **Try it out**.
2. Isi **Request body**:
   ```json
   {
     "mode": "dummy",
     "hours": 24,
     "upsert_db": true
   }
   ```
   *(Jika `SAAS_API_KEY` aktif di `.env`, isi juga kolom parameter `X-API-Key` di atas Request body.)*
3. Klik **Execute**.
   - **Expected (`200 OK`):** Mengembalikan 4 path file snapshot (`ERA5Data_*`, `TomTomData_*`, `AQMSData_*`, `DishubData_*`) + `merge.rows_merged: 120`, `merge.rows_upserted: 120`.

### C. Uji Ingestion Live ERA5 Copernicus CDS API
1. Klik **`POST /api/v1/ingest/era5`** → **Try it out**.
2. Gunakan tanggal yang sudah rilis (ERA5 memiliki jeda rilis ±5 hari):
   ```json
   {
     "mode": "live",
     "year": "2026",
     "month": "12",
     "days": ["14"]
   }
   ```
3. Klik **Execute** dan tunggu ±30–90 detik sampai status CDS `successful` dan file `ERA5Data_yyyymmdd_HH24miSS.csv` tersimpan.

### D. Verifikasi Output File & Data PostgreSQL (`Storage` & `Query`)
1. Klik **`GET /api/v1/sources/files`** → **Execute** → pastikan file snapshot terbaru muncul di masing-masing folder (`era5`, `tomtom`, `aqms`, `dishub`, `processed`).
2. Klik **`GET /api/v1/observations`** → isi `station_name = Bundaran_HI`, `limit = 5` → **Execute** → pastikan data observasi terbaru dari PostgreSQL tampil lengkap.

---

## 4. Pengujian Menggunakan CLI (`curl`, Docker & `Makefile`)

### A. Pengujian Endpoint Read / Query (`GET`)
```bash
# 1. Root & Healthcheck
curl -s http://localhost:8000/ | python3 -m json.tool
curl -s http://localhost:8000/health | python3 -m json.tool

# 2. Daftar Tenant SaaS & 5 Stasiun AQMS
curl -s http://localhost:8000/api/v1/tenants | python3 -m json.tool
curl -s http://localhost:8000/api/v1/stations | python3 -m json.tool

# 3. Query Observasi Terbaru (Bundaran_HI, 5 baris)
curl -s "http://localhost:8000/api/v1/observations?station_name=Bundaran_HI&limit=5" | python3 -m json.tool

# 4. Daftar File Snapshot Staging & Processed
curl -s http://localhost:8000/api/v1/sources/files | python3 -m json.tool
```

### B. Pengujian Endpoint Ingestion & ETL (`POST`)
```bash
# 1. Uji per sumber secara terpisah (Mode Dummy, 24 jam)
curl -s -X POST http://localhost:8000/api/v1/ingest/era5 \
  -H "Content-Type: application/json" \
  -d '{"mode":"dummy","hours":24}' | python3 -m json.tool

curl -s -X POST http://localhost:8000/api/v1/ingest/tomtom \
  -H "Content-Type: application/json" \
  -d '{"mode":"dummy","hours":24}' | python3 -m json.tool

curl -s -X POST http://localhost:8000/api/v1/ingest/aqms \
  -H "Content-Type: application/json" \
  -d '{"mode":"dummy","hours":24}' | python3 -m json.tool

curl -s -X POST http://localhost:8000/api/v1/ingest/dishub \
  -H "Content-Type: application/json" \
  -d '{"mode":"dummy","hours":24}' | python3 -m json.tool

# 2. Merge 4 snapshot terbaru + hitung lag-1 + upsert ke PostgreSQL
curl -s -X POST http://localhost:8000/api/v1/etl/merge \
  -H "Content-Type: application/json" \
  -d '{"upsert_db":true}' | python3 -m json.tool

# 3. Orkestrasi penuh sekaligus (Run All)
curl -s -X POST http://localhost:8000/api/v1/etl/run-all \
  -H "Content-Type: application/json" \
  -d '{"mode":"dummy","hours":24,"upsert_db":true}' | python3 -m json.tool
```

### C. Pengujian Live ERA5 CDS API via `curl` & Docker CLI
```bash
# Via REST API (curl)
curl -s -X POST http://localhost:8000/api/v1/ingest/era5 \
  -H "Content-Type: application/json" \
  -d '{"mode":"live","year":"2026","month":"12","days":["14"]}' | python3 -m json.tool

# Via Docker CLI langsung (melihat log progress CDS real-time)
docker compose exec api python -m etl.fetch_era5 --mode live --year 2026 --month 12 --day 14
```

### D. Pengujian Autentikasi Header `X-API-Key` (Saat `SAAS_API_KEY` Diisi di `.env`)
```bash
# 1. Negatif Test (tanpa header X-API-Key -> harus return HTTP 401)
curl -i -X POST http://localhost:8000/api/v1/etl/merge \
  -H "Content-Type: application/json" \
  -d '{"upsert_db":false}'

# 2. Positif Test (dengan X-API-Key valid -> harus return HTTP 200)
curl -i -X POST http://localhost:8000/api/v1/etl/merge \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <NILAI_SAAS_API_KEY_DI_ENV>" \
  -d '{"upsert_db":false}'
```

### E. Shortcut Pengujian ETL via `Makefile` & Verifikasi PostgreSQL
```bash
# Jalankan seluruh pipeline ETL via Makefile
make etl-all

# Verifikasi data masuk ke PostgreSQL
docker compose exec db psql -U jakair -d jakair_db -c \
  "SELECT station_name, COUNT(*) AS rows, MAX(observed_at) AS latest_ts FROM hourly_observations GROUP BY station_name ORDER BY station_name;"
```

---

## 5. Tabel Checklist Hasil Pengujian API

| ID Uji | Skenario | Metode | Kriteria Penerimaan | Status |
|---|---|---|---|---|
| `API-01` | Root & Swagger Docs | Swagger / `curl` | `GET /` dan `/docs` merespons `200 OK` | `[ ]` |
| `API-02` | Healthcheck DB | Swagger / `curl` | `database_connected: true` | `[ ]` |
| `API-03` | Daftar Tenant SaaS | Swagger / `curl` | 4 tenant kembali dengan struktur valid | `[ ]` |
| `API-04` | Master 5 Stasiun | Swagger / `curl` | `count: 5` dengan koordinat lengkap | `[ ]` |
| `API-05` | Ingest 4 Sumber (Dummy) | Swagger / `curl` | Terbentuk file `SourceNameData_yyyymmdd_HH24miSS.csv` | `[ ]` |
| `API-06` | Ingest ERA5 Live (CDS) | Swagger / CLI | Download `.nc` + interpolasi 120 baris (5×24 jam WIB) | `[ ]` |
| `API-07` | Merge & Upsert DB | Swagger / `curl` | `rows_upserted > 0`, duplikat di-update tanpa error | `[ ]` |
| `API-08` | Query Observations | Swagger / `curl` | Filter `station_name` & `limit` sesuai hasil DB | `[ ]` |
| `API-09` | Proteksi `X-API-Key` | `curl` | Return `401` tanpa key & `200` dengan key valid | `[ ]` |

---

## 6. Troubleshooting Cepat
- **`404 Not Found` di `/`**: Pastikan container `api` sudah menjalankan versi terbaru `api/main.py` (`docker compose restart api`).
- **`401 Unauthorized` saat `POST`**: Cek apakah `SAAS_API_KEY` aktif di `.env`; sertakan header `-H "X-API-Key: ..."`.
- **`400 Bad Request` pada ERA5 Live (`None of the data... available yet`)**: ERA5 memiliki jeda publikasi ±5 hari; pilih tanggal minimal **H-6** dari hari ini.
- **`database_connected: false`**: Pastikan container `jakair_postgres` berstatus `healthy` (`make ps`) dan `DATABASE_URL` di `.env` sesuai.
