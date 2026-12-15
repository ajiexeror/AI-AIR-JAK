# AI AIR-JAK — Dokumentasi Modul AI Forecast (1–6 Jam: Traffic terhadap Kualitas Udara)

Dokumen ini menjelaskan arsitektur, formulasi matematis, skenario simulasi lalu lintas, sistem peringatan dini (*early warning*), dan panduan penggunaan modul **`🤖 AI Forecast`** pada dashboard **AI AIR-JAK**.

---

## 1. Ringkasan & Tujuan
Modul **AI Forecast (1–6 Jam)** dirancang untuk membantu **DLH DKI Jakarta** dan **Dishub DKI Jakarta** memantau dan memprakirakan dampak kondisi kepadatan lalu lintas (*vehicle speed* dan *congestion level*) terhadap 6 polutan udara (`PM10`, `PM2.5`, `SO2`, `CO`, `O3`, `NO2`) untuk horizon **1 hingga 6 jam ke depan** (`t+1h` s/d `t+6h`).

Kemampuan utama modul:
- **Prakiraan Rekursif Multi-Step (`t+1h` s/d `t+6h`)** secara simultan untuk seluruh 6 polutan menggunakan bobot terlatih `TransformerNumpyEngine` (`model/best_model_Transformer.weights.h5`).
- **Perbandingan Baseline vs Skenario Traffic:** Menghitung selisih dampak lalu lintas ($\Delta \hat{Y}$) secara langsung di setiap horizon jam.
- **Rentang Ketidakpastian (*Uncertainty Band*):** Melebar secara proporsional terhadap horizon waktu ($\propto \sqrt{h}$) berdasarkan RMSE evaluasi test per polutan.
- **Validasi Backtest Otomatis:** Saat origin timestamp historis dipilih, sistem otomatis menampilkan observasi aktual di jam $t+1\dots t+6$ serta menghitung **MAE** & **RMSE** rollout.
- **Early Warning & Rekomendasi Kebijakan:** Mengklasifikasikan status (`AMAN`, `NORMAL – PANTAU`, `WASPADA`, `SIAGA`) beserta rekomendasi tindakan untuk DLH & Dishub.

---

## 2. Arsitektur & Alur Data

```mermaid
flowchart LR
    OBS["Observasi Origin (t0)<br/>6 Polutan + Meteorologi + Traffic"] --> PROJ["Diurnal Anomaly-Persistence<br/>Proyeksi Meteorologi & Traffic (t+1..t+6)"]
    HIST["Profil Diurnal Stasiun<br/>(Weekday vs Weekend)"] --> PROJ
    SCEN["Skenario Traffic User<br/>(Δ Speed %, Δ Congestion %)"] --> PERT["Traffic Perturbation<br/>Baseline vs Scenario"]
    PROJ --> PERT
    PERT --> LOOP["Recursive Rollout Loop (h = 1..6)<br/>TransformerNumpyEngine (22 Fitur)"]
    OBS --> LOOP
    LOOP -->|"Feed y_hat(t+h-1) sebagai lag_1"| LOOP
    LOOP --> OUT["Forecast 1–6 Jam + Uncertainty Band<br/>+ Delta Traffic + Early Warning"]
    OUT --> UI["Dashboard AI Forecast (app.py)<br/>Dual-Axis Chart, Tabel 6 Polutan, Audit Trail"]
```

---

## 3. Formulasi Metodologi

### 3.1. Vektor 22 Fitur Input (`FEATURES`)
Setiap langkah prediksi $h \in \{1, 2, 3, 4, 5, 6\}$ menyusun 22 fitur eksak sesuai model terlatih di `src/transformer_numpy.py`:

| Kelompok | Jumlah | Fitur |
|---|---|---|
| Meteorologi Target ($t+h$) | 5 | `Temperature`, `Dew Point`, `Humidity`, `Wind Speed`, `Pressure` |
| Spasial & Temporal ($t+h$) | 4 | `x_km`, `y_km`, `hour`, `dayofweek` |
| Lag-1 Polutan ($t+h-1$) | 6 | `PM10_lag_1`, `PM2.5_lag_1`, `SO2_lag_1`, `CO_lag_1`, `O3_lag_1`, `NO2_lag_1` |
| Lag-1 Meteorologi ($t+h-1$) | 5 | `Temperature_lag_1`, `Dew Point_lag_1`, `Humidity_lag_1`, `Wind Speed_lag_1`, `Pressure_lag_1` |
| **Lag-1 Traffic ($t+h-1$)** | **2** | **`Speed_lag_1`**, **`Congestion Level_lag_1`** |

