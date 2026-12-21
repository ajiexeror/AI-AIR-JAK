
from pathlib import Path
import importlib
import inspect
import sys
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
importlib.invalidate_caches()

from src.transformer_numpy import TransformerNumpyEngine, FEATURES, POLLUTANTS
from src.data_service import load_data, station_rows, feature_row, historical_quantiles, relative_risk
from src.traffic_corridors import AQMS_CORRIDORS, build_2km_traffic_corridors, build_diurnal_traffic_profile
from src.spatial_analysis import (
    GIS_TRAFFIC_COLORSCALE,
    get_same_hour_station_snapshot,
    build_traffic_driven_spatial_surface,
    build_traffic_dispersion_polygons,
    polygons_df_to_geojson,
    build_concentric_ring_analysis,
    build_interstation_distance_matrix,
)
from src.forecast_service import (
    TRAFFIC_SCENARIOS,
    load_pollutant_rmse,
    forecast_traffic_air_1_to_6h,
    evaluate_early_warning,
)
from src.gat_bilstm_adapter import (
    get_gat_bilstm_status,
    load_gat_bilstm_service,
    predict_six_pollutants,
    get_grouped_shap,
    get_gat_metrics,
)

st.set_page_config(
    page_title="AI AIR-JAK",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- Style (Air Aware Deep-Teal Theme + Poppins) ----------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');

:root {
  --brand: #163d47;
  --brand-dark: #102e36;
  --brand-accent: #1d7a74;
  --bg-main: #f4f7f9;
  --card-bg: #ffffff;
  --border: #cbd5e1;
  --ink: #1e293b;
}

html, body, [class*="css"], .stApp {
  font-family: 'Poppins', sans-serif !important;
  background-color: var(--bg-main) !important;
  color: var(--ink) !important;
}

/* Top header bar */
[data-testid="stHeader"] {
  background-color: var(--bg-main) !important;
  color: var(--ink) !important;
}

/* Force dark readable text in main area (Streamlit 1.36+ uses stMain) */
[data-testid="stMain"],
[data-testid="stMain"] .block-container,
[data-testid="stMain"] [data-testid="stWidgetLabel"],
[data-testid="stMain"] [data-testid="stWidgetLabel"] *,
[data-testid="stMain"] [data-testid="stRadio"] label,
[data-testid="stMain"] [data-testid="stRadio"] p,
[data-testid="stMain"] [data-testid="stRadio"] div,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] span,
[data-testid="stMain"] [data-testid="stMetricLabel"] *,
[data-testid="stMain"] [data-testid="stMetricValue"] *,
[data-testid="stMain"] [data-testid="stCaptionContainer"] *,
[data-testid="stMain"] h1,
[data-testid="stMain"] h2,
[data-testid="stMain"] h3,
[data-testid="stMain"] h4 {
  color: #1e293b !important;
  font-family: 'Poppins', sans-serif !important;
}

/* Light inputs in main area */
[data-testid="stMain"] [data-baseweb="select"] > div,
[data-testid="stMain"] [data-baseweb="input"] > div,
[data-testid="stMain"] [data-baseweb="base-input"],
[data-testid="stMain"] input {
  background-color: #ffffff !important;
  color: #1e293b !important;
  border-color: #cbd5e1 !important;
}
[data-testid="stMain"] [data-baseweb="select"] span,
[data-testid="stMain"] [data-baseweb="select"] svg {
  color: #1e293b !important;
  fill: #1e293b !important;
}

.block-container { padding-top: 1.2rem; padding-bottom: 2rem; }

