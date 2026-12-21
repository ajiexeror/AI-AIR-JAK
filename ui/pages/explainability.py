"""SaaS Pages 4 & 5 — Explainable AI (SHAP) & Causal Lag Analysis (PCMCI)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.gat_bilstm_adapter import get_grouped_shap
from src.transformer_numpy import POLLUTANTS


def render_explainability_page(ctx: dict) -> None:
    base_dir = ctx["base_dir"]
    station = ctx["station"]
    active_engine = ctx["active_engine"]
    gat_service = ctx["gat_service"]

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
                    top,
                    x=val_col,
                    y=feat_col,
                    orientation="h",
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
        st.subheader("Global SHAP Explanation (Transformer Multi-Pollutant)")
        p = st.selectbox("Target pollutant", POLLUTANTS)
        shap_file = base_dir / "data" / f"shap_importance_{p.replace('.', '_')}.csv"
        imp = pd.read_csv(shap_file)
        top = imp.head(15).sort_values("Mean_Abs_SHAP")
        fig = px.bar(top, x="Mean_Abs_SHAP", y="Feature", orientation="h", title=f"Top SHAP features — {p}", color_discrete_sequence=["#1d7a74"])
        fig.update_layout(font=dict(color="#1e293b", family="Poppins, sans-serif"), paper_bgcolor="#ffffff", plot_bgcolor="#ffffff")
        st.plotly_chart(fig, use_container_width=True)

        total = imp["Mean_Abs_SHAP"].sum()
        traffic = imp[imp["Feature"].isin(["Speed_lag_1", "Congestion Level_lag_1"])]["Mean_Abs_SHAP"].sum()
        spatial = imp[imp["Feature"].isin(["x_km", "y_km"])]["Mean_Abs_SHAP"].sum()
        auto = imp[imp["Feature"] == f"{p}_lag_1"]["Mean_Abs_SHAP"].sum()
        c1, c2, c3 = st.columns(3)
        c1.metric("Target lag contribution", f"{100 * auto / total:.1f}%")
        c2.metric("Traffic contribution*", f"{100 * traffic / total:.1f}%")
        c3.metric("Spatial contribution*", f"{100 * spatial / total:.1f}%")
        st.caption("*Share is calculated within the displayed research SHAP table, not a causal effect.")
        st.warning("SHAP explains model use of features. It does not by itself establish physical causality.")


def render_causal_page(ctx: dict) -> None:
    base_dir = ctx["base_dir"]
    st.subheader("PCMCI-Derived Lagged Conditional Relationships")
    pc = pd.read_csv(base_dir / "data" / "PCMCI_AQI_Jakarta_2024_Global_Summary.csv")
    target = st.selectbox("Target Pollutant", POLLUTANTS)
    sub = pc[pc["Target"] == target].sort_values(["Stations_Significant", "Mean_p_value"], ascending=[False, True])

    if sub.empty:
        st.info("No displayed aggregated PCMCI relationship for this target in the notebook summary.")
    else:
        fig = px.bar(
            sub,
            x="Mean_Strength",
            y="Source",
            orientation="h",
            hover_data=["Lag_h", "Stations_Significant", "Mean_p_value"],
            title=f"Aggregated lag-1 PCMCI relationships — {target}",
            color_discrete_sequence=["#163d47"],
        )
        fig.update_layout(font=dict(color="#1e293b", family="Poppins, sans-serif"), paper_bgcolor="#ffffff", plot_bgcolor="#ffffff")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(sub.round(4), use_container_width=True, hide_index=True)
    st.caption(
        "Interpretation: statistically supported lagged conditional association in the research workflow. "
        "Do not automatically interpret each edge as direct physical causation."
    )
