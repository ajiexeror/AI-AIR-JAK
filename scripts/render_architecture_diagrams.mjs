#!/usr/bin/env node
/**
 * Render publication-grade high-DPI PNG diagrams for AI AIR-JAK:
 *   1. docs/diagrams/architecture_end_to_end.png
 *   2. docs/diagrams/flow_dishub_tomtom_lidar.png
 *
 * Zero external npm dependencies; uses local headless Chrome to render crisp @2x vector SVG/HTML.
 */

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BASE_DIR = path.resolve(__dirname, "..");
const OUT_DIR = path.join(BASE_DIR, "docs", "diagrams");
fs.mkdirSync(OUT_DIR, { recursive: true });

const CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const COMMON_CSS = `
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    background: #ffffff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    color: #0f172a;
    -webkit-font-smoothing: antialiased;
  }
  .canvas {
    width: 100%;
    height: 100%;
    padding: 26px 32px 24px 32px;
    background: #f8fafc;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .banner {
    background: linear-gradient(135deg, #0f2f38 0%, #163d47 60%, #1d7a74 100%);
    color: #ffffff;
    border-radius: 14px;
    padding: 18px 26px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    box-shadow: 0 4px 14px rgba(22, 61, 71, 0.16);
  }
  .banner-kicker {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.4px;
    text-transform: uppercase;
    color: #99f6e4;
    margin-bottom: 4px;
  }
  .banner-title {
    font-size: 24px;
    font-weight: 800;
    letter-spacing: -0.3px;
    line-height: 1.2;
  }
  .banner-sub {
    font-size: 13px;
    color: #cbd5e1;
    margin-top: 4px;
  }
  .banner-pill {
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(153, 246, 228, 0.35);
    color: #ecfeff;
    padding: 8px 14px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
  }
  .layer {
    border-radius: 12px;
    padding: 12px 16px 14px 16px;
    border: 1.5px solid #cbd5e1;
    background: #ffffff;
    position: relative;
  }
  .layer-hdr {
    display: flex;
    align-items: center;
    gap: 9px;
    margin-bottom: 10px;
  }
  .step-num {
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 800;
    color: #ffffff;
    flex-shrink: 0;
  }
  .layer-title {
    font-size: 13.5px;
    font-weight: 800;
    letter-spacing: 0.3px;
    text-transform: uppercase;
  }
  .layer-tag {
    margin-left: auto;
    font-size: 11px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 999px;
    background: #f1f5f9;
    color: #475569;
  }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1.55fr; gap: 12px; }
  .card {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    padding: 11px 13px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }
  .card-title {
    font-size: 13.5px;
    font-weight: 750;
    color: #0f172a;
    margin-bottom: 4px;
  }
  .card-sub {
    font-size: 11.5px;
    color: #475569;
    line-height: 1.42;
  }
  .mono {
    font-family: "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
    font-size: 11px;
    background: #eef2f6;
    color: #163d47;
    padding: 1px 5px;
    border-radius: 4px;
    font-weight: 600;
  }
  .badges { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
  .badge {
    font-size: 10.5px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    background: #e6f4f1;
    color: #163d47;
    border: 1px solid #b8ded7;
  }
  .badge-amber { background: #fef3c7; color: #92400e; border-color: #fcd34d; }
  .badge-blue  { background: #e0f2fe; color: #075985; border-color: #7dd3fc; }
  .badge-purple{ background: #f3e8ff; color: #6b21a8; border-color: #d8b4fe; }
  .badge-red   { background: #fee2e2; color: #991b1b; border-color: #fca5a5; }
  .arrow-row {
    display: flex;
    justify-content: space-around;
    align-items: center;
    height: 18px;
    margin: -6px 0;
  }
  .footer {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    color: #64748b;
    padding: 0 4px;
    margin-top: auto;
  }
`;

const DOWN_ARROW_SVG = `
  <svg width="24" height="22" viewBox="0 0 24 22" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M12 1V17" stroke="#1d7a74" stroke-width="2.6" stroke-linecap="round"/>
    <path d="M6.5 12.5L12 18.5L17.5 12.5" stroke="#1d7a74" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>
`;

