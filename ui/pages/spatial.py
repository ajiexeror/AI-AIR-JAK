"""SaaS Page 2 — Spatial Distribution Analysis (Traffic-Driven Same-Hour GIS & Overlay)."""

from __future__ import annotations

import inspect
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st

from src.spatial_analysis import (
    GIS_TRAFFIC_COLORSCALE,
    build_concentric_ring_analysis,
    build_interstation_distance_matrix,
    build_traffic_driven_spatial_surface,
    get_same_hour_station_snapshot,
)
from src.traffic_corridors import AQMS_CORRIDORS
from src.transformer_numpy import POLLUTANTS
from ui.theme import render_kpi_card


def render_spatial_page(ctx: dict) -> None:
    df = ctx["df"]
    stations = ctx["stations"]
    station = ctx["station"]

    st.subheader("Spatial Distribution Analysis — Sebaran Polutan Berbasis Traffic (Jam Sama)")
    st.caption(
        "Memodelkan sebaran spasial polutan secara kontinu (Hijau → Kuning → Oranye → Merah) di area coverage "
        "stasiun AQMS berdasarkan tinggi kemacetan/traffic pada tanggal & jam yang sama, digabung dengan interpolasi IDW."
    )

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
        sp_date = st.date_input("Tanggal Observasi", value=default_sp_date, min_value=all_dates[0], max_value=all_dates[-1], key="sp_date")
    with fc5:
        sp_hour = st.slider("Jam (WIB)", min_value=0, max_value=23, value=18, step=1, key="sp_hour")

    target_ts = pd.Timestamp(sp_date) + pd.Timedelta(hours=int(sp_hour))
    sp_snap = get_same_hour_station_snapshot(df, target_ts, sp_pollutant)

    tw_col1, tw_col2 = st.columns([1.4, 1.0])
    with tw_col1:
        st.info(f"Waktu analisis: **{target_ts.strftime('%d %B %Y • %H:00 WIB')}** — Coverage **{sp_station}** (radius **{sp_radius:.1f} km**)")
    with tw_col2:
        traffic_weight = st.slider("Sensitivitas Pengaruh Traffic", min_value=0.10, max_value=0.80, value=0.45, step=0.05, key="sp_trf_w")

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

    focus_snap = sp_snap if sp_station == "All Stations" else sp_snap[sp_snap["Station_Name"] == sp_station]
    avg_cong = float(focus_snap["Congestion_pct"].mean()) if not focus_snap.empty else 0.0
    avg_spd = float(focus_snap["Speed_kmh"].mean()) if not focus_snap.empty else 0.0
    z_min = surface.get("z_min", 0.0)
    z_max = surface.get("z_max", 0.0)
    peak_boost = surface.get("peak_boost_pct", 0.0)
    total_cov_km2 = float(np.pi * (sp_radius ** 2) * st_cnt)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(f"Peak {sp_pollutant} (Zona Traffic)", f"{z_max:.1f}", f"Range: {z_min:.1f} – {z_max:.1f} (+{peak_boost:.1f}% koridor)")
    with k2:
        render_kpi_card(f"Congestion ({sp_hour:02d}:00 WIB)", f"{avg_cong:.1f}%", f"Avg Speed: {avg_spd:.1f} km/h")
    with k3:
        render_kpi_card("Coverage Area", f"{total_cov_km2:.1f} km²", f"Radius {sp_radius:.1f} km × {st_cnt} stasiun")
    with k4:
        render_kpi_card("Traffic Impact Weight", f"{int(traffic_weight * 100)}%", "Gaussian corridor plume + IDW")

    st.markdown("")
    viz_left, viz_right = st.columns([1.05, 1.15], gap="large")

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
                    colorbar=dict(title=dict(text=sp_pollutant, font=dict(color="#1e293b")), tickfont=dict(color="#1e293b")),
                    hovertemplate="Lon: %{x:.4f}<br>Lat: %{y:.4f}<br>Est. " + sp_pollutant + ": <b>%{z:.1f}</b><extra></extra>",
                )
            )
            cor_stations = [sp_station] if sp_station != "All Stations" else sp_snap["Station_Name"].tolist()
            for sname in cor_stations:
                for cor in AQMS_CORRIDORS.get(sname, []):
                    fig_gis.add_trace(
                        go.Scatter(
                            x=[p[0] for p in cor["path"]],
                            y=[p[1] for p in cor["path"]],
                            mode="lines",
                            line=dict(color="rgba(15, 23, 42, 0.55)", width=2.2),
                            hoverinfo="text",
                            text=f"{cor['corridor']} ({cor['road_class']})",
                            showlegend=False,
                        )
                    )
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
                title=dict(text=f"Kontur Spasial {sp_pollutant} vs Traffic — {sp_station} ({target_ts.strftime('%d %b %Y %H:%M')})", font=dict(color="#1e293b", size=13)),
                font=dict(color="#1e293b", family="Poppins, sans-serif"),
                height=470,
                margin=dict(l=45, r=15, t=42, b=38),
                paper_bgcolor="#ffffff",
                plot_bgcolor="#f8fafc",
                xaxis=dict(title="Longitude", tickfont=dict(color="#475569"), showgrid=False),
                yaxis=dict(title="Latitude", tickfont=dict(color="#475569"), scaleanchor="x", scaleratio=1, showgrid=False),
                annotations=[dict(x=0.97, y=0.97, xref="paper", yref="paper", text="▲ N", showarrow=False, font=dict(size=14, color="#0f172a"), bgcolor="rgba(255,255,255,0.8)", bordercolor="#cbd5e1", borderwidth=1)],
            )
            st.plotly_chart(fig_gis, use_container_width=True)

    with viz_right:
        st.markdown(f"### Peta Overlay Jalan & Coverage Area ({sp_radius:.1f} km)")
        sp_map_df = sp_snap.copy()
        sp_map_df["tooltip_title"] = sp_map_df["Station_Name"].map(lambda s: f"AQMS: {s}")
        sp_map_df["tooltip_line1"] = sp_map_df.apply(lambda r: f"{sp_pollutant}: {r['Pollutant_Value']:.1f} ({r['Match_Type']})", axis=1)
        sp_map_df["tooltip_line2"] = sp_map_df.apply(lambda r: f"Speed: {r['Speed_kmh']} km/h | Congestion: {r['Congestion_pct']}%", axis=1)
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
            c_lat, c_lon, z_lvl = float(sp_map_df["Latitude"].mean()), float(sp_map_df["Longitude"].mean()), 10.4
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
        for rm in sorted(set([int(r * 1000) for r in [0.5, 1.0, 2.0, sp_radius] if r <= sp_radius])):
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
        sp_layers.extend(
            [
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
                ),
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
                ),
            ]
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
        sp_kwargs = {"use_container_width": True}
        if "key" in inspect.signature(st.pydeck_chart).parameters:
            sp_kwargs["key"] = f"spatial_map_{sp_pollutant}_{sp_station}_{sp_radius}_{sp_date}_{sp_hour}_{traffic_weight}"
        st.pydeck_chart(sp_deck, **sp_kwargs)
        st.caption(f"Skala Warna Kontinu (Relatif Lokal): 🟢 Rendah ({z_min:.1f}) → 🟡 Sedang → 🟠 Tinggi → 🔴 Hotspot Traffic ({z_max:.1f})")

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
        hourly_sync = day_df.groupby("hour", as_index=False).agg(Pollutant=(sp_pollutant, "mean"), Congestion=("Cong_pct", "mean"))
        fig_sync = go.Figure()
        fig_sync.add_trace(go.Bar(x=hourly_sync["hour"], y=hourly_sync["Congestion"], name="Traffic Congestion (%)", marker_color="rgba(255, 123, 0, 0.45)", yaxis="y2"))
        fig_sync.add_trace(go.Scatter(x=hourly_sync["hour"], y=hourly_sync["Pollutant"], name=f"{sp_pollutant} Observed", mode="lines+markers", line=dict(color="#163d47", width=2.6), marker=dict(size=7, color="#dc2626")))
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
            yaxis2=dict(title="Congestion (%)", overlaying="y", side="right", range=[0, 120], tickfont=dict(color="#ea580c")),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        )
        st.plotly_chart(fig_sync, use_container_width=True)
        st.dataframe(
            sp_snap[["Station_Name", "Pollutant_Value", "Speed_kmh", "Congestion_pct", "Land_Use", "Match_Type"]].rename(
                columns={"Station_Name": "AQMS", "Pollutant_Value": sp_pollutant, "Speed_kmh": "Speed (km/h)", "Congestion_pct": "Congestion (%)", "Land_Use": "Land-Use", "Match_Type": "Sync"}
            ),
            use_container_width=True,
            hide_index=True,
        )

    with b2:
        st.markdown("### Ring Coverage & Inter-Station Distance")
        if not ring_df.empty:
            st.dataframe(
                ring_df.rename(columns={"Ring": "Zona Radius", "Ring_Area_km2": "Luas (km²)", "Mean_Est": f"Mean {sp_pollutant}", "Max_Est": f"Peak {sp_pollutant}", "Mean_Traffic_Idx": "Traffic Index"}),
                use_container_width=True,
                hide_index=True,
            )
        fig_dist = px.imshow(dist_mat, text_auto=".1f", color_continuous_scale="Teal", aspect="auto")
        fig_dist.update_layout(
            title=dict(text="Matriks Jarak Antar Stasiun AQMS (km)", font=dict(color="#1e293b", size=14)),
            font=dict(color="#1e293b", family="Poppins, sans-serif"),
            height=295,
            margin=dict(l=20, r=20, t=40, b=20),
            paper_bgcolor="#ffffff",
            plot_bgcolor="#ffffff",
        )
        st.plotly_chart(fig_dist, use_container_width=True)
