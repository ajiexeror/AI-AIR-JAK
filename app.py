"""AI AIR-JAK — Modular SaaS Application Shell."""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
importlib.invalidate_caches()

from src.data_service import feature_row, historical_quantiles, load_data, station_rows
from src.gat_bilstm_adapter import (
    get_gat_bilstm_status,
    load_gat_bilstm_service,
    predict_six_pollutants,
)
from src.transformer_numpy import TransformerNumpyEngine
from ui.pages.dashboard import render_dashboard_page
from ui.pages.explainability import render_causal_page, render_explainability_page
from ui.pages.forecast import render_forecast_page
from ui.pages.spatial import render_spatial_page
from ui.pages.workspace_admin import render_dishub_policy_simulator, render_workspace_admin_page
from ui.tenant import TENANT_WORKSPACES, enforce_optional_saas_login
from ui.theme import inject_saas_theme, render_saas_topbar

st.set_page_config(
    page_title="AI AIR-JAK — Air Quality Intelligence Platform",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_saas_theme()

if not enforce_optional_saas_login():
    st.stop()


@st.cache_data
def get_data() -> pd.DataFrame:
    return load_data(BASE / "data" / "AQI_Jakarta_2024_operational.csv")


@st.cache_resource
def get_transformer_engine() -> TransformerNumpyEngine:
    return TransformerNumpyEngine(BASE / "model" / "best_model_Transformer.weights.h5")


@st.cache_resource
def get_gat_service(artifacts_str: str, dataset_str: str = ""):
    ds_path = Path(dataset_str) if dataset_str else None
    return load_gat_bilstm_service(Path(artifacts_str), ds_path)


gat_status = get_gat_bilstm_status(BASE)
df = get_data()
transformer_engine = get_transformer_engine()
quantiles = historical_quantiles(df)

# ---------------- SaaS Sidebar Navigation & Tenant Switcher ----------------
st.sidebar.markdown("### 🌿 AI AIR-JAK")
tenant_names = list(TENANT_WORKSPACES.keys())
default_org = st.session_state.get("saas_default_org", tenant_names[0])
default_org_idx = tenant_names.index(default_org) if default_org in tenant_names else 0
selected_org = st.sidebar.selectbox("Organization Workspace", tenant_names, index=default_org_idx)
tenant = TENANT_WORKSPACES[selected_org]
st.sidebar.caption(f"{tenant.plan} • `{tenant.tenant_id}`")

if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Dashboard"

nav_items = [
    ("Dashboard", "🗺️  Map & Overview"),
    ("Spatial Distribution", "🌐  Spatial Analysis"),
    ("Forecast & Monitoring", "🤖  AI Forecast (1–6h)"),
    ("Explainable AI", "💡  Info Hub (SHAP)"),
    ("Causal / Lag Analysis", "🔗  Causal / PCMCI"),
    ("System & Evidence", "⚙️  Workspace & API"),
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
if selected_engine == "GAT-BiLSTM-AT (Per-Pollutant)":
    if gat_status["ready"]:
        try:
            gat_service = get_gat_service(
                str(gat_status["artifacts_path"]),
                str(gat_status["dataset_path"]) if gat_status["dataset_path"] else "",
            )
            active_engine = "GAT-BiLSTM-AT"
            mode_lbl = "Live PyTorch" if gat_status["live_ready"] else "Artifact ZIP"
            st.sidebar.success(f"GAT-BiLSTM-AT aktif ({mode_lbl} • 6 model)")
        except Exception as exc:
            st.sidebar.warning(f"Gagal load GAT-BiLSTM-AT ({exc}). Fallback ke Transformer.")
    else:
        st.sidebar.warning("GAT-BiLSTM-AT belum siap — fallback ke Transformer.\n- " + "\n- ".join(gat_status["missing"]))

stations = sorted(df["Station_Name"].dropna().unique().tolist())
station = st.sidebar.selectbox("Stasiun AQMS", stations)
sdf = station_rows(df, station)
dt_opts = sdf["datetime"].dropna().sort_values().tolist()
selected_dt = st.sidebar.selectbox(
    "Waktu observasi (t0)",
    dt_opts,
    index=len(dt_opts) - 1,
    format_func=lambda x: pd.Timestamp(x).strftime("%d %b %Y • %H:%M"),
)

row = sdf[sdf["datetime"] == selected_dt].iloc[-1]
X = feature_row(row)
if active_engine == "GAT-BiLSTM-AT" and gat_service is not None:
    pred, _ = predict_six_pollutants(gat_service, station, target_dt=selected_dt)
else:
    pred = transformer_engine.predict_frame(X).iloc[0].to_dict()

# ---------------- SaaS Topbar & Page Router ----------------
PAGE_META = {
    "Dashboard": ("Air Quality Overview & AQMS Map", "Pemantauan 6 polutan, zona dispersi spasial 2 km, dan profil traffic harian Jakarta"),
    "Spatial Distribution": ("Spatial Distribution Analysis", "Sebaran spasial polutan berbasis kepadatan lalu lintas pada tanggal & jam yang sama"),
    "Forecast & Monitoring": ("AI Forecast (1–6 Hours)", "Prakiraan dampak kepadatan traffic terhadap kualitas udara & peringatan dini"),
    "Explainable AI": ("Explainable AI (SHAP)", "Kontribusi fitur meteorologi, lalu lintas, dan temporal terhadap prediksi model"),
    "Causal / Lag Analysis": ("Causal & Lag Analysis (PCMCI)", "Hubungan kondisional antar variabel lintas stasiun pada lag waktu"),
    "System & Evidence": ("Workspace, API & Model Validation", "Konfigurasi tenant, dokumentasi endpoint API, dan evaluasi model AI"),
}
p_title, p_sub = PAGE_META.get(page, ("AI AIR-JAK", "Urban Air Quality Intelligence"))
render_saas_topbar(
    page_title=p_title,
    page_subtitle=p_sub,
    tenant_name=tenant.name,
    active_engine=active_engine,
)

ctx = {
    "base_dir": BASE,
    "df": df,
    "stations": stations,
    "station": station,
    "sdf": sdf,
    "selected_dt": selected_dt,
    "row": row,
    "X": X,
    "pred": pred,
    "quantiles": quantiles,
    "engine": transformer_engine,
    "active_engine": active_engine,
    "gat_status": gat_status,
    "gat_service": gat_service,
    "tenant": tenant,
}

PAGE_ROUTES = {
    "Dashboard": render_dashboard_page,
    "Spatial Distribution": render_spatial_page,
    "Forecast & Monitoring": render_forecast_page,
    "Explainable AI": render_explainability_page,
    "Causal / Lag Analysis": render_causal_page,
    "System & Evidence": render_workspace_admin_page,
}
PAGE_ROUTES.get(page, render_dashboard_page)(ctx)

if tenant.tenant_id == "dishub-dki" and page in ("Dashboard", "Forecast & Monitoring"):
    render_dishub_policy_simulator(ctx)

st.divider()
st.caption(
    f"AI AIR-JAK SaaS Platform • Workspace: {tenant.name} ({tenant.plan}) • "
    f"Active Engine: {active_engine} • Multi-Pollutant Urban Air Quality Intelligence for DKI Jakarta."
)