/* Sidebar Air Aware Style */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #163d47 0%, #102e36 100%) !important;
}
[data-testid="stSidebar"] * {
  color: #f8fafc !important;
  font-family: 'Poppins', sans-serif !important;
}
[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div {
  background-color: rgba(255,255,255,0.12) !important;
  border-color: rgba(255,255,255,0.25) !important;
  color: #ffffff !important;
}

/* Sidebar nav buttons */
[data-testid="stSidebar"] .stButton > button {
  width: 100%;
  text-align: left;
  justify-content: flex-start;
  background: transparent !important;
  border: none !important;
  border-radius: 10px !important;
  padding: 0.65rem 1rem !important;
  font-weight: 500 !important;
  color: #e2e8f0 !important;
  transition: all 0.15s ease;
}
[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(255,255,255,0.12) !important;
  color: #ffffff !important;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  background: #ffffff !important;
  color: #163d47 !important;
  font-weight: 600 !important;
  box-shadow: 0 2px 8px rgba(0,0,0,0.12);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] * {
  color: #163d47 !important;
}

[data-testid="stMain"] .hero {
  border-radius: 14px; padding: 18px 24px; margin-bottom: 16px;
  background: linear-gradient(135deg, #163d47 0%, #1d7a74 100%);
  color: #ffffff !important; box-shadow: 0 6px 20px rgba(22,61,71,0.14);
}
[data-testid="stMain"] .hero h1,
[data-testid="stMain"] .hero p,
[data-testid="stMain"] .hero span,
[data-testid="stMain"] .hero div {
  color: #ffffff !important;
}
[data-testid="stMain"] .hero .badge {
  background: #e6f4f1; color: #163d47 !important;
}
[data-testid="stMain"] [data-testid="stMetricDelta"] svg,
[data-testid="stMain"] [data-testid="stMetricDelta"] div {
  color: #166534 !important;
  fill: #166534 !important;
}
.pollutant-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}
.pollutant-name {
  font-size: 0.82rem;
  font-weight: 600;
  color: #64748b !important;
  margin-bottom: 4px;
}
.pollutant-val {
  font-size: 1.85rem;
  font-weight: 700;
  color: #1e293b !important;
  line-height: 1.2;
  margin-bottom: 8px;
}
.risk-pill {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] .risk-pill.risk-low { background: #dcfce7; color: #166534 !important; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] .risk-pill.risk-moderate { background: #fef3c7; color: #92400e !important; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] .risk-pill.risk-high { background: #ffedd5; color: #9a3412 !important; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] .risk-pill.risk-very-high { background: #f3e8ff; color: #6b21a8 !important; }
.hero h1 { margin:0; font-size:1.85rem; font-weight: 700; }
.hero p { margin:.35rem 0 0 0; opacity:.92; font-size: 0.95rem; }
.card {
  background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px;
  padding: 16px 18px; box-shadow: 0 2px 10px rgba(15,23,42,0.04);
}
.badge {
  display:inline-block; padding:4px 10px; border-radius:99px;
  background:#e6f4f1; color:#163d47 !important; font-weight:700; font-size:.80rem;
}
.small-note { font-size:.84rem; color:#475569 !important; }
</style>
""", unsafe_allow_html=True)

@st.cache_data
def get_data():
    return load_data(BASE/"data"/"AQI_Jakarta_2024_operational.csv")

@st.cache_resource
def get_engine():
    return TransformerNumpyEngine(BASE/"model"/"best_model_Transformer.weights.h5")

@st.cache_resource
def get_gat_service(artifacts_str: str, dataset_str: str = ""):
    ds_path = Path(dataset_str) if dataset_str else None
    return load_gat_bilstm_service(Path(artifacts_str), ds_path)

gat_status = get_gat_bilstm_status(BASE)
df = get_data()
engine = get_engine()
q = historical_quantiles(df)

# Header
st.markdown("""
<div class="hero">
  <h1>AI AIR-JAK</h1>
  <p>Explainable Urban Air Quality Forecasting & Decision Support for Jakarta</p>
</div>
""", unsafe_allow_html=True)

# Sidebar (Air Aware Style)
st.sidebar.markdown("### 🌿 AI AIR-JAK")
if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Dashboard"

nav_items = [
    ("Dashboard", "🗺️  Map & Overview"),
    ("Spatial Distribution", "🌐  Spatial Analysis"),
    ("Forecast & Monitoring", "🤖  AI Forecast"),
    ("Explainable AI", "💡  Info Hub (SHAP)"),
    ("Causal / Lag Analysis", "🔗  Causal / PCMCI"),
    ("System & Evidence", "⚙️  Settings & TKT-6"),
]
for key, label in nav_items:
    btn_type = "primary" if st.session_state["nav_page"] == key else "secondary"
    if st.sidebar.button(label, key=f"nav_{key}", type=btn_type, use_container_width=True):
        st.session_state["nav_page"] = key
        st.rerun()

page = st.session_state["nav_page"]
st.sidebar.markdown("---")

engine_options = ["GAT-BiLSTM-AT (Per-Pollutant)", "Transformer (Multi-Pollutant)"]
default_engine_idx = 0 if gat_status["ready"] else 1
selected_engine = st.sidebar.selectbox("Model Engine", engine_options, index=default_engine_idx)

active_engine = "Transformer"
gat_service = None
gat_pred_meta = None

if selected_engine == "GAT-BiLSTM-AT (Per-Pollutant)":
    if gat_status["ready"]:
        try:
            gat_service = get_gat_service(
                str(gat_status["artifacts_path"]),
                str(gat_status["dataset_path"]) if gat_status["dataset_path"] else "",
            )
            active_engine = "GAT-BiLSTM-AT"
            if gat_status["live_ready"]:
                st.sidebar.success("GAT-BiLSTM-AT aktif (Live PyTorch • 6 model)")
            else:
                st.sidebar.success("GAT-BiLSTM-AT aktif (Artifact ZIP • 6 model)")
                st.sidebar.caption(
                    "Prediksi, Grouped SHAP & metrik dibaca langsung dari artifact ZIP. "
                    "Untuk live PyTorch inference, tambahkan: " + ", ".join(gat_status["missing"])
                )
        except Exception as exc:
            st.sidebar.warning(f"Gagal load GAT-BiLSTM-AT ({exc}). Fallback ke Transformer.")
    else:
        st.sidebar.warning(
            "GAT-BiLSTM-AT belum siap — fallback otomatis ke Transformer.\n\n"
            "Lengkapi:\n- " + "\n- ".join(gat_status["missing"])
        )

role = st.sidebar.selectbox("Mode pengguna", ["Executive", "DLH DKI Jakarta", "Dishub DKI Jakarta", "Validasi TKT 6"])
stations = sorted(df["Station_Name"].dropna().unique().tolist())
station = st.sidebar.selectbox("Stasiun AQMS", stations)

sdf = station_rows(df, station)
dt_opts = sdf["datetime"].dropna().sort_values().tolist()
selected_dt = st.sidebar.selectbox(
    "Waktu demonstrasi",
    dt_opts,
    index=len(dt_opts)-1,
    format_func=lambda x: pd.Timestamp(x).strftime("%d %b %Y • %H:%M")
)
row = sdf[sdf["datetime"] == selected_dt].iloc[-1]
X = feature_row(row)
if active_engine == "GAT-BiLSTM-AT" and gat_service is not None:
    pred, gat_pred_meta = predict_six_pollutants(gat_service, station, target_dt=selected_dt)
else:
    pred = engine.predict_frame(X).iloc[0].to_dict()

# helper
def risk_color(r):
    return {"Low":"#1f8a70","Moderate":"#d9a400","High":"#e76f51","Very High":"#b42318"}.get(r,"#567")

def metric_grid(title="Model estimate"):
    st.subheader(title)
    cols = st.columns(6)
    cls_map = {
        "Low": "risk-low",
        "Moderate": "risk-moderate",
        "High": "risk-high",
        "Very High": "risk-very-high",
    }
    for col, p in zip(cols, POLLUTANTS):
        r = relative_risk(pred[p], q[p])
        pill_cls = cls_map.get(r, "risk-low")
        with col:
            st.markdown(
                f"""
                <div class="pollutant-card">
                  <div class="pollutant-name">{p}</div>
                  <div class="pollutant-val">{pred[p]:.1f}</div>
                  <span class="risk-pill {pill_cls}">{r}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
    st.caption("Risk = relative screening based on historical distribution in the prototype dataset; not an official ISPU classification.")

# ---------------- Dashboard (Air Aware Layout) ----------------
if page == "Dashboard":
    col_left, col_right = st.columns([1.05, 1.15], gap="large")

    with col_left:
        c_loc, c_per = st.columns(2)
        station_opts = ["All Stations"] + stations
        default_idx = station_opts.index(station) if station in station_opts else 0
        with c_loc:
            dash_station = st.selectbox(
                "Showing data for",
                station_opts,
                index=default_idx,
            )

        if dash_station == "All Stations":
            st_df = df.dropna(subset=["datetime"]).sort_values("datetime")
            common_max_d = st_df.groupby("Station_Name")["datetime"].max().min().date()
            default_end = common_max_d
        else:
            st_df = df[df["Station_Name"] == dash_station].dropna(subset=["datetime"]).sort_values("datetime")
            default_end = st_df["datetime"].max().date()

        min_d = st_df["datetime"].min().date()
        max_d = st_df["datetime"].max().date()
        default_start = max(min_d, (pd.Timestamp(default_end) - pd.Timedelta(days=7)).date())
        with c_per:
            date_range = st.date_input(
                "Period of time",
                value=(default_start, default_end),
                min_value=min_d,
                max_value=max_d,
            )

        guideline = st.radio(
            "Air Quality Guideline",
            ["ISPU (KLHK)", "WHO"],
            horizontal=True,
        )
        c_int, c_met = st.columns(2)
        with c_int:
            interval = st.radio("Interval", ["HOURLY", "DAILY"], index=1, horizontal=True)
        with c_met:
            metric_agg = st.radio("Metric", ["AVERAGE", "MAX", "MIN"], index=0, horizontal=True)

        # Filter by date range
        if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
            d_start, d_end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1]) + pd.Timedelta(days=1)
        else:
            d_start, d_end = pd.Timestamp(default_start), pd.Timestamp(default_end) + pd.Timedelta(days=1)

        filt_df = st_df[(st_df["datetime"] >= d_start) & (st_df["datetime"] < d_end)].copy()
        if filt_df.empty:
            filt_df = st_df.tail(168).copy()

        agg_fn = {"AVERAGE": "mean", "MAX": "max", "MIN": "min"}[metric_agg]
        if interval == "DAILY":
            filt_df["period"] = filt_df["datetime"].dt.floor("D")
        else:
            filt_df["period"] = filt_df["datetime"].dt.floor("h")

        plot_df = filt_df.groupby("period", as_index=False)[POLLUTANTS].agg(agg_fn)

        # Guideline thresholds (Green, Orange, Purple bands) for all 6 pollutants
        if guideline == "WHO":
            bands = {
                "PM2.5": [(0, 15), (15, 35), (35, 100)],
                "PM10": [(0, 45), (45, 75), (75, 120)],
                "NO2": [(0, 25), (25, 50), (50, 100)],
                "SO2": [(0, 40), (40, 75), (75, 110)],
                "O3": [(0, 50), (50, 80), (80, 120)],
                "CO": [(0, 15), (15, 35), (35, 80)],
            }
        else:
            bands = {p: [(0, 50), (50, 100), (100, 150)] for p in POLLUTANTS}

        def render_threshold_chart(df_in, col_name, title_prefix):
            y_max = max(bands[col_name][2][1], float(df_in[col_name].max()) * 1.15 if not df_in.empty else 100)
            fig = go.Figure()
            band_colors = [
                "rgba(114, 199, 165, 0.55)",  # Green
                "rgba(240, 185, 122, 0.55)",  # Orange
                "rgba(168, 153, 214, 0.55)",  # Purple
            ]
            for idx, (y0, y1) in enumerate(bands[col_name]):
                top = y_max if idx == 2 else y1
                fig.add_hrect(y0=y0, y1=top, fillcolor=band_colors[idx], line_width=0, layer="below")

            fig.add_trace(
                go.Scatter(
                    x=df_in["period"],
                    y=df_in[col_name],
                    mode="lines+markers",
                    line=dict(color="#1e293b", width=2.2),
                    marker=dict(color="#15803d", size=7, line=dict(color="#ffffff", width=1.5)),
                    name=col_name,
                )
            )
            fig.update_layout(
                title=dict(text=f"{title_prefix} {col_name} Concentration", font=dict(color="#1e293b", size=14)),
                font=dict(color="#1e293b", family="Poppins, sans-serif"),
                height=230,
                margin=dict(l=35, r=15, t=36, b=28),
                paper_bgcolor="#ffffff",
                plot_bgcolor="#ffffff",
                yaxis=dict(range=[0, y_max], showgrid=True, gridcolor="rgba(0,0,0,0.06)", tickfont=dict(color="#475569")),
                xaxis=dict(showgrid=False, tickfont=dict(color="#475569")),
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)

        title_lbl = metric_agg.capitalize()
        render_threshold_chart(plot_df, "PM2.5", title_lbl)
        render_threshold_chart(plot_df, "PM10", title_lbl)

    with col_right:
        st.markdown("### Jakarta AQMS Network Map")
        m_c1, m_c2, m_c3 = st.columns([1.2, 1.0, 0.9])
        with m_c1:
            show_spatial_zones = st.checkbox("Spatial Dispersion Zones", value=True)
        with m_c2:
            show_traffic_2km = st.checkbox("Road Corridors", value=False)
        with m_c3:
            map_pol = st.selectbox("Map Pollutant", POLLUTANTS, index=1, label_visibility="collapsed")

        all_stations_meta = (
            df[["Station_Name", "Latitude", "Longitude"]]
            .dropna()
            .drop_duplicates("Station_Name")
            .sort_values("Station_Name")
            .reset_index(drop=True)
        )
        period_all = df[(df["datetime"] >= d_start) & (df["datetime"] < d_end)]
        if period_all.empty:
            period_all = df
        period_agg = (
            period_all.groupby("Station_Name", as_index=False)[POLLUTANTS]
            .agg(agg_fn)
        )
        station_summary = all_stations_meta.merge(period_agg, on="Station_Name", how="left")
        t_low, t_mid = (15, 35) if guideline == "WHO" else (50, 100)

        def status_rgba(val):
            if pd.isna(val):
                return [148, 163, 184, 210]   # Gray (no data in selected period)
            if val <= t_low:
                return [21, 128, 61, 220]     # Green
            if val <= t_mid:
                return [217, 119, 6, 220]     # Orange
            return [124, 58, 237, 220]        # Purple

        station_summary["fill_color"] = station_summary[map_pol].apply(status_rgba)
        station_summary["radius"] = station_summary["Station_Name"].apply(
            lambda s: 240 if s == dash_station else 220
        )
        station_summary["line_color"] = station_summary["Station_Name"].apply(
            lambda s: [255, 255, 255, 255] if s == dash_station else [255, 255, 255, 220]
        )
        for p in POLLUTANTS:
            station_summary[f"{p}_fmt"] = station_summary[p].map(lambda v: "N/A" if pd.isna(v) else f"{v:.1f}")
        station_summary["tooltip_title"] = station_summary["Station_Name"].map(lambda s: f"AQMS Station: {s}")
        station_summary["tooltip_line1"] = station_summary.apply(
            lambda r: f"PM2.5: {r['PM2.5_fmt']} | PM10: {r['PM10_fmt']}", axis=1
        )
        station_summary["tooltip_line2"] = station_summary.apply(
            lambda r: f"NO2: {r['NO2_fmt']} | SO2: {r['SO2_fmt']}", axis=1
        )
        station_summary["tooltip_line3"] = station_summary.apply(
            lambda r: f"CO: {r['CO_fmt']} | O3: {r['O3_fmt']}", axis=1
        )

        # Build 3-tier organic traffic-corridor dispersion GeoJSON (Yellow -> Orange -> Pink/Red)
        disp_polys = build_traffic_dispersion_polygons(
            period_all,
            selected_station=dash_station,
            pollutant=map_pol,
            max_radius_km=2.0,
        )
        disp_geojson = polygons_df_to_geojson(disp_polys)

        # Build 2 km real road corridors & traffic behaviour
        corridors_df = build_2km_traffic_corridors(period_all, selected_station=dash_station)
        if not corridors_df.empty:
            corridors_df["tooltip_title"] = corridors_df["Corridor"].map(lambda c: f"Corridor: {c}")
            corridors_df["tooltip_line1"] = corridors_df.apply(
                lambda r: f"{r['Station_Name']} ({r['Distance_km']} km) • {r['Road_Class']}", axis=1
            )
            corridors_df["tooltip_line2"] = corridors_df.apply(
                lambda r: f"Status: {r['Status']} | Speed: {r['Speed_kmh']}/{r['FreeFlow_kmh']} km/h", axis=1
            )
            corridors_df["tooltip_line3"] = corridors_df.apply(
                lambda r: f"Congestion: {r['Congestion_pct']}% | Flow: ~{r['Est_Vehicles_hr']} kend/jam", axis=1
            )

        if dash_station != "All Stations" and dash_station in station_summary["Station_Name"].values:
            sel_row = station_summary[station_summary["Station_Name"] == dash_station].iloc[0]
            center_lat = float(sel_row["Latitude"])
            center_lon = float(sel_row["Longitude"])
            map_zoom = 12.6
            st.caption(f"Zoomed in to **{dash_station}** — Spatial Traffic Dispersion ({map_pol}, ~2 km catchment)")
        else:
            center_lat = float(station_summary["Latitude"].mean())
            center_lon = float(station_summary["Longitude"].mean())
            map_zoom = 10.6
            active_cnt = int(station_summary[map_pol].notna().sum())
            st.caption(f"Showing all {len(station_summary)} Jakarta AQMS stations ({active_cnt} active) — {map_pol} Spatial Dispersion")

        layers = []
        if show_spatial_zones and disp_geojson["features"]:
            poly_layer = pdk.Layer(
                "GeoJsonLayer",
                data=disp_geojson,
                stroked=True,
                filled=True,
                extruded=False,
                opacity=0.85,
                get_fill_color="properties.fill_color",
                get_line_color="properties.line_color",
                get_line_width="properties.line_width_m",
                line_width_min_pixels=1.5,
                line_width_max_pixels=3,
                pickable=True,
            )
            layers.append(poly_layer)

        if show_traffic_2km and not corridors_df.empty:
            corridor_layer = pdk.Layer(
                "PathLayer",
                data=corridors_df,
                get_path="path",
                get_color="color",
                width_scale=1,
                width_min_pixels=3,
                width_max_pixels=7,
                get_width=35,
                rounded=True,
                pickable=True,
            )
            layers.append(corridor_layer)

        scatter_layer = pdk.Layer(
            "ScatterplotLayer",
            data=station_summary,
            get_position="[Longitude, Latitude]",
            get_fill_color="fill_color",
            get_line_color="line_color",
            get_radius="radius",
            radius_min_pixels=8,
            radius_max_pixels=16,
            stroked=True,
            line_width_min_pixels=3,
            pickable=True,
        )
        text_layer = pdk.Layer(
            "TextLayer",
            data=station_summary,
            get_position="[Longitude, Latitude]",
            get_text="Station_Name",
            get_size=13,
            get_color=[15, 23, 42, 255],
            get_pixel_offset=[0, -20],
            font_family="Poppins, sans-serif",
            font_weight="bold",
        )
        layers.extend([scatter_layer, text_layer])

        deck = pdk.Deck(
            layers=layers,
            initial_view_state=pdk.ViewState(
                latitude=center_lat,
                longitude=center_lon,
                zoom=map_zoom,
                pitch=0,
            ),
            map_style="https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
            tooltip={
                "html": "<b>{tooltip_title}</b><br/>{tooltip_line1}<br/>{tooltip_line2}<br/>{tooltip_line3}",
                "style": {
                    "backgroundColor": "#163d47",
                    "color": "#ffffff",
                    "fontFamily": "Poppins, sans-serif",
                    "fontSize": "12px",
                    "lineHeight": "1.45",
                    "maxWidth": "280px",
                    "whiteSpace": "normal",
                    "borderRadius": "8px",
                    "padding": "8px 10px",
                },
            },
        )
        pydeck_kwargs = {"use_container_width": True}
        if "key" in inspect.signature(st.pydeck_chart).parameters:
            pydeck_kwargs["key"] = f"aqms_map_{dash_station}_{guideline}_{metric_agg}_{map_pol}_{show_spatial_zones}_{show_traffic_2km}"
        st.pydeck_chart(deck, **pydeck_kwargs)
        st.caption(
            "Spatial Dispersion Zones: 🔴 High Traffic Impact Core • 🟠 Moderate Dispersion • "
            "🟡 Outer Coverage (— Blue Catchment Boundary)"
        )

        st.dataframe(
            station_summary[["Station_Name"] + POLLUTANTS].round(1),
            use_container_width=True,
            hide_index=True,
        )

    # ---------------- 2 km Traffic Behaviour Section ----------------
    st.markdown(f"### Real Traffic Behaviour — Radius 2 km ({dash_station})")
    if not corridors_df.empty:
        tb1, tb2 = st.columns([1.15, 1.0], gap="large")
        with tb1:
            st.markdown("#### Koridor Jalan Utama dalam Radius 2 km")
            display_cols = [
                "Station_Name", "Corridor", "Road_Class", "Distance_km",
                "Speed_kmh", "Congestion_pct", "Est_Vehicles_hr", "Status",
            ]
            st.dataframe(
                corridors_df[display_cols].rename(
                    columns={
                        "Station_Name": "AQMS",
                        "Corridor": "Koridor Jalan",
                        "Road_Class": "Kelas",
                        "Distance_km": "Jarak (km)",
                        "Speed_kmh": "Speed (km/h)",
                        "Congestion_pct": "Congestion (%)",
                        "Est_Vehicles_hr": "Est. Kend/Jam",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

        with tb2:
            st.markdown("#### Pola Diurnal Traffic 24 Jam (Weekday vs Weekend)")
            diurnal_df = build_diurnal_traffic_profile(df, selected_station=dash_station)
            if not diurnal_df.empty and diurnal_df["Congestion_pct"].notna().any():
                y_max_trf = max(115.0, float(diurnal_df["Congestion_pct"].max(skipna=True)) * 1.15)
                fig_trf = go.Figure()

                # Subtle shading for Jakarta morning & evening rush hours
                fig_trf.add_vrect(
                    x0=7, x1=9, fillcolor="rgba(234, 88, 12, 0.08)", line_width=0, layer="below",
                    annotation_text="Pagi", annotation_position="top", annotation_font_size=10,
                    annotation_font_color="#9a3412",
                )
                fig_trf.add_vrect(
                    x0=17, x1=19, fillcolor="rgba(220, 38, 38, 0.09)", line_width=0, layer="below",
                    annotation_text="Sore", annotation_position="top", annotation_font_size=10,
                    annotation_font_color="#991b1b",
                )
                fig_trf.add_hline(
                    y=100, line_dash="dot", line_color="rgba(100, 116, 139, 0.55)", line_width=1.2,
                    annotation_text="100% (2× waktu tempuh normal)", annotation_position="top left",
                    annotation_font_size=10, annotation_font_color="#64748b",
                )

                for dtype, color, dash_style in [
                    ("Weekday", "#dc2626", "solid"),
                    ("Weekend", "#1d7a74", "dash"),
                ]:
                    dsub = diurnal_df[diurnal_df["Day_Type"] == dtype]
                    if dsub["Congestion_pct"].notna().any():
                        fig_trf.add_trace(
                            go.Scatter(
                                x=dsub["hour"],
                                y=dsub["Congestion_pct"],
                                customdata=dsub["Speed"],
                                mode="lines+markers",
                                connectgaps=False,
                                name=f"{dtype} (Hari Kerja)" if dtype == "Weekday" else f"{dtype} (Akhir Pekan)",
                                line=dict(color=color, width=2.4, dash=dash_style),
                                marker=dict(size=6),
                                hovertemplate=(
                                    "<b>%{fullData.name}</b><br>"
                                    "Jam: %{x:02d}:00 WIB<br>"
                                    "Congestion: <b>%{y:.1f}%</b><br>"
                                    "Avg Speed: %{customdata:.1f} km/h<extra></extra>"
                                ),
                            )
                        )
                fig_trf.update_layout(
                    title=dict(
                        text=f"24-Hour Congestion Profile — {dash_station} (2 km zone)",
                        font=dict(color="#1e293b", size=13),
                        x=0.0,
                        y=0.96,
                    ),
                    font=dict(color="#1e293b", family="Poppins, sans-serif"),
                    height=340,
                    margin=dict(l=52, r=18, t=54, b=66),
                    paper_bgcolor="#ffffff",
                    plot_bgcolor="#ffffff",
                    xaxis=dict(
                        title="Jam (WIB)",
                        range=[-0.5, 23.5],
                        tickmode="linear",
                        dtick=3,
                        tickfont=dict(color="#475569"),
                    ),
                    yaxis=dict(
                        title="Extra Travel Time / Congestion (%)",
                        range=[0, y_max_trf],
                        showgrid=True,
                        gridcolor="rgba(0,0,0,0.06)",
                        tickfont=dict(color="#475569"),
                    ),
                    legend=dict(
                        orientation="h",
                        yanchor="top",
                        y=-0.24,
                        xanchor="center",
                        x=0.5,
                    ),
                )
                st.plotly_chart(fig_trf, use_container_width=True)
                st.caption(
                    "Congestion (%) mengikuti indeks TomTom (tambahan waktu tempuh dibanding kondisi lancar). "
                    "Nilai >100% berarti waktu tempuh lebih dari 2× normal; gap di jam 01:00–02:00 menunjukkan tidak ada observasi di dataset."
                )

    st.markdown(f"### Other Pollutants ({title_lbl} — {interval.capitalize()} • {dash_station})")
    r1_c1, r1_c2 = st.columns(2, gap="medium")
    with r1_c1:
        render_threshold_chart(plot_df, "NO2", title_lbl)
    with r1_c2:
        render_threshold_chart(plot_df, "SO2", title_lbl)

    r2_c1, r2_c2 = st.columns(2, gap="medium")
    with r2_c1:
        render_threshold_chart(plot_df, "CO", title_lbl)
    with r2_c2:
        render_threshold_chart(plot_df, "O3", title_lbl)

    st.markdown("---")
    engine_lbl = "GAT-BiLSTM-AT (6 Model Independen)" if active_engine == "GAT-BiLSTM-AT" else "Transformer Multi-Polutan"
    metric_grid(f"Ringkasan estimasi enam polutan ({engine_lbl})")

# ---------------- Spatial Distribution Analysis (Traffic-Driven Same-Hour) ----------------
elif page == "Spatial Distribution":
    st.subheader("Spatial Distribution Analysis — Sebaran Polutan Berbasis Traffic (Jam Sama)")
    st.caption(
        "Memodelkan sebaran spasial polutan secara kontinu (Hijau → Kuning → Oranye → Merah) di area coverage "
        "stasiun AQMS berdasarkan tinggi kemacetan/traffic pada tanggal & jam yang sama, digabung dengan interpolasi IDW."
    )

    # Row 1: Pollutant, Coverage Focus, Radius, Date, Hour (same-hour synchronized!)
    all_dates = sorted(df["datetime"].dropna().dt.date.unique().tolist())
    common_end_date = df.dropna(subset=["datetime"]).groupby("Station_Name")["datetime"].max().min().date()
    default_sp_date = common_end_date if common_end_date in all_dates else all_dates[-1]

    fc1, fc2, fc3, fc4, fc5 = st.columns([1.0, 1.25, 0.9, 1.1, 1.0])
    with fc1:
        sp_pollutant = st.selectbox("Target Pollutant", POLLUTANTS, index=1, key="sp_pol")
    with fc2:
        sp_station_opts = ["All Stations"] + stations
        default_st_idx = sp_station_opts.index(station) if station in sp_station_opts else 1
        sp_station = st.selectbox("Coverage Area Station", sp_station_opts, index=default_st_idx, key="sp_st")
    with fc3:
        sp_radius = st.selectbox("Radius (km)", [2.0, 3.5, 5.0], index=0, key="sp_rad")
    with fc4:
        sp_date = st.date_input(
            "Tanggal Observasi",
            value=default_sp_date,
            min_value=all_dates[0],
            max_value=all_dates[-1],
            key="sp_date",
        )
    with fc5:
        sp_hour = st.slider("Jam (WIB)", min_value=0, max_value=23, value=18, step=1, key="sp_hour")

    target_ts = pd.Timestamp(sp_date) + pd.Timedelta(hours=int(sp_hour))
    sp_snap = get_same_hour_station_snapshot(df, target_ts, sp_pollutant)

    tw_col1, tw_col2 = st.columns([1.4, 1.0])
    with tw_col1:
        st.info(
            f"Waktu analisis: **{target_ts.strftime('%d %B %Y • %H:00 WIB')}** — "
            f"Coverage **{sp_station}** (radius **{sp_radius:.1f} km**)"
        )
    with tw_col2:
        traffic_weight = st.slider(
            "Sensitivitas Pengaruh Traffic",
            min_value=0.10,
            max_value=0.80,
            value=0.45,
            step=0.05,
            key="sp_trf_w",
        )

    surface = build_traffic_driven_spatial_surface(
        sp_snap,
        selected_station=sp_station,
        radius_km=float(sp_radius),
        power=2.0,
        traffic_weight=float(traffic_weight),
        grid_n=55,
    )
    grid_df = surface.get("grid_df", pd.DataFrame())
    st_cnt = len(sp_snap) if sp_station == "All Stations" else 1
    ring_df = build_concentric_ring_analysis(grid_df, max_radius_km=float(sp_radius), station_count=st_cnt)
    dist_mat = build_interstation_distance_matrix(sp_snap)

    # KPI Cards
    focus_snap = sp_snap if sp_station == "All Stations" else sp_snap[sp_snap["Station_Name"] == sp_station]
    avg_cong = float(focus_snap["Congestion_pct"].mean()) if not focus_snap.empty else 0.0
    avg_spd = float(focus_snap["Speed_kmh"].mean()) if not focus_snap.empty else 0.0
    z_min = surface.get("z_min", 0.0)
    z_max = surface.get("z_max", 0.0)
    peak_boost = surface.get("peak_boost_pct", 0.0)
    total_cov_km2 = float(np.pi * (sp_radius ** 2) * st_cnt)

    k1, k2, k3, k4 = st.columns(4)
    kpi_items = [
        (k1, f"Peak {sp_pollutant} (Zona Traffic)", f"{z_max:.1f}", f"Range: {z_min:.1f} – {z_max:.1f} (+{peak_boost:.1f}% koridor)"),
        (k2, f"Congestion ({sp_hour:02d}:00 WIB)", f"{avg_cong:.1f}%", f"Avg Speed: {avg_spd:.1f} km/h"),
        (k3, "Coverage Area", f"{total_cov_km2:.1f} km²", f"Radius {sp_radius:.1f} km × {st_cnt} stasiun"),
        (k4, "Traffic Impact Weight", f"{int(traffic_weight * 100)}%", "Gaussian corridor plume + IDW"),
    ]
    for col, lbl, val, sub in kpi_items:
        with col:
            st.markdown(
                f"""
                <div class="pollutant-card">
                  <div class="pollutant-name">{lbl}</div>
                  <div class="pollutant-val" style="font-size:1.45rem;">{val}</div>
                  <div class="small-note">{sub}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("")
    viz_left, viz_right = st.columns([1.05, 1.15], gap="large")

    # Left: Smooth Continuous GIS Contour Map (Green -> Yellow -> Orange -> Red like reference attachment!)
    with viz_left:
        st.markdown(f"### GIS Heatmap Sebaran {sp_pollutant} ({sp_hour:02d}:00 WIB)")
        if "z_matrix" in surface:
            fig_gis = go.Figure()
            fig_gis.add_trace(
                go.Contour(
                    x=surface["lon_vec"],
                    y=surface["lat_vec"],
                    z=surface["z_matrix"],
                    colorscale=GIS_TRAFFIC_COLORSCALE,
                    contours=dict(coloring="heatmap", showlines=False),
                    colorbar=dict(
                        title=dict(text=sp_pollutant, font=dict(color="#1e293b")),
                        tickfont=dict(color="#1e293b"),
                    ),
                    hovertemplate="Lon: %{x:.4f}<br>Lat: %{y:.4f}<br>Est. " + sp_pollutant + ": <b>%{z:.1f}</b><extra></extra>",
                )
            )
            # Overlay road corridors inside coverage area
            cor_stations = [sp_station] if sp_station != "All Stations" else sp_snap["Station_Name"].tolist()
            for sname in cor_stations:
                for cor in AQMS_CORRIDORS.get(sname, []):
                    lons = [p[0] for p in cor["path"]]
                    lats = [p[1] for p in cor["path"]]
                    fig_gis.add_trace(
                        go.Scatter(
                            x=lons,
                            y=lats,
                            mode="lines",
                            line=dict(color="rgba(15, 23, 42, 0.55)", width=2.2),
                            name=cor["corridor"],
                            hoverinfo="text",
                            text=f"{cor['corridor']} ({cor['road_class']})",
                            showlegend=False,
                        )
                    )
            # Overlay AQMS station marker(s)
            fig_gis.add_trace(
                go.Scatter(
                    x=focus_snap["Longitude"],
                    y=focus_snap["Latitude"],
                    mode="markers+text",
                    marker=dict(size=12, color="#163d47", line=dict(color="#ffffff", width=2)),
                    text=focus_snap["Station_Name"],
                    textposition="top center",
                    textfont=dict(color="#0f172a", size=11, family="Poppins, sans-serif"),
                    hovertemplate="<b>%{text}</b><br>Observed: %{customdata[0]:.1f}<br>Congestion: %{customdata[1]:.1f}%<extra></extra>",
                    customdata=np.stack([focus_snap["Pollutant_Value"], focus_snap["Congestion_pct"]], axis=-1),
                    showlegend=False,
                )
            )
            fig_gis.update_layout(
                title=dict(
                    text=f"Kontur Spasial {sp_pollutant} vs Traffic — {sp_station} ({target_ts.strftime('%d %b %Y %H:%M')})",
                    font=dict(color="#1e293b", size=13),
                ),
                font=dict(color="#1e293b", family="Poppins, sans-serif"),
                height=470,
                margin=dict(l=45, r=15, t=42, b=38),
                paper_bgcolor="#ffffff",
                plot_bgcolor="#f8fafc",
                xaxis=dict(title="Longitude", tickfont=dict(color="#475569"), showgrid=False),
                yaxis=dict(title="Latitude", tickfont=dict(color="#475569"), scaleanchor="x", scaleratio=1, showgrid=False),
                annotations=[
                    dict(
                        x=0.97, y=0.97, xref="paper", yref="paper",
                        text="▲ N", showarrow=False,
                        font=dict(size=14, color="#0f172a", family="Poppins, sans-serif"),
                        bgcolor="rgba(255,255,255,0.8)", bordercolor="#cbd5e1", borderwidth=1,
                    )
                ],
            )
            st.plotly_chart(fig_gis, use_container_width=True)

    # Right: Interactive Street-Level Map Overlay (PyDeck)
    with viz_right:
        st.markdown(f"### Peta Overlay Jalan & Coverage Area ({sp_radius:.1f} km)")
        sp_map_df = sp_snap.copy()
        sp_map_df["tooltip_title"] = sp_map_df["Station_Name"].map(lambda s: f"AQMS: {s}")
        sp_map_df["tooltip_line1"] = sp_map_df.apply(
            lambda r: f"{sp_pollutant}: {r['Pollutant_Value']:.1f} ({r['Match_Type']})", axis=1
        )
        sp_map_df["tooltip_line2"] = sp_map_df.apply(
            lambda r: f"Speed: {r['Speed_kmh']} km/h | Congestion: {r['Congestion_pct']}%", axis=1
        )
        sp_map_df["tooltip_line3"] = sp_map_df["Land_Use"].map(lambda lu: f"Land-Use: {lu}")

        if not grid_df.empty:
            grid_plot = grid_df.copy()
            grid_plot["tooltip_title"] = f"Sebaran {sp_pollutant} ({sp_hour:02d}:00 WIB)"
            grid_plot["tooltip_line1"] = grid_plot["Estimated_Value"].map(lambda v: f"Est. {sp_pollutant}: {v:.1f}")
            grid_plot["tooltip_line2"] = grid_plot["Traffic_Index"].map(lambda v: f"Traffic Intensity: {v:.1f} / 100")
            grid_plot["tooltip_line3"] = grid_plot["Distance_km"].map(lambda v: f"Jarak dari AQMS: {v:.2f} km")
        else:
            grid_plot = pd.DataFrame()

        if sp_station != "All Stations" and sp_station in sp_map_df["Station_Name"].values:
            sel = sp_map_df[sp_map_df["Station_Name"] == sp_station].iloc[0]
            c_lat, c_lon = float(sel["Latitude"]), float(sel["Longitude"])
            z_lvl = 12.6 if sp_radius <= 2.0 else (11.8 if sp_radius <= 3.5 else 11.2)
            ring_centers = sp_map_df[sp_map_df["Station_Name"] == sp_station]
        else:
            c_lat, c_lon = float(sp_map_df["Latitude"].mean()), float(sp_map_df["Longitude"].mean())
            z_lvl = 10.4
            ring_centers = sp_map_df

        sp_layers = []
        if not grid_plot.empty:
            sp_layers.append(
                pdk.Layer(
                    "ScatterplotLayer",
                    data=grid_plot,
                    get_position="[Longitude, Latitude]",
                    get_fill_color="fill_color",
                    get_radius="cell_radius_m",
                    opacity=0.28,
                    radius_min_pixels=3,
                    radius_max_pixels=14,
                    stroked=False,
                    pickable=True,
                )
            )

        # Draw concentric coverage ring outlines (default unit in ScatterplotLayer is meters)
        ring_radii_m = sorted(set([int(r * 1000) for r in [0.5, 1.0, 2.0, sp_radius] if r <= sp_radius]))
        for rm in ring_radii_m:
            sp_layers.append(
                pdk.Layer(
                    "ScatterplotLayer",
                    data=ring_centers,
                    get_position="[Longitude, Latitude]",
                    get_radius=rm,
                    filled=False,
                    stroked=True,
                    get_line_color=[22, 61, 71, 185],
                    line_width_min_pixels=2,
                    pickable=False,
                )
            )

        sp_layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=sp_map_df,
                get_position="[Longitude, Latitude]",
                get_fill_color=[22, 61, 71, 245],
                get_line_color=[255, 255, 255, 255],
                get_radius=240,
                radius_min_pixels=8,
                radius_max_pixels=18,
                stroked=True,
                line_width_min_pixels=3,
                pickable=True,
            )
        )
        sp_layers.append(
            pdk.Layer(
                "TextLayer",
                data=sp_map_df,
                get_position="[Longitude, Latitude]",
                get_text="Station_Name",
                get_size=13,
                get_color=[15, 23, 42, 255],
                get_pixel_offset=[0, -20],
                font_family="Poppins, sans-serif",
                font_weight="bold",
            )
        )

        sp_deck = pdk.Deck(
            layers=sp_layers,
            initial_view_state=pdk.ViewState(latitude=c_lat, longitude=c_lon, zoom=z_lvl, pitch=0),
            map_style="https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
            tooltip={
                "html": "<b>{tooltip_title}</b><br/>{tooltip_line1}<br/>{tooltip_line2}<br/>{tooltip_line3}",
                "style": {
                    "backgroundColor": "#163d47",
                    "color": "#ffffff",
                    "fontFamily": "Poppins, sans-serif",
                    "fontSize": "12px",
                    "lineHeight": "1.45",
                    "maxWidth": "280px",
                    "whiteSpace": "normal",
                    "borderRadius": "8px",
                    "padding": "8px 10px",
                },
            },
        )
        sp_pydeck_kwargs = {"use_container_width": True}
        if "key" in inspect.signature(st.pydeck_chart).parameters:
            sp_pydeck_kwargs["key"] = f"spatial_map_{sp_pollutant}_{sp_station}_{sp_radius}_{sp_date}_{sp_hour}_{traffic_weight}"
        st.pydeck_chart(sp_deck, **sp_pydeck_kwargs)
        st.caption(f"Skala Warna Kontinu: 🟢 Rendah ({z_min:.1f}) → 🟡 Sedang → 🟠 Tinggi → 🔴 Hotspot Traffic ({z_max:.1f})")

    st.markdown("---")
    b1, b2 = st.columns([1.1, 1.0], gap="large")
    with b1:
        st.markdown(f"### Korelasi Jam Sama (24 Jam pada {pd.Timestamp(sp_date).strftime('%d %b %Y')})")
        day_df = df[df["datetime"].dt.date == sp_date].copy()
        if sp_station != "All Stations":
            day_df = day_df[day_df["Station_Name"] == sp_station]
        if day_df.empty:
            day_df = df if sp_station == "All Stations" else df[df["Station_Name"] == sp_station]

        day_df = day_df.dropna(subset=["datetime"]).copy()
        day_df["hour"] = day_df["datetime"].dt.hour
        day_df["Speed_num"] = pd.to_numeric(day_df["Speed"], errors="coerce")
        cong_raw = pd.to_numeric(day_df["Congestion Level"], errors="coerce")
        day_df["Cong_pct"] = np.maximum(
            np.where(cong_raw <= 10.0, cong_raw * 10.0, cong_raw),
            np.clip((48.0 - day_df["Speed_num"]) / 48.0 * 100.0, 5.0, 90.0),
        )
        hourly_sync = day_df.groupby("hour", as_index=False).agg(
            Pollutant=(sp_pollutant, "mean"),
            Congestion=("Cong_pct", "mean"),
        )
        fig_sync = go.Figure()
        fig_sync.add_trace(
            go.Bar(
                x=hourly_sync["hour"],
                y=hourly_sync["Congestion"],
                name="Traffic Congestion (%)",
                marker_color="rgba(255, 123, 0, 0.45)",
                yaxis="y2",
            )
        )
        fig_sync.add_trace(
            go.Scatter(
                x=hourly_sync["hour"],
                y=hourly_sync["Pollutant"],
                name=f"{sp_pollutant} Observed",
                mode="lines+markers",
                line=dict(color="#163d47", width=2.6),
                marker=dict(size=7, color="#dc2626"),
            )
        )
        fig_sync.add_vline(x=sp_hour, line_dash="dash", line_color="#dc2626", annotation_text=f"{sp_hour:02d}:00")
        fig_sync.update_layout(
            title=dict(text=f"{sp_pollutant} vs Traffic Congestion per Jam ({sp_station})", font=dict(color="#1e293b", size=14)),
            font=dict(color="#1e293b", family="Poppins, sans-serif"),
            height=300,
            margin=dict(l=40, r=40, t=42, b=35),
            paper_bgcolor="#ffffff",
            plot_bgcolor="#ffffff",
            xaxis=dict(title="Jam (WIB)", tickmode="linear", dtick=3, tickfont=dict(color="#475569")),
            yaxis=dict(title=sp_pollutant, tickfont=dict(color="#163d47"), showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
            yaxis2=dict(title="Congestion (%)", overlaying="y", side="right", range=[0, 100], tickfont=dict(color="#ea580c")),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        )
        st.plotly_chart(fig_sync, use_container_width=True)

        st.dataframe(
            sp_snap[["Station_Name", "Pollutant_Value", "Speed_kmh", "Congestion_pct", "Land_Use", "Match_Type"]].rename(
                columns={
                    "Station_Name": "AQMS",
                    "Pollutant_Value": sp_pollutant,
                    "Speed_kmh": "Speed (km/h)",
                    "Congestion_pct": "Congestion (%)",
                    "Land_Use": "Land-Use",
                    "Match_Type": "Sync",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    with b2:
        st.markdown("### Ring Coverage & Inter-Station Distance")
        if not ring_df.empty:
            st.dataframe(
                ring_df.rename(
                    columns={
                        "Ring": "Zona Radius",
                        "Ring_Area_km2": "Luas (km²)",
                        "Mean_Est": f"Mean {sp_pollutant}",
                        "Max_Est": f"Peak {sp_pollutant}",
                        "Mean_Traffic_Idx": "Traffic Index",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        fig_dist = px.imshow(
            dist_mat,
            text_auto=".1f",
            color_continuous_scale="Teal",
            aspect="auto",
        )
        fig_dist.update_layout(
            title=dict(text="Matriks Jarak Antar Stasiun AQMS (km)", font=dict(color="#1e293b", size=14)),
            font=dict(color="#1e293b", family="Poppins, sans-serif"),
            height=295,
            margin=dict(l=20, r=20, t=40, b=20),
            paper_bgcolor="#ffffff",
            plot_bgcolor="#ffffff",
        )
        st.plotly_chart(fig_dist, use_container_width=True)

# ---------------- Forecast/monitor (1–6h Traffic-Informed AI Forecast) ----------------
elif page == "Forecast & Monitoring":
    st.subheader(f"AI Forecast 1–6 Jam: Pantauan Dampak Traffic terhadap Kualitas Udara — {station}")
    st.caption(
        "Prakiraan multi-step rekursif (t+1h hingga t+6h) menggunakan TransformerNumpyEngine (22 fitur) "
        "yang menggabungkan proyeksi diurnal meteorologi & lalu lintas stasiun dengan simulasi skenario kepadatan traffic."
    )

    fc_c1, fc_c2, fc_c3 = st.columns([1.0, 1.0, 1.5])
    with fc_c1:
        pollutant = st.selectbox("Polutan Utama", POLLUTANTS, index=1, key="fc_pol")
    with fc_c2:
        horizon_h = st.slider("Horizon Forecast (Jam)", min_value=1, max_value=6, value=6, step=1, key="fc_hor")
    with fc_c3:
        scen_name = st.selectbox("Skenario Pantauan Traffic", list(TRAFFIC_SCENARIOS.keys()), index=1, key="fc_scen")

    scen_cfg = TRAFFIC_SCENARIOS[scen_name]
    if scen_name == "Custom Traffic":
        cs1, cs2 = st.columns(2)
        with cs1:
            spd_delta = st.slider("Perubahan Kecepatan Lalu Lintas (%)", -60, 40, -25, 5, key="fc_spd_custom")
        with cs2:
            cong_delta = st.slider("Perubahan Congestion Level (%)", -50, 100, 35, 5, key="fc_cong_custom")
    else:
        spd_delta = float(scen_cfg["speed_pct"])
        cong_delta = float(scen_cfg["congestion_pct"])
        st.caption(f"Skenario aktif: {scen_cfg['description']} (Speed {spd_delta:+.0f}%, Congestion {cong_delta:+.0f}%)")

    rmse_map = load_pollutant_rmse(BASE / "data" / "runtime_test_metrics_per_pollutant.csv")
    fc_res = forecast_traffic_air_1_to_6h(
        engine=engine,
        station_df=sdf,
        base_row=row,
        quantiles=q,
        horizon=horizon_h,
        speed_delta_pct=spd_delta,
        congestion_delta_pct=cong_delta,
        rmse_map=rmse_map,
    )
    fc_df = fc_res["forecast_df"]
    audit_df = fc_res["audit_df"]
    origin_dt = fc_res["origin_dt"]
    ew = evaluate_early_warning(fc_df, pollutant, q)

    # 4 KPI Summary Cards
    min_spd = float(fc_df["Speed_kmh"].min())
    base_mean_pol = float(fc_df[f"{pollutant}_baseline"].mean())
    delta_pct = (ew["avg_delta"] / max(base_mean_pol, 1e-6)) * 100.0

    fk1, fk2, fk3, fk4 = st.columns(4)
    with fk1:
        st.markdown(
            f"""
            <div class="pollutant-card">
              <div class="pollutant-name">Peak {pollutant} (1–{horizon_h}h)</div>
              <div class="pollutant-val" style="font-size:1.55rem;">{ew['peak_val']:.1f}</div>
              <span class="risk-pill {ew['badge_cls']}">{ew['risk_lvl']} • {ew['peak_lead']} ({ew['peak_time']})</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with fk2:
        delta_sign = "+" if ew["avg_delta"] >= 0 else ""
        st.markdown(
            f"""
            <div class="pollutant-card">
              <div class="pollutant-name">Dampak Traffic (Δ vs Baseline)</div>
              <div class="pollutant-val" style="font-size:1.55rem;">{delta_sign}{ew['avg_delta']:.2f}</div>
              <div class="small-note">Rata-rata 1–{horizon_h}h ({delta_sign}{delta_pct:.1f}%)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with fk3:
        st.markdown(
            f"""
            <div class="pollutant-card">
              <div class="pollutant-name">Peak Traffic (1–{horizon_h}h)</div>
              <div class="pollutant-val" style="font-size:1.55rem;">{ew['peak_cong']:.1f}%</div>
              <div class="small-note">Min Speed: {min_spd:.1f} km/h</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with fk4:
        st.markdown(
            f"""
            <div class="pollutant-card">
              <div class="pollutant-name">Early Warning Status</div>
              <div class="pollutant-val" style="font-size:1.35rem;">{ew['status']}</div>
              <div class="small-note">Origin: {origin_dt.strftime('%d %b %Y %H:%M')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("")
    if ew["status"] in ("SIAGA", "WASPADA"):
        st.warning(f"**Rekomendasi Operasional ({ew['status']}):** {ew['action']}")
    else:
        st.success(f"**Status Operasional ({ew['status']}):** {ew['action']}")

    # Main Dual-Axis Forecast Chart (Last 12h Observed + 1-6h Forecast + Traffic Congestion)
    recent_12h = sdf[sdf["datetime"] <= origin_dt].tail(12).copy()
    fig_fc = go.Figure()

    # Uncertainty band (Scenario forecast)
    fig_fc.add_trace(
        go.Scatter(
            x=pd.concat([fc_df["forecast_dt"], fc_df["forecast_dt"].iloc[::-1]]),
            y=pd.concat([fc_df[f"{pollutant}_high"], fc_df[f"{pollutant}_low"].iloc[::-1]]),
            fill="toself",
            fillcolor="rgba(220, 38, 38, 0.12)",
            line=dict(color="rgba(255,255,255,0)"),
            hoverinfo="skip",
            name="Rentang Ketidakpastian",
        )
    )
    # Traffic congestion bars (secondary y-axis)
    fig_fc.add_trace(
        go.Bar(
            x=fc_df["forecast_dt"],
            y=fc_df["Congestion_pct"],
            name="Traffic Congestion (%)",
            marker_color="rgba(245, 158, 11, 0.35)",
            yaxis="y2",
            hovertemplate="<b>Traffic Forecast</b><br>%{x|%d %b %H:%M}<br>Congestion: %{y:.1f}%<extra></extra>",
        )
    )
    # Observed 12h history
    fig_fc.add_trace(
        go.Scatter(
            x=recent_12h["datetime"],
            y=recent_12h[pollutant],
            name="Observed (12h terakhir)",
            mode="lines+markers",
            line=dict(color="#64748b", width=2.0),
            marker=dict(size=5, color="#64748b"),
        )
    )
    # Baseline 1-6h forecast (anchored to origin point)
    origin_val = float(pd.to_numeric(row.get(pollutant), errors="coerce"))
    if np.isnan(origin_val):
        origin_val = float(pred[pollutant])
    base_x = [origin_dt] + fc_df["forecast_dt"].tolist()
    base_y = [origin_val] + fc_df[f"{pollutant}_baseline"].tolist()
    scen_y = [origin_val] + fc_df[pollutant].tolist()

    fig_fc.add_trace(
        go.Scatter(
            x=base_x,
            y=base_y,
            name=f"Forecast Baseline ({pollutant})",
            mode="lines+markers",
            line=dict(color="#0f766e", width=2.2, dash="dash"),
            marker=dict(size=6, color="#0f766e"),
        )
    )
    fig_fc.add_trace(
        go.Scatter(
            x=base_x,
            y=scen_y,
            name=f"Forecast Skenario Traffic ({pollutant})",
            mode="lines+markers",
            line=dict(color="#dc2626", width=2.8),
            marker=dict(size=8, color="#dc2626", line=dict(color="#ffffff", width=1.5)),
        )
    )

    # Backtest actuals if available in dataset
    has_actuals = fc_df[f"{pollutant}_actual"].notna().any()
    if has_actuals:
        act_sub = fc_df.dropna(subset=[f"{pollutant}_actual"])
        fig_fc.add_trace(
            go.Scatter(
                x=act_sub["forecast_dt"],
                y=act_sub[f"{pollutant}_actual"],
                name="Actual Observed (Backtest)",
                mode="markers",
                marker=dict(size=9, symbol="diamond", color="#15803d", line=dict(color="#ffffff", width=1.2)),
            )
        )

    fig_fc.add_vline(x=origin_dt, line_dash="dot", line_color="#163d47", line_width=1.8)
    y2_max = max(110.0, float(fc_df["Congestion_pct"].max()) * 1.25)
    fig_fc.update_layout(
        title=dict(
            text=f"Forecast {pollutant} (t+1h s/d t+{horizon_h}h) vs Traffic Congestion — {station}",
            font=dict(color="#1e293b", size=14),
            x=0.0,
            y=0.96,
        ),
        font=dict(color="#1e293b", family="Poppins, sans-serif"),
        height=410,
        margin=dict(l=48, r=48, t=54, b=72),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        xaxis=dict(title="Waktu (WIB)", tickfont=dict(color="#475569")),
        yaxis=dict(title=f"Konsentrasi / Indeks {pollutant}", showgrid=True, gridcolor="rgba(0,0,0,0.06)", tickfont=dict(color="#163d47")),
        yaxis2=dict(title="Traffic Congestion (%)", overlaying="y", side="right", range=[0, y2_max], tickfont=dict(color="#d97706")),
        legend=dict(orientation="h", yanchor="top", y=-0.20, xanchor="center", x=0.5),
    )
    st.plotly_chart(fig_fc, use_container_width=True)

    if has_actuals:
        act_valid = fc_df.dropna(subset=[f"{pollutant}_actual"])
        bt_mae = float(np.mean(np.abs(act_valid[f"{pollutant}_actual"] - act_valid[f"{pollutant}_baseline"])))
        bt_rmse = float(np.sqrt(np.mean((act_valid[f"{pollutant}_actual"] - act_valid[f"{pollutant}_baseline"]) ** 2)))
        st.caption(
            f"Backtest historis tersedia ({len(act_valid)}/{horizon_h} jam cocok): "
            f"Baseline Rollout MAE = **{bt_mae:.2f}**, RMSE = **{bt_rmse:.2f}**."
        )

    # Bottom 2-column detail: 6-Pollutant Horizon Table + Multi-Pollutant Traffic Sensitivity
    fc_b1, fc_b2 = st.columns([1.35, 0.95], gap="large")
    with fc_b1:
        st.markdown(f"### Tabel Prakiraan 6 Polutan & Traffic (t+1h – t+{horizon_h}h)")
        tbl = fc_df[["lead_label", "forecast_dt", "Speed_kmh", "Congestion_pct"] + POLLUTANTS + [f"{pollutant}_risk"]].copy()
        tbl["forecast_dt"] = tbl["forecast_dt"].dt.strftime("%d %b %H:%M")
        tbl = tbl.rename(
            columns={
                "lead_label": "Horizon",
                "forecast_dt": "Waktu (WIB)",
                "Speed_kmh": "Speed (km/h)",
                "Congestion_pct": "Congestion (%)",
                f"{pollutant}_risk": f"Risk ({pollutant})",
            }
        )
        st.dataframe(tbl, use_container_width=True, hide_index=True)

    with fc_b2:
        st.markdown(f"### Dampak Traffic pada 6 Polutan (Δ Rata-rata 1–{horizon_h}h)")
        sens_rows = []
        for p in POLLUTANTS:
            d_mean = float(fc_df[f"{p}_delta"].mean())
            b_mean = float(fc_df[f"{p}_baseline"].mean())
            sens_rows.append(
                {
                    "Pollutant": p,
                    "Delta_Mean": round(d_mean, 2),
                    "Delta_Pct": round((d_mean / max(b_mean, 1e-6)) * 100.0, 1),
                }
            )
        sens_df = pd.DataFrame(sens_rows).sort_values("Delta_Mean")
        fig_sens = go.Figure(
            go.Bar(
                x=sens_df["Delta_Mean"],
                y=sens_df["Pollutant"],
                orientation="h",
                marker_color=["#dc2626" if v > 0 else "#15803d" for v in sens_df["Delta_Mean"]],
                text=[f"{v:+.2f} ({pct:+.1f}%)" for v, pct in zip(sens_df["Delta_Mean"], sens_df["Delta_Pct"])],
                textposition="outside",
            )
        )
        fig_sens.update_layout(
            title=dict(text=f"Perubahan vs Baseline ({scen_name})", font=dict(color="#1e293b", size=13)),
            font=dict(color="#1e293b", family="Poppins, sans-serif"),
            height=300,
            margin=dict(l=55, r=55, t=42, b=30),
            paper_bgcolor="#ffffff",
            plot_bgcolor="#ffffff",
            xaxis=dict(title="Δ Prediksi Polutan", zeroline=True, zerolinecolor="#1e293b", showgrid=True, gridcolor="rgba(0,0,0,0.06)"),
        )
        st.plotly_chart(fig_sens, use_container_width=True)

    st.markdown("---")
    metric_grid("Snapshot estimasi 6 polutan pada origin timestamp (t0)")

    with st.expander("Input Audit Trail — 22 Fitur Transformer per Horizon (t+1h s/d t+6h)"):
        st.dataframe(audit_df, use_container_width=True, hide_index=True)

# ---------------- XAI ----------------
elif page == "Explainable AI":
    if active_engine == "GAT-BiLSTM-AT" and gat_service is not None:
        st.subheader("Grouped Signed-SHAP Explanation (GAT-BiLSTM-AT Per-Pollutant)")
        xc1, xc2 = st.columns([1.0, 1.0])
        with xc1:
            p = st.selectbox("Target pollutant", POLLUTANTS, key="gat_shap_pol")
        with xc2:
            shap_scope = st.radio("Cakupan SHAP", [f"Stasiun {station}", "Agregat 5 Stasiun"], horizontal=True, key="gat_shap_scope")
        is_agg = shap_scope == "Agregat 5 Stasiun"
        gdf = get_grouped_shap(gat_service, station, p, aggregate=is_agg)
        if gdf is not None and not gdf.empty:
            val_col = "Mean_abs_grouped_SHAP" if "Mean_abs_grouped_SHAP" in gdf.columns else gdf.columns[1]
            feat_col = "Feature_Group" if "Feature_Group" in gdf.columns else gdf.columns[0]
            top = gdf.head(15).sort_values(val_col)
            sh_c1, sh_c2 = st.columns(2, gap="large")
            with sh_c1:
                fig_abs = px.bar(
                    top, x=val_col, y=feat_col, orientation="h",
                    title=f"Magnitude (Mean |SHAP|) — {p} ({shap_scope})",
                    color_discrete_sequence=["#1d7a74"],
                )
                fig_abs.update_layout(font=dict(color="#1e293b", family="Poppins, sans-serif"), paper_bgcolor="#ffffff", plot_bgcolor="#ffffff")
                st.plotly_chart(fig_abs, use_container_width=True)
            with sh_c2:
                if "Mean_SHAP" in top.columns:
                    fig_sgn = go.Figure(
                        go.Bar(
                            x=top["Mean_SHAP"],
                            y=top[feat_col],
                            orientation="h",
                            marker_color=["#dc2626" if v >= 0 else "#0f766e" for v in top["Mean_SHAP"]],
                        )
                    )
                    fig_sgn.update_layout(
                        title=dict(text=f"Direction (Mean Signed SHAP) — {p}", font=dict(color="#1e293b", size=14)),
                        font=dict(color="#1e293b", family="Poppins, sans-serif"),
                        paper_bgcolor="#ffffff",
                        plot_bgcolor="#ffffff",
                        xaxis=dict(title="Signed SHAP (Merah = Naikkan, Hijau = Turunkan)", zeroline=True, zerolinecolor="#1e293b"),
                    )
                    st.plotly_chart(fig_sgn, use_container_width=True)
            st.dataframe(gdf.head(20).round(4), use_container_width=True, hide_index=True)
        else:
            st.info("File Grouped SHAP untuk polutan/stasiun ini belum ditemukan di dalam artifact GAT-BiLSTM-AT.")
        st.warning("SHAP menjelaskan kontribusi fitur terhadap output model (skala terstandarisasi), bukan kausalitas fisik langsung.")
    else:
        st.subheader("Global SHAP explanation from the research notebook (Transformer)")
        p = st.selectbox("Target pollutant", POLLUTANTS)
        shap_file = BASE/"data"/f"shap_importance_{p.replace('.','_')}.csv"
        imp = pd.read_csv(shap_file)
        top = imp.head(15).sort_values("Mean_Abs_SHAP")
        fig = px.bar(top, x="Mean_Abs_SHAP", y="Feature", orientation="h",
                     title=f"Top SHAP features — {p}")
        st.plotly_chart(fig, use_container_width=True)

        total = imp["Mean_Abs_SHAP"].sum()
        traffic = imp[imp["Feature"].isin(["Speed_lag_1","Congestion Level_lag_1"])]["Mean_Abs_SHAP"].sum()
        spatial = imp[imp["Feature"].isin(["x_km","y_km"])]["Mean_Abs_SHAP"].sum()
        auto = imp[imp["Feature"]==f"{p}_lag_1"]["Mean_Abs_SHAP"].sum()
        c1,c2,c3 = st.columns(3)
        c1.metric("Target lag contribution", f"{100*auto/total:.1f}%")
        c2.metric("Traffic contribution*", f"{100*traffic/total:.1f}%")
        c3.metric("Spatial contribution*", f"{100*spatial/total:.1f}%")
        st.caption("*Share is calculated within the displayed research SHAP table, not a causal effect.")
        st.warning("SHAP explains model use of features. It does not by itself establish physical causality.")

# ---------------- PCMCI ----------------
elif page == "Causal / Lag Analysis":
    st.subheader("PCMCI-derived lagged conditional relationships")
    pc = pd.read_csv(BASE/"data"/"PCMCI_AQI_Jakarta_2024_Global_Summary.csv")
    target = st.selectbox("Target", POLLUTANTS)
    sub = pc[pc["Target"]==target].sort_values(["Stations_Significant","Mean_p_value"], ascending=[False,True])

    if sub.empty:
        st.info("No displayed aggregated PCMCI relationship for this target in the notebook summary.")
    else:
        fig = px.bar(
            sub, x="Mean_Strength", y="Source", orientation="h",
            hover_data=["Lag_h","Stations_Significant","Mean_p_value"],
            title=f"Aggregated lag-1 PCMCI relationships — {target}"
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(sub.round(4), use_container_width=True, hide_index=True)
    st.caption(
        "Interpretation: statistically supported lagged conditional association in the research workflow. "
        "Do not automatically interpret each edge as direct physical causation."
    )

# ---------------- Evidence ----------------
elif page == "System & Evidence":
    st.subheader("TKT 6 readiness & evidence")
    model_ok = (BASE/"model"/"best_model_Transformer.weights.h5").exists()
    checks = [
        ["Active Model Engine", active_engine],
        ["Trained Transformer weights packaged", model_ok],
        ["GAT-BiLSTM-AT model code integrated (src/gat_bilstm_model.py)", (BASE/"src"/"gat_bilstm_model.py").exists()],
        ["GAT-BiLSTM-AT PyTorch & sklearn installed", gat_status["torch_installed"] and gat_status["sklearn_installed"]],
        ["GAT-BiLSTM-AT artifacts detected (model/results_GAT_BiLSTM_AT_Single*)", gat_status["artifacts_path"] is not None],
        ["GAT-BiLSTM-AT 2024–2025 dataset detected", gat_status["dataset_path"] is not None],
        ["22 research features implemented", len(FEATURES)==22],
        ["Six pollutant outputs", len(pred)==6],
        ["Five AQMS represented", df["Station_Name"].nunique()==5],
        ["Traffic variables integrated", {"Speed","Congestion Level"}.issubset(df.columns)],
        ["Meteorological variables integrated", {"Temperature","Humidity","Wind Speed","Pressure"}.issubset(df.columns)],
        ["SHAP research outputs integrated", (BASE/"data"/"shap_importance_PM2_5.csv").exists()],
        ["PCMCI research summary integrated", (BASE/"data"/"PCMCI_AQI_Jakarta_2024_Global_Summary.csv").exists()],
        ["Functional inference successful", bool(np.isfinite(list(pred.values())).all())],
    ]
    ck = pd.DataFrame(checks, columns=["Evidence item","Status / Passed"])
    st.dataframe(ck, use_container_width=True, hide_index=True)

    if active_engine == "GAT-BiLSTM-AT" and gat_service is not None:
        st.markdown("### GAT-BiLSTM-AT Validation Metrics (6 Model Independen)")
        gm = get_gat_metrics(gat_service)
        if gm.get("overall") is not None and not gm["overall"].empty:
            st.markdown("**Overall Held-Out Test Summary (`metric_overall.csv`)**")
            st.dataframe(gm["overall"].round(4), use_container_width=True, hide_index=True)
        if gm.get("per_pollutant") is not None and not gm["per_pollutant"].empty:
            st.markdown("**Metrics per Pollutant (`metrics_each_pollutant.csv` — Test Split)**")
            pp_test = gm["per_pollutant"][gm["per_pollutant"]["Split"].str.lower() == "test"]
            st.dataframe(pp_test.round(4), use_container_width=True, hide_index=True)
        if gm.get("graph_prior") is not None and not gm["graph_prior"].empty:
            st.markdown("**Spatial Graph Attention Prior Matrix (5 Stasiun AQMS)**")
            fig_gp = px.imshow(gm["graph_prior"], text_auto=".3f", color_continuous_scale="Teal", aspect="auto")
            fig_gp.update_layout(font=dict(color="#1e293b", family="Poppins, sans-serif"), height=320, paper_bgcolor="#ffffff")
            st.plotly_chart(fig_gp, use_container_width=True)
        if gm.get("by_station") is not None and not gm["by_station"].empty:
            with st.expander("Detail Metrik per Stasiun & Polutan (metrics_by_station_pollutant.csv)"):
                st.dataframe(gm["by_station"].round(4), use_container_width=True, hide_index=True)

    st.markdown("### Model validation")
    nbm = pd.read_csv(BASE/"data"/"notebook_reported_metrics.csv")
    st.markdown("**Metrics reported by the uploaded research notebook**")
    st.dataframe(nbm.round(4), use_container_width=True, hide_index=True)

    rt = pd.read_csv(BASE/"data"/"runtime_validation_summary.csv")
    st.markdown("**Independent runtime check using packaged H5 weights + pure NumPy inference**")
    st.dataframe(rt.round(4), use_container_width=True, hide_index=True)
    st.caption(
        "Small differences versus notebook-reported metrics can arise because the prototype reimplements "
        "Keras inference without TensorFlow. The uploaded H5 weights are used directly."
    )

    st.markdown("### Evidence required before claiming TKT 6 in the proposal")
    st.markdown("""
1. Run this prototype in a relevant Jakarta air-quality/traffic use-case.
2. Record screenshot/video of the demonstration.
3. Complete the functional-test report and UAT form in `docs/`.
4. Obtain validation/sign-off from a relevant domain user/expert (preferably DLH/Dishub).
5. Attach self-assessment TKT, KI evidence, and partner support letter.
""")

# ---------------- Dishub scenario panel on every suitable page ----------------
if role == "Dishub DKI Jakarta" and page in ["Dashboard","Forecast & Monitoring"]:
    st.divider()
    st.subheader("Traffic scenario simulator")
    st.caption("Model-based sensitivity only — not a guaranteed causal effect.")
    c1,c2 = st.columns(2)
    speed0 = float(row["Speed_lag_1"])
    cong0 = float(row["Congestion Level_lag_1"])
    speed = c1.slider("Scenario vehicle speed (lag-1)", 0.0, max(100.0, speed0*2), speed0, 1.0)
    cong = c2.slider("Scenario congestion (lag-1)", 0.0, max(300.0, cong0*2), cong0, 1.0)

    Xs = X.copy()
    Xs.loc[0,"Speed_lag_1"] = speed
    Xs.loc[0,"Congestion Level_lag_1"] = cong
    scen = engine.predict_frame(Xs).iloc[0]
    cmp = pd.DataFrame({
        "Pollutant":POLLUTANTS,
        "Baseline":[pred[p] for p in POLLUTANTS],
        "Scenario":[float(scen[p]) for p in POLLUTANTS],
    })
    cmp["Difference"] = cmp["Scenario"]-cmp["Baseline"]
    st.dataframe(cmp.round(2), use_container_width=True, hide_index=True)

st.divider()
st.caption(
    "AI AIR-JAK • Demonstrator based on the uploaded Jakarta 2024 dataset, "
    "Transformer weights, SHAP outputs and PCMCI research workflow. Decision support only."
)
