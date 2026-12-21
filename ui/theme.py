"""SaaS Design System — Clean Light Enterprise UI (Poppins + Deep-Teal Accent #163d47)."""

from __future__ import annotations

import streamlit as st
from src.data_service import relative_risk
from src.transformer_numpy import POLLUTANTS

SAAS_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap');

:root {
  --brand: #163d47;
  --brand-accent: #1d7a74;
  --brand-soft: #e6f4f1;
  --bg-main: #f5f7fa;
  --bg-sidebar: #c5dbe0;
  --card-bg: #ffffff;
  --border: #e2e8f0;
  --sidebar-border: #9cbcc4;
  --ink: #0f172a;
  --ink-secondary: #475569;
}

/* Apply Poppins safely WITHOUT overriding Streamlit's Material Symbols icon font */
html, body, .stApp,
p, h1, h2, h3, h4, h5, label, input, textarea, button, li, td, th {
  font-family: 'Poppins', -apple-system, BlinkMacSystemFont, sans-serif;
}

.stApp {
  background-color: var(--bg-main) !important;
  color: var(--ink) !important;
}

/* Keep top Streamlit header clean & non-overlapping */
[data-testid="stHeader"] {
  background-color: rgba(245, 247, 250, 0.92) !important;
  backdrop-filter: blur(6px);
  border-bottom: 1px solid #e2e8f0;
}

/* Generous top padding so SaaS topbar is NEVER clipped under stHeader */
.block-container {
  padding-top: 3.8rem !important;
  padding-bottom: 2.5rem !important;
  padding-left: 2rem !important;
  padding-right: 2rem !important;
  max-width: 1480px;
}

/* Medium Slate-Teal SaaS Sidebar (Richer tone with crisp contrast for white inputs & dark-teal active pill) */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #c8dde1 0%, #b3ced4 100%) !important;
  border-right: 1px solid var(--sidebar-border) !important;
}
[data-testid="stSidebar"] > div:first-child {
  padding-top: 1rem;
}
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label {
  color: #0e2a32 !important;
}
[data-testid="stSidebar"] .stCaption,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
  color: #294c56 !important;
}

/* Sidebar Navigation Buttons (Left-aligned, Deep-Teal active pill) */
[data-testid="stSidebar"] .stButton > button {
  width: 100%;
  display: flex !important;
  justify-content: flex-start !important;
  align-items: center !important;
  text-align: left !important;
  background: transparent !important;
  border: 1px solid transparent !important;
  border-radius: 9px !important;
  padding: 0.55rem 0.9rem !important;
  font-weight: 500 !important;
  font-size: 0.88rem !important;
  color: #1e3a42 !important;
  transition: background-color 0.15s ease, color 0.15s ease;
}
[data-testid="stSidebar"] .stButton > button p {
  color: #1e3a42 !important;
  margin: 0 !important;
  text-align: left !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(255, 255, 255, 0.72) !important;
  color: var(--brand) !important;
}
[data-testid="stSidebar"] .stButton > button:hover p {
  color: var(--brand) !important;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  background: var(--brand) !important;
  border-color: var(--brand) !important;
  color: #ffffff !important;
  font-weight: 600 !important;
  box-shadow: 0 2px 6px rgba(22, 61, 71, 0.18);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] p {
  color: #ffffff !important;
  font-weight: 600 !important;
}

/* Inputs & Selectboxes (Crisp white surface, dark text) */
[data-baseweb="select"] > div,
[data-baseweb="input"] > div,
[data-baseweb="base-input"],
input {
  background-color: #ffffff !important;
  color: #0f172a !important;
  border-color: #cbd5e1 !important;
  border-radius: 8px !important;
}
[data-baseweb="select"] span,
[data-baseweb="select"] svg {
  color: #0f172a !important;
  fill: #0f172a !important;
}