### 3.2. Proyeksi Meteorologi & Baseline Traffic (*Diurnal Anomaly-Persistence*)
Untuk memperkirakan variabel eksogen (meteorologi dan lalu lintas normal) pada jam $t_h = t_0 + h$ jam tanpa *data leakage*, modul menggunakan profil rata-rata diurnal stasiun (dipisah **Weekday** vs **Weekend**) yang dijangkarkan secara halus pada kondisi aktual saat $t_0$:

$$\hat{M}(t_h) = \bar{M}_{\text{diurnal}}(t_h) + \gamma^h \cdot \left(M_{\text{obs}}(t_0) - \bar{M}_{\text{diurnal}}(t_0)\right), \quad \gamma = 0.72$$

- Pada $h = 1$, kondisi sangat dekat dengan anomali aktual saat $t_0$.
- Semakin jauh ke $h = 6$, proyeksi meluruh (*decay*) menuju ritme diurnal normal stasiun tersebut.

### 3.3. Perturbasi Skenario Lalu Lintas
Untuk memantau sensitivitas udara terhadap lonjakan kemacetan atau intervensi kebijakan Dishub, proyeksi baseline lalu lintas di setiap langkah $h$ dimodifikasi dengan:

$$v_{\text{scen}}(t_h) = \text{clip}\!\left(v_{\text{base}}(t_h) \cdot \left(1 + \frac{\Delta v_{\%}}{100}\right),\; 5,\; 80\right)$$

$$c_{\text{scen}}(t_h) = \max\!\left(0,\; c_{\text{base}}(t_h) \cdot \left(1 + \frac{\Delta c_{\%}}{100}\right)\right)$$

*(Jika $c_{\text{base}}(t_h) < 5\%$ saat jam sepi namun user menguji lonjakan positif $\Delta c_{\%} > 0$, ditambahkan offset $+0.45 \cdot \Delta c_{\%}$ agar simulasi lonjakan insiden tetap realistis.)*

### 3.4. Recursive Autoregressive Rollout ($h = 1 \dots 6$)
1. **Langkah $h = 1$:** Menggunakan nilai observasi aktual $Y(t_0)$ sebagai fitur `*_lag_1`, serta traffic $t_0$ sebagai `Speed_lag_1` dan `Congestion Level_lag_1` → menghasilkan $\hat{Y}(t_1)$.
2. **Langkah $h = 2 \dots 6$:** Memasukkan hasil prediksi langkah sebelumnya $\hat{Y}(t_{h-1})$ sebagai `*_lag_1`, bersama $\hat{M}(t_{h-1})$ dan traffic skenario $(v_{\text{scen}}(t_{h-1}), c_{\text{scen}}(t_{h-1}))$ → menghasilkan $\hat{Y}(t_h)$ untuk keenam polutan.
3. **Dampak Traffic ($\Delta$):**
   $$\Delta \hat{Y}_p(t_h) = \hat{Y}_{p,\text{scenario}}(t_h) - \hat{Y}_{p,\text{baseline}}(t_h)$$

### 3.5. Rentang Ketidakpastian (*Uncertainty Band*)
Untuk mencerminkan akumulasi error pada prediksi multi-step rekursif, pita ketidakpastian melebar mengikuti hukum akar horizon:

$$\hat{Y}_p(t_h) \pm 0.65 \cdot \text{RMSE}_{p,1\text{h}} \cdot \sqrt{h}$$

dengan $\text{RMSE}_{p,1\text{h}}$ dibaca dari `data/runtime_test_metrics_per_pollutant.csv`.

> **Catatan Defensibilitas Ilmiah:** Model bobot `.h5` hasil riset dilatih pada jalur 1-timestep `(N, 1, 22)`. Oleh karena itu, modul ini secara transparan mendokumentasikan prakiraan 1–6 jam sebagai **recursive 1-step autoregressive rollout**, bukan *direct 6-hour sequence-to-sequence Transformer*.

---

## 4. Skenario Traffic & Sistem Peringatan Dini (*Early Warning*)

### 4.1. Daftar Skenario Bawaan (`TRAFFIC_SCENARIOS`)
| Skenario | Perubahan Speed | Perubahan Congestion | Konteks Penggunaan |
|---|---:|---:|---|
| **Baseline (Pola Normal)** | `0%` | `0%` | Kondisi arus normal mengikuti pola jam stasiun |
| **Lonjakan Macet** | `-30%` | `+40%` | Jam sibuk padat, hujan deras, antrean tol |
| **Kemacetan Ekstrem** | `-50%` | `+80%` | Insiden lalu lintas, genangan, bottleneck berat |
| **Intervensi Dishub** | `+20%` | `-30%` | Pengalihan arus, ganjil-genap, optimalisasi ATCS |
| **Custom Traffic** | `-60%..+40%` | `-50%..+100%` | Simulasi bebas oleh operator / peneliti |

