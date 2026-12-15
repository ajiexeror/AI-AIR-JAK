#!/usr/bin/env python3
"""
Generate a professionally styled Microsoft Word (.docx) document for:
AI AIR-JAK — Modul AI Forecast (1–6 Jam: Pantauan Traffic terhadap Kualitas Udara).

Uses pure Python standard library (zipfile + OOXML) so it runs anywhere with zero external dependencies.
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape
import zipfile

BASE = Path(__file__).resolve().parent.parent
OUT_DOCX = BASE / "docs" / "AI_FORECAST_TRAFFIC_1_6H.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
BRAND_DARK = "163D47"
BRAND_ACCENT = "1D7A74"
TEXT_DARK = "1E293B"
TEXT_MUTED = "475569"
BG_SOFT = "F4F7F9"
BG_CALLOUT = "E6F4F1"
BORDER_LIGHT = "CBD5E1"


def _p_heading(text: str, level: int = 1) -> str:
    size = 32 if level == 1 else (24 if level == 2 else 20)
    color = BRAND_DARK if level <= 2 else BRAND_ACCENT
    space_before = 280 if level == 1 else 200
    space_after = 100
    border = (
        f'<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="{BRAND_ACCENT}"/></w:pBdr>'
        if level == 1
        else ""
    )
    return (
        f"<w:p>"
        f"<w:pPr><w:spacing w:before=\"{space_before}\" w:after=\"{space_after}\"/>{border}</w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:b/><w:color w:val=\"{color}\"/><w:sz w:val=\"{size}\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r>"
        f"</w:p>"
    )


def _p_body(text: str, bold_prefix: str = "", space_after: int = 110) -> str:
    runs = []
    if bold_prefix:
        runs.append(
            f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
            f"<w:b/><w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"21\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(bold_prefix)}</w:t></w:r>"
        )
    runs.append(
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"21\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r>"
    )
    return (
        f"<w:p><w:pPr><w:spacing w:before=\"40\" w:after=\"{space_after}\" w:line=\"276\" w:lineRule=\"auto\"/></w:pPr>"
        f"{''.join(runs)}</w:p>"
    )


def _p_bullet(bold_prefix: str, text: str) -> str:
    runs = [
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:b/><w:color w:val=\"{BRAND_ACCENT}\"/><w:sz w:val=\"21\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">•  </w:t></w:r>"
    ]
    if bold_prefix:
        runs.append(
            f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
            f"<w:b/><w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"21\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(bold_prefix)}</w:t></w:r>"
        )
    runs.append(
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"21\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r>"
    )
    return (
        f"<w:p><w:pPr><w:ind w:left=\"360\" w:hanging=\"180\"/>"
        f"<w:spacing w:before=\"30\" w:after=\"70\" w:line=\"264\" w:lineRule=\"auto\"/></w:pPr>"
        f"{''.join(runs)}</w:p>"
    )


def _p_callout(title: str, body: str, fill: str = BG_CALLOUT, border_color: str = BRAND_ACCENT) -> str:
    return (
        f"<w:p>"
        f"<w:pPr>"
        f"<w:spacing w:before=\"120\" w:after=\"140\" w:line=\"264\" w:lineRule=\"auto\"/>"
        f"<w:ind w:left=\"160\" w:right=\"160\"/>"
        f"<w:pBdr><w:left w:val=\"single\" w:sz=\"24\" w:space=\"10\" w:color=\"{border_color}\"/></w:pBdr>"
        f"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{fill}\"/>"
        f"</w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:b/><w:color w:val=\"{BRAND_DARK}\"/><w:sz w:val=\"21\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(title)}: </w:t></w:r>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"20\"/></w:rPr>"
        f"<w:t xml:space=\"preserve\">{escape(body)}</w:t></w:r>"
        f"</w:p>"
    )


def _p_code(lines: list[str]) -> str:
    content = []
    for i, ln in enumerate(lines):
        br = "<w:br/>" if i < len(lines) - 1 else ""
        content.append(
            f"<w:r><w:rPr><w:rFonts w:ascii=\"Courier New\" w:hAnsi=\"Courier New\"/>"
            f"<w:color w:val=\"{TEXT_DARK}\"/><w:sz w:val=\"18\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(ln)}</w:t>{br}</w:r>"
        )
    return (
        f"<w:p><w:pPr>"
        f"<w:spacing w:before=\"80\" w:after=\"120\" w:line=\"240\" w:lineRule=\"auto\"/>"
        f"<w:ind w:left=\"180\" w:right=\"180\"/>"
        f"<w:pBdr>"
        f"<w:top w:val=\"single\" w:sz=\"4\" w:space=\"6\" w:color=\"{BORDER_LIGHT}\"/>"
        f"<w:bottom w:val=\"single\" w:sz=\"4\" w:space=\"6\" w:color=\"{BORDER_LIGHT}\"/>"
        f"<w:left w:val=\"single\" w:sz=\"4\" w:space=\"8\" w:color=\"{BORDER_LIGHT}\"/>"
        f"<w:right w:val=\"single\" w:sz=\"4\" w:space=\"8\" w:color=\"{BORDER_LIGHT}\"/>"
        f"</w:pBdr>"
        f"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{BG_SOFT}\"/>"
        f"</w:pPr>{''.join(content)}</w:p>"
    )


def _table(headers: list[str], rows: list[list[str]], col_widths: list[int] | None = None) -> str:
    n_cols = len(headers)
    if not col_widths:
        w_each = 9360 // n_cols
        col_widths = [w_each] * n_cols

    grid_cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths)

    def _cell(text: str, width: int, fill: str | None = None, bold: bool = False, color: str = TEXT_DARK) -> str:
        shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
        b_tag = "<w:b/>" if bold else ""
        return (
            f"<w:tc>"
            f"<w:tcPr><w:tcW w:w=\"{width}\" w:type=\"dxa\"/>{shd}"
            f"<w:tcMar><w:top w:w=\"90\" w:type=\"dxa\"/><w:bottom w:w=\"90\" w:type=\"dxa\"/>"
            f"<w:left w:w=\"120\" w:type=\"dxa\"/><w:right w:w=\"120\" w:type=\"dxa\"/></w:tcMar></w:tcPr>"
            f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"0\" w:line=\"240\" w:lineRule=\"auto\"/></w:pPr>"
            f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
            f"{b_tag}<w:color w:val=\"{color}\"/><w:sz w:val=\"19\"/></w:rPr>"
            f"<w:t xml:space=\"preserve\">{escape(text)}</w:t></w:r></w:p>"
            f"</w:tc>"
        )

    hdr_cells = "".join(_cell(h, w, fill=BRAND_DARK, bold=True, color="FFFFFF") for h, w in zip(headers, col_widths))
    tr_list = [f"<w:tr><w:trPr><w:tblHeader/></w:trPr>{hdr_cells}</w:tr>"]

    for idx, row in enumerate(rows):
        bg = BG_SOFT if idx % 2 == 1 else "FFFFFF"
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
        f"<w:tbl>"
        f"<w:tblPr><w:tblW w:w=\"9360\" w:type=\"dxa\"/>{borders}</w:tblPr>"
        f"<w:tblGrid>{grid_cols}</w:tblGrid>"
        f"{''.join(tr_list)}"
        f"</w:tbl>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"100\"/></w:pPr></w:p>"
    )


def _banner() -> str:
    return (
        f"<w:tbl>"
        f"<w:tblPr><w:tblW w:w=\"9360\" w:type=\"dxa\"/>"
        f"<w:tblBorders><w:top w:val=\"none\"/><w:bottom w:val=\"none\"/><w:left w:val=\"none\"/>"
        f"<w:right w:val=\"none\"/><w:insideH w:val=\"none\"/><w:insideV w:val=\"none\"/></w:tblBorders></w:tblPr>"
        f"<w:tblGrid><w:gridCol w:w=\"9360\"/></w:tblGrid>"
        f"<w:tr><w:tc><w:tcPr><w:tcW w:w=\"9360\" w:type=\"dxa\"/>"
        f"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"{BRAND_DARK}\"/>"
        f"<w:tcMar><w:top w:w=\"240\" w:type=\"dxa\"/><w:bottom w:w=\"240\" w:type=\"dxa\"/>"
        f"<w:left w:w=\"280\" w:type=\"dxa\"/><w:right w:w=\"280\" w:type=\"dxa\"/></w:tcMar></w:tcPr>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"80\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:b/><w:color w:val=\"FFFFFF\"/><w:sz w:val=\"40\"/></w:rPr>"
        f"<w:t>AI AIR-JAK</w:t></w:r></w:p>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"60\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:b/><w:color w:val=\"A7F3D0\"/><w:sz w:val=\"26\"/></w:rPr>"
        f"<w:t>Dokumentasi Teknis &amp; Operasional: Modul AI Forecast (1–6 Jam)</w:t></w:r></w:p>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"0\"/></w:pPr>"
        f"<w:r><w:rPr><w:rFonts w:ascii=\"Calibri\" w:hAnsi=\"Calibri\"/>"
        f"<w:color w:val=\"E2E8F0\"/><w:sz w:val=\"20\"/></w:rPr>"
        f"<w:t>Pantauan Dampak Traffic terhadap Kualitas Udara Jakarta Berbasis Transformer Multi-Polutan</w:t></w:r></w:p>"
        f"</w:tc></w:tr></w:tbl>"
        f"<w:p><w:pPr><w:spacing w:before=\"0\" w:after=\"120\"/></w:pPr></w:p>"
    )


def build_document_xml() -> str:
    parts = [
        _banner(),
        _table(
            ["Atribut Dokumen", "Keterangan"],
            [
                ["Nama Sistem", "AI AIR-JAK — Explainable Urban Air Quality Forecasting & Decision Support for Jakarta"],
                ["Modul", "AI Forecast (1–6 Jam: Pantauan Traffic terhadap Kualitas Udara)"],
                ["Implementasi Kode", "src/forecast_service.py, src/transformer_numpy.py, app.py"],
                ["Target Pengguna", "DLH DKI Jakarta, Dishub DKI Jakarta, Tim Riset & Pengambil Kebijakan"],
                ["Horizon Prakiraan", "Multi-Step Rekursif t+1 jam hingga t+6 jam (6 Polutan: PM10, PM2.5, SO2, CO, O3, NO2)"],
            ],
            [2600, 6760],
        ),
        _p_heading("1. Ringkasan Eksekutif & Tujuan Modul", 1),
        _p_body(
            "Modul AI Forecast (1–6 Jam) pada AI AIR-JAK dirancang untuk memantau dan memprakirakan hubungan langsung "
            "antara kondisi kepadatan lalu lintas (vehicle speed dan congestion level) dengan dinamika 6 polutan udara "
            "perkotaan Jakarta (PM10, PM2.5, SO2, CO, O3, dan NO2) untuk horizon 1 hingga 6 jam ke depan (t+1h s/d t+6h)."
        ),
        _p_bullet("Prakiraan Rekursif 1–6 Jam: ", "Menghasilkan prediksi simultan 6 polutan menggunakan bobot model Transformer terlatih (model/best_model_Transformer.weights.h5) yang dijalankan secara ringan melalui TransformerNumpyEngine tanpa dependensi TensorFlow saat runtime."),
        _p_bullet("Simulasi Dampak Traffic (Baseline vs Skenario): ", "Membandingkan kondisi lalu lintas normal stasiun dengan skenario lonjakan macet, kemacetan ekstrem, intervensi Dishub (ganjil-genap / ATCS), maupun pengaturan manual (Custom Traffic)."),
        _p_bullet("Rentang Ketidakpastian Dinamis: ", "Menampilkan pita kepercayaan yang melebar proporsional terhadap horizon waktu (berbasis RMSE evaluasi test per polutan)."),
        _p_bullet("Validasi Backtest Otomatis: ", "Saat pengguna memilih waktu demonstrasi historis, sistem otomatis menampilkan observasi aktual di jam t+1h s/d t+6h beserta skor MAE dan RMSE rollout."),
        _p_bullet("Early Warning & Rekomendasi Operasional: ", "Menentukan status peringatan dini (AMAN, NORMAL – PANTAU, WASPADA, SIAGA) lengkap dengan rekomendasi tindakan bagi DLH DKI dan Dishub DKI."),

        _p_heading("2. Arsitektur & Alur Kerja Pipeline Forecasting", 1),
        _p_body(
            "Alur eksekusi modul AI Forecast berlangsung dalam 5 tahap berurutan setiap kali pengguna memilih stasiun AQMS, "
            "waktu origin (t0), horizon (1–6 jam), dan skenario lalu lintas:"
        ),
        _p_code([
            "[1] Observasi Origin (t0: 6 Polutan + Meteorologi + Traffic) & Profil Diurnal Stasiun (Weekday/Weekend)",
            "        |",
            "        v",
            "[2] Proyeksi Eksogen t+1h .. t+6h (Diurnal Anomaly-Persistence: Meteorologi & Baseline Traffic)",
            "        |",
            "        v",
            "[3] Penerapan Perturbasi Skenario Traffic (Δ Speed % & Δ Congestion %) -> Jalur Baseline vs Skenario",
            "        |",
            "        v",
            "[4] Recursive Autoregressive Rollout Loop (h = 1..6) via TransformerNumpyEngine (22 Fitur)",
            "        |-- output y_hat(t+h-1) diumpankan kembali sebagai *_lag_1 untuk langkah h berikutnya",
            "        v",
            "[5] Kalkulasi Δ Traffic Impact, Uncertainty Band, Backtest Actuals, & Status Early Warning -> Dashboard UI",
        ]),

        _p_heading("3. Formulasi Metodologi & Matematis", 1),
        _p_heading("3.1. Vektor 22 Fitur Input Model Transformer", 2),
        _p_body("Setiap langkah prakiraan h (1 sampai 6 jam) menyusun 22 fitur terurut sesuai spesifikasi model terlatih:"),
        _table(
            ["Kelompok Fitur", "Jumlah", "Daftar Kolom Fitur"],
            [
                ["Meteorologi Target (t+h)", "5", "Temperature, Dew Point, Humidity, Wind Speed, Pressure"],
                ["Spasial & Temporal (t+h)", "4", "x_km, y_km, hour, dayofweek"],
                ["Lag-1 Polutan (t+h-1)", "6", "PM10_lag_1, PM2.5_lag_1, SO2_lag_1, CO_lag_1, O3_lag_1, NO2_lag_1"],
                ["Lag-1 Meteorologi (t+h-1)", "5", "Temperature_lag_1, Dew Point_lag_1, Humidity_lag_1, Wind Speed_lag_1, Pressure_lag_1"],
                ["Lag-1 Traffic (t+h-1)", "2", "Speed_lag_1, Congestion Level_lag_1"],
            ],
            [2500, 900, 5960],
        ),

        _p_heading("3.2. Proyeksi Diurnal Meteorologi & Baseline Traffic", 2),
        _p_body(
            "Untuk memproyeksikan variabel meteorologi dan lalu lintas normal pada t+h tanpa kebocoran data masa depan, "
            "sistem menghitung profil rata-rata diurnal stasiun (dipisahkan menurut Weekday dan Weekend) lalu menerapkan "
            "peluruhan anomali eksponensial (Diurnal Anomaly-Persistence) dari kondisi aktual pada t0:"
        ),
        _p_code([
            "M_hat(t0 + h) = M_diurnal(is_weekend, hour(t0 + h)) + (0.72 ^ h) * [ M_obs(t0) - M_diurnal(t0) ]",
        ]),
        _p_body(
            "Pada h = 1 jam, proyeksi tetap sangat dekat dengan anomali aktual saat t0 (bobot 72%), lalu secara halus "
            "berkonvergensi menuju pola harian alami stasiun pada h = 6 jam (bobot anomali ~14%), dengan pembatasan fisik "
            "(Humidity 15–100%, Wind Speed >= 0.2, Speed 5–80 km/h, Congestion >= 0%)."
        ),

        _p_heading("3.3. Simulasi Perturbasi Skenario Traffic", 2),
        _p_body(
            "Skenario lalu lintas mengubah kecepatan dan tingkat kemacetan di setiap langkah h untuk mengukur sensitivitas "
            "kualitas udara terhadap kondisi jalan:"
        ),
        _p_code([
            "Speed_scen(t+h)      = clip( Speed_base(t+h) * (1 + delta_speed_pct / 100),  5.0, 80.0 )",
            "Congestion_scen(t+h) = max( 0.0, Congestion_base(t+h) * (1 + delta_cong_pct / 100) )",
            "Delta_Traffic(p, h)  = y_hat_scenario(p, t+h) - y_hat_baseline(p, t+h)",
        ]),

        _p_heading("3.4. Recursive Autoregressive Rollout & Rentang Ketidakpastian", 2),
        _p_body(
            "Pada langkah h = 1, model menerima nilai observasi aktual t0 sebagai fitur *_lag_1. Pada langkah h = 2 hingga 6, "
            "keluaran prediksi keenam polutan dari langkah h-1 diumpankan kembali sebagai fitur *_lag_1 untuk langkah h. "
            "Rentang ketidakpastian melebar mengikuti hukum akar horizon waktu berdasarkan RMSE uji 1 jam per polutan "
            "(dari data/runtime_test_metrics_per_pollutant.csv):"
        ),
        _p_code([
            "Half_Band(p, h) = 0.65 * RMSE_1h(p) * sqrt(h)",
            "Interval(p, h)  = [ max(0, y_hat(p, h) - Half_Band),  y_hat(p, h) + Half_Band ]",
        ]),
        _p_callout(
            "Catatan Defensibilitas Ilmiah",
            "Bobot model best_model_Transformer.weights.h5 dilatih pada jalur input 1-timestep (N, 1, 22). "
            "Oleh karena itu, modul ini secara transparan mendokumentasikan prakiraan 1–6 jam sebagai recursive "
            "1-step autoregressive rollout menggunakan model terlatih, bukan direct 6-hour sequence-to-sequence Transformer.",
        ),

        _p_heading("4. Skenario Lalu Lintas & Sistem Peringatan Dini (Early Warning)", 1),
        _p_heading("4.1. Preset Skenario Pantauan Traffic", 2),
        _table(
            ["Nama Skenario", "Δ Speed", "Δ Congestion", "Konteks Operasional"],
            [
                ["Baseline (Pola Normal)", "0%", "0%", "Arus lalu lintas normal mengikuti profil diurnal stasiun."],
                ["Lonjakan Macet (+40%)", "-30%", "+40%", "Jam sibuk padat, hujan deras, atau antrean akses tol."],
                ["Kemacetan Ekstrem (+80%)", "-50%", "+80%", "Insiden lalu lintas, genangan air, atau bottleneck berat."],
                ["Intervensi Dishub (-30%)", "+20%", "-30%", "Rekayasa arus, ganjil-genap, atau optimalisasi lampu ATCS."],
                ["Custom Traffic", "-60%..+40%", "-50%..+100%", "Penyetelan bebas oleh operator Dishub / peneliti."],
            ],
            [2400, 1100, 1300, 4560],
        ),

        _p_heading("4.2. Matriks Status Early Warning & Rekomendasi Kebijakan", 2),
        _table(
            ["Status", "Kriteria Pemicu (1–6 Jam)", "Rekomendasi Tindakan (DLH DKI & Dishub DKI)"],
            [
                ["SIAGA", "Risiko polutan Very High (>= Q90) ATAU puncak Congestion >= 90%", "Aktivasi rekayasa lalu lintas Dishub (pengalihan arus / ATCS) dan penerbitan peringatan publik DLH DKI."],
                ["WASPADA", "Risiko polutan High (>= Q75) ATAU puncak Congestion >= 60%", "Pemantauan intensif koridor radius 2 km sekitar AQMS dan imbauan perlindungan bagi kelompok rentan."],
                ["NORMAL – PANTAU", "Risiko polutan Moderate (>= Q50)", "Pemantauan rutin stasiun AQMS serta menjaga kelancaran arus pada koridor utama."],
                ["AMAN", "Risiko polutan Low (< Q50)", "Kualitas udara diprakirakan aman; tidak diperlukan intervensi lalu lintas darurat."],
            ],
            [1700, 2900, 4760],
        ),

        _p_heading("5. Referensi Teknis Modul & Fungsi (src/forecast_service.py)", 1),
        _table(
            ["Nama Fungsi", "Parameter Utama", "Keluaran & Peran"],
            [
                ["load_pollutant_rmse()", "metrics_csv (Path)", "Membaca RMSE test 1-jam per polutan untuk kalibrasi pita ketidakpastian."],
                ["forecast_traffic_air_1_to_6h()", "engine, station_df, base_row, quantiles, horizon (1–6), speed_delta_pct, congestion_delta_pct", "Menjalankan rollout Baseline & Skenario 1–6 jam, menghitung delta traffic, confidence band, risk level, audit trail 22 fitur, serta pencocokan actual backtest."],
                ["evaluate_early_warning()", "forecast_df, pollutant, quantiles", "Menghasilkan ringkasan puncak polutan, jam puncak, puncak kemacetan, status Early Warning, dan teks rekomendasi aksi."],
            ],
            [2400, 2900, 4060],
        ),

        _p_heading("6. Panduan Penggunaan & Pengujian (Testing)", 1),
        _p_heading("6.1. Langkah Penggunaan pada Dashboard Web", 2),
        _p_bullet("Langkah 1: ", "Jalankan container Docker (make up) dan buka browser ke http://localhost:8501."),
        _p_bullet("Langkah 2: ", "Di sidebar kiri, pilih Stasiun AQMS (misal Bundaran_HI) dan Waktu demonstrasi (t0), lalu klik menu AI Forecast."),
        _p_bullet("Langkah 3: ", "Pilih Polutan Utama (PM2.5, PM10, NO2, SO2, CO, atau O3), atur slider Horizon Forecast (1–6 Jam), dan pilih Skenario Pantauan Traffic."),
        _p_bullet("Langkah 4: ", "Analisis 4 Kartu KPI, banner Rekomendasi Operasional, Grafik Dual-Axis (History 12h + Forecast Baseline vs Skenario + Bar Congestion %), Tabel 6 Polutan, dan Grafik Sensitivitas 6 Polutan."),
        _p_bullet("Langkah 5 (Backtest Historis): ", "Pilih Waktu demonstrasi beberapa jam sebelum tanggal akhir dataset untuk melihat titik berlian hijau Actual Observed (Backtest) beserta nilai akurasi MAE dan RMSE rollout secara otomatis."),
        _p_bullet("Langkah 6 (Audit Trail): ", "Buka expander Input Audit Trail di bagian bawah untuk memverifikasi seluruh 22 nilai fitur input Transformer pada setiap langkah t+1h hingga t+6h."),

        _p_heading("6.2. Pengujian Otomatis via Terminal Docker", 2),
        _p_body("Untuk menguji engine forecasting 1–6 jam secara langsung dari terminal container Docker:"),
        _p_code([
            "docker compose exec app python -c \"",
            "from src.data_service import load_data, station_rows, historical_quantiles",
            "from src.transformer_numpy import TransformerNumpyEngine",
            "from src.forecast_service import forecast_traffic_air_1_to_6h, evaluate_early_warning",
            "df = load_data('data/AQI_Jakarta_2024_operational.csv')",
            "sdf = station_rows(df, 'Bundaran_HI')",
            "eng = TransformerNumpyEngine('model/best_model_Transformer.weights.h5')",
            "q = historical_quantiles(df)",
            "res = forecast_traffic_air_1_to_6h(eng, sdf, sdf.iloc[-10], q, horizon=6, speed_delta_pct=-30, congestion_delta_pct=40)",
            "print(res['forecast_df'][['lead_label','forecast_dt','Speed_kmh','Congestion_pct','PM2.5','PM2.5_baseline','PM2.5_delta']])",
            "print('Status:', evaluate_early_warning(res['forecast_df'], 'PM2.5', q)['status'])",
            "\"",
        ]),
    ]

    sect_pr = (
        '<w:sectPr>'
        '<w:headerReference w:type="default" r:id="rId1"/>'
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1080" w:right="1260" w:bottom="1080" w:left="1260" w:header="540" w:footer="540" w:gutter="0"/>'
        '</w:sectPr>'
    )

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{''.join(parts)}{sect_pr}</w:body>"
        "</w:document>"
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
        "<w:t>AI AIR-JAK • Dokumentasi Modul AI Forecast (1–6 Jam)</w:t></w:r></w:p></w:hdr>"
    )

    footer_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{W_NS}">'
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{TEXT_MUTED}"/><w:sz w:val="16"/></w:rPr>'
        "<w:t xml:space=\"preserve\">AI AIR-JAK — Explainable Urban Air Quality Forecasting for Jakarta   |   Halaman </w:t></w:r>"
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

    print(f"Generated Word document: {out_path} ({out_path.stat().st_size} bytes)")
    return out_path


if __name__ == "__main__":
    generate_docx()
