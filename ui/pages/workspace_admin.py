"""SaaS Page 6 — Workspace Admin, API Gateway Docs, Model Diagnostics & Policy Simulator."""

from __future__ import annotations

import os
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from src.gat_bilstm_adapter import get_gat_metrics
from src.transformer_numpy import FEATURES, POLLUTANTS
from ui.theme import render_kpi_card


def render_workspace_admin_page(ctx: dict) -> None:
    base_dir = ctx["base_dir"]
    df = ctx["df"]
    pred = ctx["pred"]
    active_engine = ctx["active_engine"]
    gat_status = ctx["gat_status"]
    gat_service = ctx["gat_service"]
    tenant = ctx["tenant"]
    backend_mode = os.environ.get("DATA_BACKEND", "csv").upper()
    source_mode = os.environ.get("DATA_SOURCE_MODE", "dummy").upper()

    st.subheader("Workspace Settings, API Integration & Model Diagnostics")
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Organization Tenant", tenant.name, f"Tenant ID: {tenant.tenant_id}")
    with k2:
        render_kpi_card("Subscription Tier", tenant.plan, f"Default Guideline: {tenant.default_guideline}")
    with k3:
        render_kpi_card("Active AI Engine", active_engine, f"GAT Mode: {gat_status['mode']}")
    with k4:
        render_kpi_card("Data Platform", backend_mode, f"ETL Mode: {source_mode}")

    st.markdown("")
    tab_sys, tab_models, tab_api = st.tabs(["System Readiness", "Model Validation & Graph", "SaaS API & Connectors"])

    with tab_sys:
        model_ok = (base_dir / "model" / "best_model_Transformer.weights.h5").exists()
        checks = [
            ["Active Model Engine", active_engine],
            ["GAT-BiLSTM-AT artifacts detected (*GAT_BiLSTM*.zip)", str(gat_status["artifacts_path"] is not None)],
            ["GAT-BiLSTM-AT execution mode", gat_status["mode"]],
            ["GAT-BiLSTM-AT PyTorch & sklearn installed", str(gat_status["torch_installed"] and gat_status["sklearn_installed"])],
            ["Trained Transformer weights packaged (.h5)", str(model_ok)],
            ["22 research features implemented", str(len(FEATURES) == 22)],
            ["Six pollutant outputs finite", str(len(pred) == 6 and bool(np.isfinite(list(pred.values())).all()))],
            ["Five AQMS stations represented", str(df["Station_Name"].nunique() == 5)],
            ["SHAP & PCMCI research outputs packaged", str((base_dir / "data" / "PCMCI_AQI_Jakarta_2024_Global_Summary.csv").exists())],
        ]
        st.dataframe(pd.DataFrame(checks, columns=["Platform Check", "Status"]), use_container_width=True, hide_index=True)

    with tab_models:
        if active_engine == "GAT-BiLSTM-AT" and gat_service is not None:
            st.markdown("### GAT-BiLSTM-AT Held-Out Evaluation (6 Independent Models)")
            gm = get_gat_metrics(gat_service)
            if gm.get("overall") is not None and not gm["overall"].empty:
                st.markdown("**Overall Test Summary (`metric_overall.csv`)**")
                st.dataframe(gm["overall"].round(4), use_container_width=True, hide_index=True)
            if gm.get("per_pollutant") is not None and not gm["per_pollutant"].empty:
                st.markdown("**Per-Pollutant Held-Out Test Metrics**")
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
            st.markdown("---")

        st.markdown("### Transformer Multi-Pollutant Baseline Validation")
        nbm = pd.read_csv(base_dir / "data" / "notebook_reported_metrics.csv")
        rt = pd.read_csv(base_dir / "data" / "runtime_validation_summary.csv")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown("**Notebook Reported Metrics**")
            st.dataframe(nbm.round(4), use_container_width=True, hide_index=True)
        with c2:
            st.markdown("**Pure-NumPy Runtime Check**")
            st.dataframe(rt.round(4), use_container_width=True, hide_index=True)

    with tab_api:
        st.markdown("### REST API Gateway & ETL Orchestration (`/api/v1/*`)")
        api_base = os.environ.get("PUBLIC_API_URL", "http://localhost:8000")
        st.info(f"Swagger Interactive API Docs: **{api_base}/docs**  |  Tenant Scope: **{tenant.tenant_id}**")
        endpoints_df = pd.DataFrame(
            [
                ["GET", "/health", "Service & PostgreSQL healthcheck"],
                ["GET", "/api/v1/tenants", "List configured SaaS tenant workspaces"],
                ["GET", "/api/v1/stations", "Metadata 5 stasiun AQMS Jakarta"],
                ["GET", "/api/v1/observations", "Query latest merged hourly observations"],
                ["POST", "/api/v1/ingest/era5", "Fetch & interpolate Copernicus ERA5 meteorology"],
                ["POST", "/api/v1/ingest/tomtom", "Fetch TomTom traffic speed & congestion"],
                ["POST", "/api/v1/ingest/aqms", "Ingest DLH/KLHK 6-pollutant observations"],
                ["POST", "/api/v1/ingest/dishub", "Ingest Dishub DKI vehicle volume"],
                ["POST", "/api/v1/etl/run-all", "Run full 4-source ETL + PostgreSQL upsert"],
            ],
            columns=["Method", "Route", "Description"],
        )
        st.dataframe(endpoints_df, use_container_width=True, hide_index=True)
        st.code(
            f'curl -X POST "{api_base}/api/v1/etl/run-all" \\\n'
            f'  -H "Content-Type: application/json" \\\n'
            f'  -H "X-API-Key: <YOUR_SAAS_API_KEY>" \\\n'
            f'  -d \'{{"mode": "dummy", "hours": 24, "upsert_db": true}}\'',
            language="bash",
        )


def render_dishub_policy_simulator(ctx: dict) -> None:
    """Reusable Traffic Policy Sensitivity Simulator shown for Dishub DKI workspace."""
    row = ctx["row"]
    X = ctx["X"]
    engine = ctx["engine"]
    pred = ctx["pred"]

    st.divider()
    st.subheader("Traffic Policy Sensitivity Simulator (Dishub DKI)")
    st.caption("Model-based sensitivity only — not a guaranteed causal effect.")
    c1, c2 = st.columns(2)
    speed0 = float(row["Speed_lag_1"])
    cong0 = float(row["Congestion Level_lag_1"])
    speed = c1.slider("Scenario vehicle speed (lag-1)", 0.0, max(100.0, speed0 * 2), speed0, 1.0)
    cong = c2.slider("Scenario congestion (lag-1)", 0.0, max(300.0, cong0 * 2), cong0, 1.0)

    Xs = X.copy()
    Xs.loc[0, "Speed_lag_1"] = speed
    Xs.loc[0, "Congestion Level_lag_1"] = cong
    scen = engine.predict_frame(Xs).iloc[0]
    cmp = pd.DataFrame(
        {
            "Pollutant": POLLUTANTS,
            "Baseline": [pred[p] for p in POLLUTANTS],
            "Scenario": [float(scen[p]) for p in POLLUTANTS],
        }
    )
    cmp["Difference"] = cmp["Scenario"] - cmp["Baseline"]
    st.dataframe(cmp.round(2), use_container_width=True, hide_index=True)