### 4.2. Level Peringatan Dini (`evaluate_early_warning`)
| Status | Kriteria Pemicu (Horizon 1–6 Jam) | Rekomendasi Tindakan |
|---|---|---|
| **SIAGA** | Risiko polutan `Very High` ($\ge Q_{90}$ historis) **atau** puncak Congestion $\ge 90\%$ | Aktivasi rekayasa lalu lintas Dishub (ATCS / pengalihan arus) & peringatan publik DLH DKI |
| **WASPADA** | Risiko polutan `High` ($\ge Q_{75}$) **atau** puncak Congestion $\ge 60\%$ | Pemantauan intensif koridor radius 2 km & imbauan kelompok rentan |
| **NORMAL – PANTAU** | Risiko polutan `Moderate` ($\ge Q_{50}$) | Pemantauan rutin stasiun AQMS & kelancaran arus lalu lintas |
| **AMAN** | Risiko polutan `Low` ($< Q_{50}$) | Tidak diperlukan intervensi darurat |

---

## 5. Referensi Modul & Fungsi (`src/forecast_service.py`)

File implementasi: `src/forecast_service.py`

| Fungsi | Input Utama | Output |
|---|---|---|
| `load_pollutant_rmse(metrics_csv)` | Path CSV metrik test | `dict[str, float]` RMSE 1 jam per polutan |
| `forecast_traffic_air_1_to_6h(...)` | `engine`, `station_df`, `base_row`, `quantiles`, `horizon` (1–6), `speed_delta_pct`, `congestion_delta_pct`, `rmse_map` | `dict` berisi `forecast_df` (prediksi baseline, skenario, delta, low/high band, risk, actual backtest), `audit_df` (22 fitur per langkah), `origin_dt`, `horizon` |
| `evaluate_early_warning(forecast_df, pollutant, quantiles)` | Output `forecast_df`, nama polutan target, `quantiles` | `dict` berisi `status`, `badge_cls`, `peak_val`, `peak_lead`, `peak_time`, `peak_cong`, `avg_delta`, `risk_lvl`, `action` |

### Contoh Pemanggilan Programatik (CLI / Testing)
```bash
docker compose exec app python -c "
from src.data_service import load_data, station_rows, historical_quantiles
from src.transformer_numpy import TransformerNumpyEngine
from src.forecast_service import forecast_traffic_air_1_to_6h, evaluate_early_warning

df = load_data('data/AQI_Jakarta_2024_operational.csv')
sdf = station_rows(df, 'Bundaran_HI')
eng = TransformerNumpyEngine('model/best_model_Transformer.weights.h5')
q = historical_quantiles(df)

res = forecast_traffic_air_1_to_6h(
    engine=eng,
    station_df=sdf,
    base_row=sdf.iloc[-10],
    quantiles=q,
    horizon=6,
    speed_delta_pct=-30.0,
    congestion_delta_pct=40.0,
)
print(res['forecast_df'][['lead_label', 'forecast_dt', 'Speed_kmh', 'Congestion_pct', 'PM2.5', 'PM2.5_baseline', 'PM2.5_delta']])
print('Early warning:', evaluate_early_warning(res['forecast_df'], 'PM2.5', q)['status'])
"
```

---

## 6. Panduan Penggunaan di Dashboard
1. Buka dashboard **AI AIR-JAK** (`http://localhost:8501`).
2. Di sidebar kiri, pilih **Stasiun AQMS** dan **Waktu demonstrasi (`t0`)**, lalu klik menu **`🤖 AI Forecast`**.
3. Pilih **Polutan Utama** (misal `PM2.5` atau `NO2`), atur **Horizon Forecast (`1–6 Jam`)**, dan pilih **Skenario Pantauan Traffic**.
4. Amati:
   - **4 Kartu KPI & Banner Rekomendasi** di bagian atas.
   - **Grafik Dual-Axis (12h Observed + 1–6h Baseline vs Skenario Traffic + Bar Congestion %)**.
   - **Tabel Prakiraan 6 Polutan** dan **Grafik Sensitivitas 6 Polutan terhadap Traffic**.
   - Buka expander **Input Audit Trail** di bagian bawah untuk mengaudit 22 nilai fitur yang dikirim ke model Transformer pada setiap jam `t+1h` s/d `t+6h`.
5. **Tips Validasi Backtest:** Pilih `Waktu demonstrasi` di sidebar beberapa jam sebelum akhir dataset (misal 10–24 jam sebelum tanggal terakhir stasiun), maka titik berlian hijau **Actual Observed (Backtest)** beserta skor **MAE & RMSE** rollout 1–6 jam akan muncul otomatis di grafik.
