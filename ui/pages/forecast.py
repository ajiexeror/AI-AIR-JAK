"""SaaS Page 3 — AI Forecast (1–6 Hours Traffic-Informed Rollout & Early Warning)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.forecast_service import (
    TRAFFIC_SCENARIOS,
    evaluate_early_warning,
    forecast_traffic_air_1_to_6h,
    load_pollutant_rmse,
)
from src.transformer_numpy import POLLUTANTS
from ui.theme import render_kpi_card, render_pollutant_metric_grid


def render_forecast_page(ctx: dict) -> None:
    base_dir = ctx["base_dir"]
    station = ctx["station"]
    sdf = ctx["sdf"]
    row = ctx["row"]
    engine = ctx["engine"]
    pred = ctx["pred"]
    quantiles = ctx["quantiles"]

    st.subheader(f"AI Forecast 1–6 Jam: Pantauan Dampak Traffic terhadap Kualitas Udara — {station}")
    st.caption(
        "Prakiraan multi-step rekursif (t+1h hingga t+6h) yang menggabungkan proyeksi diurnal meteorologi & lalu lintas "
        "stasiun dengan simulasi skenario kepadatan traffic dan sistem peringatan dini."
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

    rmse_map = load_pollutant_rmse(base_dir / "data" / "runtime_test_metrics_per_pollutant.csv")
    fc_res = forecast_traffic_air_1_to_6h(
        engine=engine,
        station_df=sdf,
        base_row=row,
        quantiles=quantiles,
        horizon=horizon_h,
        speed_delta_pct=spd_delta,
        congestion_delta_pct=cong_delta,
        rmse_map=rmse_map,
    )
    fc_df = fc_res["forecast_df"]
    audit_df = fc_res["audit_df"]
    origin_dt = fc_res["origin_dt"]
    ew = evaluate_early_warning(fc_df, pollutant, quantiles)

    min_spd = float(fc_df["Speed_kmh"].min())
    base_mean_pol = float(fc_df[f"{pollutant}_baseline"].mean())
    delta_pct = (ew["avg_delta"] / max(base_mean_pol, 1e-6)) * 100.0
    delta_sign = "+" if ew["avg_delta"] >= 0 else ""

    fk1, fk2, fk3, fk4 = st.columns(4)
    with fk1:
        render_kpi_card(
            f"Peak {pollutant} (1–{horizon_h}h)",
            f"{ew['peak_val']:.1f}",
            badge_text=f"{ew['risk_lvl']} • {ew['peak_lead']} ({ew['peak_time']})",
            badge_cls=ew["badge_cls"],
        )
    with fk2:
        render_kpi_card("Dampak Traffic (Δ vs Baseline)", f"{delta_sign}{ew['avg_delta']:.2f}", f"Rata-rata 1–{horizon_h}h ({delta_sign}{delta_pct:.1f}%)")
    with fk3:
        render_kpi_card(f"Peak Traffic (1–{horizon_h}h)", f"{ew['peak_cong']:.1f}%", f"Min Speed: {min_spd:.1f} km/h")
    with fk4:
        render_kpi_card("Early Warning Status", ew["status"], f"Origin: {origin_dt.strftime('%d %b %Y %H:%M')}")

    st.markdown("")
    if ew["status"] in ("SIAGA", "WASPADA"):
        st.warning(f"**Rekomendasi Operasional ({ew['status']}):** {ew['action']}")
    else:
        st.success(f"**Status Operasional ({ew['status']}):** {ew['action']}")

    recent_12h = sdf[sdf["datetime"] <= origin_dt].tail(12).copy()
    fig_fc = go.Figure()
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

    origin_val = float(pd.to_numeric(row.get(pollutant), errors="coerce"))
    if np.isnan(origin_val):
        origin_val = float(pred[pollutant])
    base_x = [origin_dt] + fc_df["forecast_dt"].tolist()
    base_y = [origin_val] + fc_df[f"{pollutant}_baseline"].tolist()
    scen_y = [origin_val] + fc_df[pollutant].tolist()

    fig_fc.add_trace(go.Scatter(x=base_x, y=base_y, name=f"Forecast Baseline ({pollutant})", mode="lines+markers", line=dict(color="#0f766e", width=2.2, dash="dash"), marker=dict(size=6, color="#0f766e")))
    fig_fc.add_trace(go.Scatter(x=base_x, y=scen_y, name=f"Forecast Skenario Traffic ({pollutant})", mode="lines+markers", line=dict(color="#dc2626", width=2.8), marker=dict(size=8, color="#dc2626", line=dict(color="#ffffff", width=1.5))))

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
        title=dict(text=f"Forecast {pollutant} (t+1h s/d t+{horizon_h}h) vs Traffic Congestion — {station}", font=dict(color="#1e293b", size=14), x=0.0, y=0.96),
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
        st.caption(f"Backtest historis tersedia ({len(act_valid)}/{horizon_h} jam cocok): Baseline Rollout MAE = **{bt_mae:.2f}**, RMSE = **{bt_rmse:.2f}**.")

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
        st.download_button(
            "Export 1–6h Forecast (CSV)",
            data=tbl.to_csv(index=False).encode("utf-8"),
            file_name=f"airjak_forecast_{station.lower()}_{horizon_h}h.csv",
            mime="text/csv",
        )

    with fc_b2:
        st.markdown(f"### Dampak Traffic pada 6 Polutan (Δ Rata-rata 1–{horizon_h}h)")
        sens_rows = []
        for p in POLLUTANTS:
            d_mean = float(fc_df[f"{p}_delta"].mean())
            b_mean = float(fc_df[f"{p}_baseline"].mean())
            sens_rows.append({"Pollutant": p, "Delta_Mean": round(d_mean, 2), "Delta_Pct": round((d_mean / max(b_mean, 1e-6)) * 100.0, 1)})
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
    render_pollutant_metric_grid(pred, quantiles, "Snapshot estimasi 6 polutan pada origin timestamp (t0)")

    with st.expander("Input Audit Trail — 22 Fitur Model per Horizon (t+1h s/d t+6h)"):
        st.dataframe(audit_df, use_container_width=True, hide_index=True)