/* Main area readable dark text */
[data-testid="stMain"] h1,
[data-testid="stMain"] h2,
[data-testid="stMain"] h3,
[data-testid="stMain"] h4,
[data-testid="stMain"] [data-testid="stWidgetLabel"] p,
[data-testid="stMain"] [data-testid="stRadio"] p {
  color: var(--ink) !important;
}

/* Clean SaaS Page Header / Topbar */
.saas-topbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-left: 4px solid var(--brand);
  border-radius: 12px;
  padding: 16px 22px;
  margin-bottom: 20px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.saas-topbar-title {
  margin: 0;
  font-size: 1.32rem;
  font-weight: 700;
  color: #0f172a !important;
  line-height: 1.25;
}
.saas-topbar-sub {
  margin: 4px 0 0 0;
  font-size: 0.84rem;
  color: #64748b !important;
}
.saas-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.saas-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155 !important;
  font-size: 0.78rem;
  font-weight: 600;
}
.saas-pill-brand {
  background: #e6f4f1;
  border-color: #b5e0d8;
  color: #163d47 !important;
}

/* KPI & Pollutant Cards */
.pollutant-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 15px 17px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.pollutant-name {
  font-size: 0.76rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: #64748b !important;
  margin-bottom: 6px;
}
.pollutant-val {
  font-size: 1.70rem;
  font-weight: 700;
  color: #0f172a !important;
  line-height: 1.15;
  margin-bottom: 9px;
}
.risk-pill {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
}
.risk-pill.risk-low { background: #dcfce7; color: #166534 !important; }
.risk-pill.risk-moderate { background: #fef3c7; color: #92400e !important; }
.risk-pill.risk-high { background: #ffedd5; color: #9a3412 !important; }
.risk-pill.risk-very-high { background: #f3e8ff; color: #6b21a8 !important; }

.small-note { font-size: 0.80rem; color: #64748b !important; }

/* Plotly chart containers as clean SaaS white cards */
[data-testid="stMain"] [data-testid="stPlotlyChart"] {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 8px 10px 4px 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
}

/* Primary action & export buttons */
[data-testid="stMain"] .stDownloadButton > button {
  background-color: var(--brand) !important;
  color: #ffffff !important;
  border: none !important;
  border-radius: 8px !important;
  font-weight: 500 !important;
  font-size: 0.84rem !important;
}
[data-testid="stMain"] .stDownloadButton > button p {
  color: #ffffff !important;
}
</style>
"""


def inject_saas_theme() -> None:
    st.markdown(SAAS_CSS, unsafe_allow_html=True)


def render_saas_topbar(page_title: str, page_subtitle: str, tenant_name: str, active_engine: str) -> None:
    st.markdown(
        f"""
        <div class="saas-topbar">
          <div>
            <div class="saas-topbar-title">{page_title}</div>
            <div class="saas-topbar-sub">{page_subtitle}</div>
          </div>
          <div class="saas-pills">
            <span class="saas-pill">{tenant_name}</span>
            <span class="saas-pill saas-pill-brand">Model: {active_engine}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtitle: str = "", badge_text: str = "", badge_cls: str = "risk-low") -> None:
    badge_html = f'<span class="risk-pill {badge_cls}">{badge_text}</span>' if badge_text else f'<div class="small-note">{subtitle}</div>'
    st.markdown(
        f"""
        <div class="pollutant-card">
          <div class="pollutant-name">{label}</div>
          <div class="pollutant-val" style="font-size:1.45rem;">{value}</div>
          {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_pollutant_metric_grid(pred: dict[str, float], quantiles: dict, title: str = "Model estimate") -> None:
    st.subheader(title)
    cols = st.columns(6)
    cls_map = {
        "Low": "risk-low",
        "Moderate": "risk-moderate",
        "High": "risk-high",
        "Very High": "risk-very-high",
    }
    for col, p in zip(cols, POLLUTANTS):
        r = relative_risk(pred[p], quantiles[p])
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
    st.caption("Risk = relative screening based on historical distribution in the operational dataset; not an official ISPU classification.")
