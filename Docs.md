# JAK-AIR AI — How to Run & Testing Guide

Panduan menjalankan dan menguji layanan **JAK-AIR AI** menggunakan Docker Compose dan PostgreSQL.

---

## 1. Prerequisites
- Docker & Docker Compose v2
- `make` (opsional, untuk shortcut perintah)
- File `.env` di root project (sudah tersedia; gunakan `.env.example` sebagai referensi jika membuat ulang)

---

## 2. How to Run (Docker)

### A. Build & Start Services
```bash
# Build image aplikasi Streamlit
make build

# Jalankan PostgreSQL dan aplikasi Streamlit di background
make up
```

### B. Seed Database
Saat pertama kali database dibuat, skema tabel otomatis dijalankan dari `db/init/01_schema.sql`. Untuk mengisi data dari `data/*.csv` ke PostgreSQL:
```bash
make seed
```

### C. Akses Aplikasi
Buka browser dan arahkan ke:
- **Streamlit Dashboard:** `http://localhost:8501`
- **PostgreSQL:** `localhost:5432` (credentials sesuai `.env`)

### D. Perintah Operasional Lainnya
```bash
make ps        # Cek status container
make logs      # Lihat log semua service
make restart   # Restart container
make down      # Stop container
make clean     # Stop container & hapus volume database
```

---

## 3. Testing Services

### A. Cek Status & Health Container
Pastikan kedua container (`jakair_postgres` dan `jakair_app`) berstatus `Up` / `healthy`:
```bash
make ps
```

### B. Verifikasi Database PostgreSQL
Masuk ke shell PostgreSQL atau jalankan query pengecekan jumlah data:
```bash
make db-shell
```
Di dalam `psql`, jalankan:
```sql
SELECT COUNT(*) AS stations FROM aqms_stations;
SELECT COUNT(*) AS observations FROM hourly_observations;
SELECT COUNT(*) AS shap_rows FROM shap_feature_importance;
SELECT COUNT(*) AS pcmci_rows FROM pcmci_causal_summary;
```
Hasil yang diharapkan:
- `aqms_stations`: `5`
- `hourly_observations`: `9754`

### C. Verifikasi Koneksi App ke Database & Inference
Jalankan perintah berikut untuk memastikan `src/data_service.py` membaca dari PostgreSQL dan `TransformerNumpyEngine` menghasilkan prediksi valid:
```bash
docker compose exec app python -c "
from src.data_service import load_data
from src.transformer_numpy import TransformerNumpyEngine, FEATURES
df = load_data('data/AQI_Jakarta_2024_operational.csv')
engine = TransformerNumpyEngine('model/best_model_Transformer.weights.h5')
pred = engine.predict_frame(df[FEATURES].head(3))
print('Rows loaded:', len(df))
print('Sample predictions:\n', pred)
"
```

### D. Verifikasi UI Dashboard
1. Buka `http://localhost:8501`.
2. Pastikan halaman utama **JAK-AIR AI** tampil tanpa error.
3. Uji tab/mode: **Executive Dashboard**, **DLH DKI**, **Dishub DKI** (skenario lalu lintas), **SHAP**, dan **PCMCI**.

---

## 4. Arsitektur & Diagram
Lihat visualisasi arsitektur sistem dan ERD database di [docs/ARCHITECTURE_DIAGRAM.md](docs/ARCHITECTURE_DIAGRAM.md).