function buildEndToEndHtml() {
  return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8"/>
<style>
  ${COMMON_CSS}
  html, body { width: 1600px; height: 1140px; overflow: hidden; }
  .l-input  { background: #f0f9ff; border-color: #7dd3fc; }
  .l-etl    { background: #f0fdfa; border-color: #5eead4; }
  .l-store  { background: #fffbeb; border-color: #fcd34d; }
  .l-ai     { background: #faf5ff; border-color: #d8b4fe; }
  .l-output { background: #ecfdf5; border-color: #6ee7b7; }
</style>
</head>
<body>
<div class="canvas">
  <div class="banner">
    <div>
      <div class="banner-kicker">Arsitektur Sistem End-to-End • AI AIR-JAK</div>
      <div class="banner-title">Alur Proses Data: Input → ETL → Storage → AI/XAI → Output SaaS</div>
      <div class="banner-sub">Explainable Urban Air Quality Intelligence &amp; Decision Support Platform — 5 Stasiun AQMS DKI Jakarta</div>
    </div>
    <div class="banner-pill">Docker • PostgreSQL 16 • FastAPI • Streamlit</div>
  </div>

  <!-- LAYER 1: INPUT -->
  <div class="layer l-input">
    <div class="layer-hdr">
      <span class="step-num" style="background:#0284c7;">1</span>
      <span class="layer-title" style="color:#075985;">Input — 4 Sumber Data Eksternal</span>
      <span class="layer-tag">Meteorologi • Traffic • Volume Kendaraan • Polutan Udara</span>
    </div>
    <div class="grid-4">
      <div class="card" style="border-left:4px solid #0284c7;">
        <div class="card-title">ERA5 Copernicus CDS API</div>
        <div class="card-sub">Data meteorologi historis/reanalisis format NetCDF (<span class="mono">.nc</span>, UTC): suhu, kelembapan, angin, tekanan, radiasi surya, BLH.</div>
        <div class="badges"><span class="badge badge-blue">Live CDS API</span><span class="badge badge-blue">UTC</span></div>
      </div>
      <div class="card" style="border-left:4px solid #d97706;">
        <div class="card-title">TomTom Area Analysis</div>
        <div class="card-sub">GeoJSON buffer 2 km di 5 SPKU Jakarta (<span class="mono">timedData.hourly</span>): kecepatan, free-flow, congestion %, travel time, distance driven.</div>
        <div class="badges"><span class="badge badge-amber">GeoJSON 2 km</span><span class="badge badge-amber">5 SPKU WIB</span></div>
      </div>
      <div class="card" style="border-left:4px solid #0d9488;">
        <div class="card-title">Dishub DKI Sensor LIDAR</div>
        <div class="card-sub">API SPLL Murata25 (JWT Bearer 7 hari): 81 titik sensor (<span class="mono">location_code</span>), kecepatan, volume total, mobil, motor, bus/truk, SMP.</div>
        <div class="badges"><span class="badge">81 Sensor LIDAR</span><span class="badge">UTC → WIB</span></div>
      </div>
      <div class="card" style="border-left:4px solid #16a34a;">
        <div class="card-title">AQMS DLH DKI / KLHK</div>
        <div class="card-sub">Observasi 6 polutan per jam (<span class="mono">PM10</span>, <span class="mono">PM2.5</span>, <span class="mono">SO2</span>, <span class="mono">CO</span>, <span class="mono">O3</span>, <span class="mono">NO2</span>) di 5 stasiun SPKU Jakarta.</div>
        <div class="badges"><span class="badge">6 Polutan</span><span class="badge">5 Stasiun</span></div>
      </div>
    </div>
  </div>

  <div class="arrow-row">${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}</div>

  <!-- LAYER 2: ETL -->
  <div class="layer l-etl">
    <div class="layer-hdr">
      <span class="step-num" style="background:#0d9488;">2</span>
      <span class="layer-title" style="color:#115e59;">ETL &amp; Harmonisasi Spasial-Temporal</span>
      <span class="layer-tag">Folder: etl/ &amp; api/</span>
    </div>
    <div class="grid-4">
      <div class="card">
        <div class="card-title"><span class="mono">fetch_era5.py</span></div>
        <div class="card-sub">Ekstrak ZIP-NetCDF multi-stream, interpolasi bilinear ke 5 koordinat AQMS, konversi UTC → WIB.</div>
      </div>
      <div class="card">
        <div class="card-title"><span class="mono">load_dishub_tomtom.py</span></div>
        <div class="card-sub">Parse TomTom GeoJSON 5 SPKU &amp; 81 sensor LIDAR, standarisasi timestamp WIB, gabung nearest-timeframe.</div>
      </div>
      <div class="card">
        <div class="card-title"><span class="mono">ingest_aqms_dishub.py</span></div>
        <div class="card-sub">Tarik API Dishub LIDAR (auto-refresh JWT saat 401) &amp; DLH/KLHK AQMS, simpan arsip raw &amp; CSV.</div>
      </div>
      <div class="card" style="background:#e6f4f1; border-color:#1d7a74;">
        <div class="card-title"><span class="mono">merge_to_postgres.py</span></div>
        <div class="card-sub">Join 4 sumber pada <span class="mono">(station_id, observed_at)</span>, hitung <strong>22 fitur riset + lag-1</strong>, upsert ke DB.</div>
      </div>
    </div>
  </div>

  <div class="arrow-row">${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}</div>

  <!-- LAYER 3: STORAGE -->
  <div class="layer l-store">
    <div class="layer-hdr">
      <span class="step-num" style="background:#d97706;">3</span>
      <span class="layer-title" style="color:#92400e;">Penyimpanan Data (Dual Backend: CSV Fast-Mode &amp; PostgreSQL 16)</span>
      <span class="layer-tag">Switch via .env → DATA_BACKEND=csv | postgres</span>
    </div>
    <div class="grid-2">
      <div class="card">
        <div class="card-title">Staging &amp; Snapshot File Terstandar</div>
        <div class="card-sub">Format nama <span class="mono">SourceNameData_yyyymmdd_HH24miSS</span> di <span class="mono">data/sources/{era5,tomtom,aqms,dishub}/</span> &amp; <span class="mono">data/processed/</span> + dataset operasional CSV.</div>
        <div class="badges"><span class="badge badge-amber">Audit Trail File</span><span class="badge badge-amber">Streamlit Cloud Ready</span></div>
      </div>
      <div class="card">
        <div class="card-title">PostgreSQL 16 (<span class="mono">jakair_db</span> — 17 Tabel Terstruktur)</div>
        <div class="card-sub">
          <strong>Traffic &amp; Observasi:</strong> <span class="mono">aqms_stations</span> • <span class="mono">dishub_lidar_hourly</span> (1.928) • <span class="mono">tomtom_traffic_hourly</span> (120) • <span class="mono">combined_traffic_hourly</span> (120) • <span class="mono">hourly_observations</span>.<br/>
          <strong>AI, XAI &amp; SaaS:</strong> <span class="mono">model_registry</span> • <span class="mono">model_predictions</span> • <span class="mono">shap_feature_importance</span> • <span class="mono">pcmci_causal_summary</span> • <span class="mono">saas_tenants</span>.
        </div>
      </div>
    </div>
  </div>

  <div class="arrow-row">${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}</div>

  <!-- LAYER 4: AI ENGINE -->
  <div class="layer l-ai">
    <div class="layer-hdr">
      <span class="step-num" style="background:#7c3aed;">4</span>
      <span class="layer-title" style="color:#5b21b6;">AI Modeling, Spatial Dispersion &amp; Explainability Engine</span>
      <span class="layer-tag">Folder: src/ &amp; model/</span>
    </div>
    <div class="grid-4">
      <div class="card" style="border-left:4px solid #7c3aed;">
        <div class="card-title">GAT-BiLSTM-AT Engine</div>
        <div class="card-sub">6 model independen per polutan dengan <em>Spatial Graph Attention</em> antar 5 stasiun (<span class="mono">Macro R² = 0.9195</span>).</div>
        <div class="badges"><span class="badge badge-purple">Per-Pollutant</span><span class="badge badge-purple">Artifact / PyTorch</span></div>
      </div>
      <div class="card" style="border-left:4px solid #2563eb;">
        <div class="card-title">Transformer &amp; Rollout 1–6h</div>
        <div class="card-sub">Prediksi multi-polutan 22 fitur + rollout rekursif <strong>t+1h s/d t+6h</strong> dengan 5 skenario traffic &amp; pita ketidakpastian.</div>
        <div class="badges"><span class="badge badge-blue">What-If Traffic</span><span class="badge badge-blue">Backtest</span></div>
      </div>
      <div class="card" style="border-left:4px solid #ea580c;">
        <div class="card-title">Spatial Dispersion Engine</div>
        <div class="card-sub">Model sebaran polutan jam sama berbasis koridor jalan 2 km: <strong>Gaussian Corridor Plume + IDW</strong> &amp; ring konsentris.</div>
        <div class="badges"><span class="badge badge-amber">GIS Contour</span><span class="badge badge-amber">2–5 km</span></div>
      </div>
      <div class="card" style="border-left:4px solid #0d9488;">
        <div class="card-title">XAI (SHAP) &amp; Causal (PCMCI)</div>
        <div class="card-sub"><strong>Grouped Signed-SHAP</strong> (besaran &amp; arah kontribusi fitur) + <strong>PCMCI lag-1</strong> (signifikansi kondisional).</div>
        <div class="badges"><span class="badge">Transparansi AI</span><span class="badge">Audit Kebijakan</span></div>
      </div>
    </div>
  </div>

  <div class="arrow-row">${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}${DOWN_ARROW_SVG}</div>

  <!-- LAYER 5: OUTPUT -->
  <div class="layer l-output">
    <div class="layer-hdr">
      <span class="step-num" style="background:#163d47;">5</span>
      <span class="layer-title" style="color:#163d47;">Output — Platform SaaS, Peringatan Dini &amp; REST API Gateway</span>
      <span class="layer-tag">Pemprov DKI • DLH DKI • Dishub DKI • Riset</span>
    </div>
    <div class="grid-3">
      <div class="card" style="border-top:3px solid #163d47;">
        <div class="card-title">Dashboard Streamlit SaaS (6 Menu)</div>
        <div class="card-sub">1. Map &amp; Overview • 2. Spatial Analysis • 3. AI Forecast (1–6h) • 4. Info Hub (SHAP) • 5. Causal / PCMCI • 6. Workspace &amp; API.</div>
      </div>
      <div class="card" style="border-top:3px solid #dc2626;">
        <div class="card-title">Early Warning &amp; Decision Support</div>
        <div class="card-sub">Status otomatis <strong>AMAN / NORMAL / WASPADA / SIAGA</strong>, rekomendasi rekayasa ATCS Dishub &amp; peringatan publik DLH DKI.</div>
      </div>
      <div class="card" style="border-top:3px solid #1d7a74;">
        <div class="card-title">FastAPI Gateway (:8000) &amp; Export</div>
        <div class="card-sub">12 endpoint REST (<span class="mono">/api/v1/*</span>), Swagger UI (<span class="mono">/docs</span>), guard <span class="mono">X-API-Key</span>, dan unduh laporan CSV siap rapat.</div>
      </div>
    </div>
  </div>

  <div class="footer">
    <span>AI AIR-JAK Platform • Arsitektur Data, ETL, AI &amp; SaaS</span>
    <span>5 Stasiun AQMS DKI Jakarta • 6 Polutan (PM10, PM2.5, SO2, CO, O3, NO2) • WIB (Asia/Jakarta)</span>
  </div>
</div>
</body>
</html>`;
}

function buildDishubTomTomFlowHtml() {
  return `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8"/>
<style>
  ${COMMON_CSS}
  html, body { width: 1680px; height: 900px; overflow: hidden; }
  .flow-wrap {
    position: relative;
    flex: 1;
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 14px;
    overflow: hidden;
  }
  .node {
    position: absolute;
    background: #ffffff;
    border-radius: 11px;
    padding: 12px 14px;
    border: 1.8px solid #cbd5e1;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.06);
  }
  .node-kicker {
    font-size: 10px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    margin-bottom: 3px;
  }
  .node-title {
    font-size: 13.5px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 5px;
    line-height: 1.25;
  }
  .node-body {
    font-size: 11.3px;
    color: #334155;
    line-height: 1.44;
  }
  .n-dishub { border-color: #0d9488; background: #f0fdfa; }
  .n-dishub .node-kicker { color: #0f766e; }
  .n-tomtom { border-color: #d97706; background: #fffbeb; }
  .n-tomtom .node-kicker { color: #b45309; }
  .n-rawdb  { border-color: #64748b; background: #f8fafc; border-style: dashed; }
  .n-rawdb .node-kicker { color: #475569; }
  .n-merge  { border-color: #163d47; background: linear-gradient(180deg, #163d47 0%, #1d5762 100%); color: #ffffff; }
  .n-merge .node-kicker { color: #99f6e4; }
  .n-merge .node-title  { color: #ffffff; font-size: 15px; }
  .n-merge .node-body   { color: #e2e8f0; }
  .n-merge .mono        { background: rgba(255,255,255,0.16); color: #ffffff; }
  .n-out    { border-color: #15803d; background: #f0fdf4; }
  .n-out .node-kicker   { color: #166534; }
  .lane-lbl {
    position: absolute;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    padding: 4px 10px;
    border-radius: 6px;
  }
  .stat-strip {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }
  .stat-box {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 10px;
    padding: 10px 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .stat-lbl { font-size: 11px; font-weight: 700; color: #64748b; text-transform: uppercase; }
  .stat-val { font-size: 18px; font-weight: 800; color: #163d47; margin-top: 2px; }
  .stat-note { font-size: 11px; color: #0f766e; font-weight: 600; }
</style>
</head>
<body>
<div class="canvas">
  <div class="banner">
    <div>
      <div class="banner-kicker">Detail ETL Pipeline • etl/load_dishub_tomtom.py</div>
      <div class="banner-title">Flow Penggabungan Data Traffic: Dishub DKI Sensor LIDAR + TomTom GeoJSON</div>
      <div class="banner-sub">Harmonisasi UTC → WIB, Agregasi 81 Titik LIDAR, Nearest-Timeframe Join (<span style="color:#99f6e4;font-weight:700;">merge_asof</span>), dan Upsert PostgreSQL — Data 21 Desember 2026</div>
    </div>
    <div class="banner-pill">Exact Match: 120 / 120 Baris (0 Menit)</div>
  </div>

  <!-- MAIN FLOW DIAGRAM -->
  <div class="flow-wrap">
    <!-- Subtle lane background bands -->
    <div style="position:absolute; left:14px; top:14px; width:835px; height:305px; background:rgba(240,253,250,0.55); border:1px solid #ccfbf1; border-radius:10px;"></div>
    <div style="position:absolute; left:14px; top:332px; width:835px; height:290px; background:rgba(255,251,235,0.55); border:1px solid #fef3c7; border-radius:10px;"></div>

    <div class="lane-lbl" style="left:26px; top:22px; background:#ccfbf1; color:#115e59;">Jalur A — Dishub DKI Sensor LIDAR (SPLL Murata25)</div>
    <div class="lane-lbl" style="left:26px; top:340px; background:#fef3c7; color:#92400e;">Jalur B — TomTom Area Analysis (Buffer 2 km • 5 SPKU)</div>

    <!-- SVG ARROWS LAYER -->
    <svg width="1616" height="636" viewBox="0 0 1616 636" style="position:absolute; inset:0; pointer-events:none;">
      <defs>
        <marker id="arrTeal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#0d9488"/>
        </marker>
        <marker id="arrAmber" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#d97706"/>
        </marker>
        <marker id="arrDark" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#163d47"/>
        </marker>
        <marker id="arrGray" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b"/>
        </marker>
      </defs>

      <!-- Dishub Lane arrows -->
      <path d="M 282 118 L 320 118" stroke="#0d9488" stroke-width="2.6" fill="none" marker-end="url(#arrTeal)"/>
      <path d="M 556 118 L 594 118" stroke="#0d9488" stroke-width="2.6" fill="none" marker-end="url(#arrTeal)"/>
      <!-- Branch to Dishub Raw DB -->
      <path d="M 438 182 L 438 214" stroke="#64748b" stroke-width="2.2" stroke-dasharray="5,4" fill="none" marker-end="url(#arrGray)"/>

      <!-- TomTom Lane arrows -->
      <path d="M 282 436 L 320 436" stroke="#d97706" stroke-width="2.6" fill="none" marker-end="url(#arrAmber)"/>
      <!-- Branch to TomTom Raw DB -->
      <path d="M 438 500 L 438 522" stroke="#64748b" stroke-width="2.2" stroke-dasharray="5,4" fill="none" marker-end="url(#arrGray)"/>

      <!-- Converge into Merge Engine -->
      <path d="M 832 118 C 875 118, 868 272, 902 272" stroke="#0d9488" stroke-width="3" fill="none" marker-end="url(#arrTeal)"/>
      <path d="M 556 436 C 745 436, 845 362, 902 362" stroke="#d97706" stroke-width="3" fill="none" marker-end="url(#arrAmber)"/>

      <!-- Merge Engine to 3 Outputs -->
      <path d="M 1196 250 C 1235 250, 1232 112, 1272 112" stroke="#163d47" stroke-width="2.8" fill="none" marker-end="url(#arrDark)"/>
      <path d="M 1196 318 L 1272 318" stroke="#163d47" stroke-width="2.8" fill="none" marker-end="url(#arrDark)"/>
      <path d="M 1196 385 C 1235 385, 1232 522, 1272 522" stroke="#163d47" stroke-width="2.8" fill="none" marker-end="url(#arrDark)"/>
    </svg>

    <!-- JALUR A: DISHUB NODES -->
    <div class="node n-dishub" style="left:28px; top:54px; width:254px; height:158px;">
      <div class="node-kicker">1A. Input API / JSON</div>
      <div class="node-title">Dishub LIDAR JSON</div>
      <div class="node-body">
        81 sensor × 24 jam = <strong>1.928 baris</strong>.<br/>
        Kolom: <span class="mono">location_code</span>, <span class="mono">ts1h</span> (UTC), <span class="mono">kecepatan</span>, <span class="mono">vol_knd</span>, <span class="mono">vol_mobil</span>, <span class="mono">vol_motor</span>, <span class="mono">vol_bustruk</span>, <span class="mono">vol_smp</span>.
      </div>
    </div>

    <div class="node n-dishub" style="left:322px; top:54px; width:234px; height:128px;">
      <div class="node-kicker">2A. Harmonisasi Waktu</div>
      <div class="node-title">Konversi UTC → WIB</div>
      <div class="node-body">
        <span class="mono">ts1h</span> UTC dikonversi ke zona <strong>Asia/Jakarta (WIB)</strong> lalu di-<em>floor</em> ke jam utuh (<span class="mono">00:00–23:00</span>) + dedup per sensor.
      </div>
    </div>

    <div class="node n-rawdb" style="left:322px; top:208px; width:234px; height:102px;">
      <div class="node-kicker">Raw Table PostgreSQL</div>
      <div class="node-title"><span class="mono">dishub_lidar_hourly</span></div>
      <div class="node-body"><strong>1.928 baris</strong> • PK unik<br/><span class="mono">(location_code, observed_at)</span>.</div>
    </div>

    <div class="node n-dishub" style="left:596px; top:54px; width:236px; height:166px;">
      <div class="node-kicker">3A. Agregasi per Jam WIB</div>
      <div class="node-title">Citywide Hourly Profile</div>
      <div class="node-body">
        Karena belum ada koordinat <span class="mono">idn_*</span>, 81 sensor diagregasi per jam WIB → <strong>24 baris</strong>:<br/>
        <span class="mono">dishub_avg_speed_kmh</span>, <span class="mono">dishub_avg_vol_knd</span>, <span class="mono">total_vol</span>, <span class="mono">sensor_count</span>.
      </div>
    </div>

    <!-- JALUR B: TOMTOM NODES -->
    <div class="node n-tomtom" style="left:28px; top:374px; width:254px; height:146px;">
      <div class="node-kicker">1B. Input GeoJSON 2 km</div>
      <div class="node-title">TomTom Area Analysis</div>
      <div class="node-body">
        5 SPKU × 24 jam = <strong>120 baris</strong>.<br/>
        Dari <span class="mono">timedData.hourly</span> (WIB):<br/>
        <span class="mono">v</span> (speed), <span class="mono">fv</span> (free-flow), <span class="mono">c</span> (congestion %), <span class="mono">t</span>, <span class="mono">s</span>, <span class="mono">l</span>.
      </div>
    </div>

    <div class="node n-tomtom" style="left:322px; top:374px; width:234px; height:128px;">
      <div class="node-kicker">2B. Mapping Stasiun</div>
      <div class="node-title">5 SPKU → station_id</div>
      <div class="node-body">
        Normalisasi nama SPKU ke master <span class="mono">aqms_stations</span>: Bundaran_HI, Kebun_Jeruk, Kelapa_Gading, Jagakarsa, Lubang_Buaya.
      </div>
    </div>

    <div class="node n-rawdb" style="left:322px; top:520px; width:234px; height:94px;">
      <div class="node-kicker">Raw Table PostgreSQL</div>
      <div class="node-title"><span class="mono">tomtom_traffic_hourly</span></div>
      <div class="node-body"><strong>120 baris</strong> • PK unik<br/><span class="mono">(station_name, observed_at)</span>.</div>
    </div>

    <!-- CENTER: NEAREST TIMEFRAME MERGE -->
    <div class="node n-merge" style="left:904px; top:172px; width:292px; height:294px;">
      <div class="node-kicker">4. Engine Penggabungan</div>
      <div class="node-title">Nearest-Timeframe Join (merge_asof)</div>
      <div class="node-body" style="margin-top:8px;">
        Menggabungkan tiap baris TomTom (<span class="mono">station_id, observed_at</span>) ke agregat Dishub LIDAR dengan timeframe terdekat:<br/><br/>
        • Metode: <span class="mono">pd.merge_asof</span><br/>
        • Arah: <span class="mono">direction="nearest"</span><br/>
        • Toleransi: <span class="mono">± 2 jam</span><br/>
        • Audit: <span class="mono">dishub_matched_at</span> &amp; <span class="mono">time_diff_minutes</span><br/>
        • Metrik lintas sumber:<br/>&nbsp;&nbsp;<span class="mono">speed_delta = TomTom − Dishub</span>
      </div>
    </div>

    <!-- RIGHT: 3 OUTPUT CARDS -->
    <div class="node n-out" style="left:1274px; top:32px; width:316px; height:164px;">
      <div class="node-kicker">5A. Tabel Gabungan Utama (DB)</div>
      <div class="node-title"><span class="mono">combined_traffic_hourly</span></div>
      <div class="node-body">
        <strong>120 baris</strong> (5 stasiun × 24 jam) memuat metrik TomTom 2 km + agregat 81 sensor Dishub + selisih waktu (<span class="mono">0 menit</span>) &amp; <span class="mono">speed_delta</span>.<br/>
        Siap di-query langsung untuk analisis &amp; BI.
      </div>
    </div>

    <div class="node n-out" style="left:1274px; top:226px; width:316px; height:174px;">
      <div class="node-kicker">5B. Feed ke Tabel AI (DB)</div>
      <div class="node-title">UPSERT <span class="mono">hourly_observations</span></div>
      <div class="node-body">
        Hitung fitur kronologis <span class="mono">speed_lag_1</span> &amp; <span class="mono">congestion_level_lag_1</span> per stasiun, lalu <strong>UPSERT 120 baris</strong> kolom <span class="mono">speed</span>, <span class="mono">congestion_level</span>, dan <span class="mono">vehicle_number</span> ke tabel utama model AI.
      </div>
    </div>

    <div class="node n-out" style="left:1274px; top:430px; width:316px; height:174px;">
      <div class="node-kicker">5C. Arsip Snapshot CSV</div>
      <div class="node-title">File Terstandar Siap Ekspor</div>
      <div class="node-body">
        • <span class="mono">data/sources/dishub/DishubData_*.csv</span><br/>
        • <span class="mono">data/sources/tomtom/TomTomData_*.csv</span><br/>
        • <span class="mono">data/processed/CombinedTraffic_*.csv</span><br/>
        <em>(Siap upgrade ke Spatial Join saat master koordinat LIDAR tersedia.)</em>
      </div>
    </div>
  </div>

  <!-- BOTTOM VERIFICATION METRIC STRIP -->
  <div class="stat-strip">
    <div class="stat-box">
      <div><div class="stat-lbl">Dishub LIDAR Raw</div><div class="stat-val">1.928 baris</div></div>
      <div class="stat-note">81 Sensor × 24h</div>
    </div>
    <div class="stat-box">
      <div><div class="stat-lbl">TomTom 2 km Buffer</div><div class="stat-val">120 baris</div></div>
      <div class="stat-note">5 SPKU × 24h</div>
    </div>
    <div class="stat-box">
      <div><div class="stat-lbl">Akurasi Timeframe Join</div><div class="stat-val">100% Exact</div></div>
      <div class="stat-note">Δ Waktu = 0,0 mnt</div>
    </div>
    <div class="stat-box">
      <div><div class="stat-lbl">Puncak Macet (21 Des)</div><div class="stat-val">Bundaran HI</div></div>
      <div class="stat-note">17:00 • 9,3 km/h (217,5%)</div>
    </div>
  </div>
</div>
</body>
</html>`;
}

function renderHtmlToPng(htmlContent, outPngPath, width, height) {
  const tmpHtml = `/tmp/airjak_diag_${Date.now()}_${Math.random().toString(36).slice(2)}.html`;
  const userDataDir = `/tmp/chrome-diag-${Date.now()}_${Math.random().toString(36).slice(2)}`;
  fs.mkdirSync(userDataDir, { recursive: true });
  fs.writeFileSync(tmpHtml, htmlContent, "utf-8");

  try {
    execFileSync(
      CHROME_BIN,
      [
        "--headless",
        `--user-data-dir=${userDataDir}`,
        `--window-size=${width},${height}`,
        "--force-device-scale-factor=2",
        "--hide-scrollbars",
        "--no-first-run",
        "--no-default-browser-check",
        `--screenshot=${outPngPath}`,
        `file://${tmpHtml}`,
      ],
      { stdio: "pipe", timeout: 45000 }
    );
    const kb = Math.round(fs.statSync(outPngPath).size / 1024);
    console.log(`Rendered ${outPngPath} (${kb} KB)`);
  } finally {
    try { fs.rmSync(tmpHtml, { force: true }); } catch {}
    try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
  }
}

renderHtmlToPng(
  buildEndToEndHtml(),
  path.join(OUT_DIR, "architecture_end_to_end.png"),
  1600,
  1140
);
renderHtmlToPng(
  buildDishubTomTomFlowHtml(),
  path.join(OUT_DIR, "flow_dishub_tomtom_lidar.png"),
  1680,
  900
);
