"""SaaS Page 1 — Map & Overview (Air Aware Layout + 2 km Spatial Dispersion & Traffic Behaviour)."""

from __future__ import annotations

import inspect
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st

from src.spatial_analysis import build_traffic_dispersion_polygons, polygons_df_to_geojson
from src.traffic_corridors import build_2km_traffic_corridors, build_diurnal_traffic_profile
from src.transformer_numpy import POLLUTANTS
from ui.theme import render_pollutant_metric_grid


def render_dashboard_page(ctx: dict) -> None:
    df = ctx["df"]
    stations = ctx["stations"]
    station = ctx["station"]
    pred = ctx["pred"]
    quantiles = ctx["quantiles"]
    active_engine = ctx["active_engine"]
    tenant = ctx["tenant"]

    col_left, col_right = st.columns([1.05, 1.15], gap="large")

    with col_left:
        c_loc, c_per = st.columns(2)
        station_opts = ["All Stations"] + stations
        default_idx = station_opts.index(station) if station in station_opts else 0
        with c_loc:
            dash_station = st.selectbox("Showing data for", station_opts, index=default_idx)

        if dash_station == "All Stations":
            st_df = df.dropna(subset=["datetime"]).sort_values("datetime")
            default_end = st_df.groupby("Station_Name")["datetime"].max().min().date()
        else:
            st_df = df[df["Station_Name"] == dash_station].dropna(subset=["datetime"]).sort_values("datetime")
            default_end = st_df["datetime"].max().date()

        min_d = st_df["datetime"].min().date()
        max_d = st_df["datetime"].max().date()
        default_start = max(min_d, (pd.Timestamp(default_end) - pd.Timedelta(days=7)).date())
        with c_per:
            date_range = st.date_input("Period of time", value=(default_start, default_end), min_value=min_d, max_value=max_d)

        default_g_idx = 1 if tenant.default_guideline == "WHO" else 0
        guideline = st.radio("Air Quality Guideline", ["ISPU (KLHK)", "WHO"], index=default_g_idx, horizontal=True)
        c_int, c_met = st.columns(2)
        with c_int:
            interval = st.radio("Interval", ["HOURLY", "DAILY"], index=1, horizontal=True)
        with c_met:
            metric_agg = st.radio("Metric", ["AVERAGE", "MAX", "MIN"], index=0, horizontal=True)

        if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
            d_start, d_end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1]) + pd.Timedelta(days=1)
        else:
            d_start, d_end = pd.Timestamp(default_start), pd.Timestamp(default_end) + pd.Timedelta(days=1)

        filt_df = st_df[(st_df["datetime"] >= d_start) & (st_df["datetime"] < d_end)].copy()
        if filt_df.empty:
            filt_df = st_df.tail(168).copy()

        agg_fn = {"AVERAGE": "mean", "MAX": "max", "MIN": "min"}[metric_agg]
        filt_df["period"] = filt_df["datetime"].dt.floor("D" if interval == "DAILY" else "h")
        plot_df = filt_df.groupby("period", as_index=False)[POLLUTANTS].agg(agg_fn)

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

        def render_threshold_chart(df_in: pd.DataFrame, col_name: str, title_prefix: str) -> None:
            y_max = max(bands[col_name][2][1], float(df_in[col_name].max()) * 1.15 if not df_in.empty else 100)
            fig = go.Figure()
            band_colors = [
                "rgba(114, 199, 165, 0.55)",
                "rgba(240, 185, 122, 0.55)",
                "rgba(168, 153, 214, 0.55)",
            ]
            for idx, (y0, y1) in enumerate(bands[col_name]):
                fig.add_hrect(y0=y0, y1=y_max if idx == 2 else y1, fillcolor=band_colors[idx], line_width=0, layer="below")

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
        period_agg = period_all.groupby("Station_Name", as_index=False)[POLLUTANTS].agg(agg_fn)
        station_summary = all_stations_meta.merge(period_agg, on="Station_Name", how="left")
        t_low, t_mid = (15, 35) if guideline == "WHO" else (50, 100)

        def status_rgba(val):
            if pd.isna(val):
                return [148, 163, 184, 210]
            if val <= t_low:
                return [21, 128, 61, 220]
            if val <= t_mid:
                return [217, 119, 6, 220]
            return [124, 58, 237, 220]

        station_summary["fill_color"] = station_summary[map_pol].apply(status_rgba)
        station_summary["radius"] = station_summary["Station_Name"].apply(lambda s: 240 if s == dash_station else 220)
        station_summary["line_color"] = station_summary["Station_Name"].apply(
            lambda s: [255, 255, 255, 255] if s == dash_station else [255, 255, 255, 220]
        )
        for p in POLLUTANTS:
            station_summary[f"{p}_fmt"] = station_summary[p].map(lambda v: "N/A" if pd.isna(v) else f"{v:.1f}")
        station_summary["tooltip_title"] = station_summary["Station_Name"].map(lambda s: f"AQMS Station: {s}")
        station_summary["tooltip_line1"] = station_summary.apply(lambda r: f"PM2.5: {r['PM2.5_fmt']} | PM10: {r['PM10_fmt']}", axis=1)
        station_summary["tooltip_line2"] = station_summary.apply(lambda r: f"NO2: {r['NO2_fmt']} | SO2: {r['SO2_fmt']}", axis=1)
        station_summary["tooltip_line3"] = station_summary.apply(lambda r: f"CO: {r['CO_fmt']} | O3: {r['O3_fmt']}", axis=1)

        disp_polys = build_traffic_dispersion_polygons(
            period_all,
            selected_station=dash_station,
            pollutant=map_pol,
            max_radius_km=2.0,
            agg_fn=agg_fn,
            guideline=guideline,
        )
        disp_geojson = polygons_df_to_geojson(disp_polys)

        corridors_df = build_2km_traffic_corridors(period_all, selected_station=dash_station)
        if not corridors_df.empty:
            corridors_df["tooltip_title"] = corridors_df["Corridor"].map(lambda c: f"Corridor: {c}")
            corridors_df["tooltip_line1"] = corridors_df.apply(lambda r: f"{r['Station_Name']} ({r['Distance_km']} km) • {r['Road_Class']}", axis=1)
            corridors_df["tooltip_line2"] = corridors_df.apply(lambda r: f"Status: {r['Status']} | Speed: {r['Speed_kmh']}/{r['FreeFlow_kmh']} km/h", axis=1)
            corridors_df["tooltip_line3"] = corridors_df.apply(lambda r: f"Congestion: {r['Congestion_pct']}% | Flow: ~{r['Est_Vehicles_hr']} kend/jam", axis=1)

        if dash_station != "All Stations" and dash_station in station_summary["Station_Name"].values:
            sel_row = station_summary[station_summary["Station_Name"] == dash_station].iloc[0]
            center_lat, center_lon, map_zoom = float(sel_row["Latitude"]), float(sel_row["Longitude"]), 12.6
            st.caption(f"Zoomed in to **{dash_station}** — Spatial Traffic Dispersion ({map_pol}, ~2 km catchment)")
        else:
            center_lat, center_lon, map_zoom = float(station_summary["Latitude"].mean()), float(station_summary["Longitude"].mean()), 10.6
            active_cnt = int(station_summary[map_pol].notna().sum())
            st.caption(f"Showing all {len(station_summary)} Jakarta AQMS stations ({active_cnt} active) — {map_pol} Spatial Dispersion")

        layers = []
        if show_spatial_zones and disp_geojson["features"]:
            layers.append(
                pdk.Layer(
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
            )
        if show_traffic_2km and not corridors_df.empty:
            layers.append(
                pdk.Layer(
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
            )
        layers.extend(
            [
                pdk.Layer(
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
                ),
                pdk.Layer(
                    "TextLayer",
                    data=station_summary,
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

        deck = pdk.Deck(
            layers=layers,
            initial_view_state=pdk.ViewState(latitude=center_lat, longitude=center_lon, zoom=map_zoom, pitch=0),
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
        st.caption("Spatial Dispersion Zones: 🔴 High Traffic Impact Core • 🟠 Moderate Dispersion • 🟡 Outer Coverage (— Blue Catchment Boundary)")

        summary_tbl = station_summary[["Station_Name"] + POLLUTANTS].round(1)
        st.dataframe(summary_tbl, use_container_width=True, hide_index=True)
        st.download_button(
            "Export Station Summary (CSV)",
            data=summary_tbl.to_csv(index=False).encode("utf-8"),
            file_name=f"airjak_summary_{dash_station.lower()}.csv",
            mime="text/csv",
        )

    # 2 km Traffic Behaviour Section
    st.markdown(f"### Real Traffic Behaviour — Radius 2 km ({dash_station})")
    if not corridors_df.empty:
        tb1, tb2 = st.columns([1.15, 1.0], gap="large")
        with tb1:
            st.markdown("#### Koridor Jalan Utama dalam Radius 2 km")
            display_cols = ["Station_Name", "Corridor", "Road_Class", "Distance_km", "Speed_kmh", "Congestion_pct", "Est_Vehicles_hr", "Status"]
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
                fig_trf.add_vrect(x0=7, x1=9, fillcolor="rgba(234, 88, 12, 0.08)", line_width=0, layer="below", annotation_text="Pagi", annotation_position="top", annotation_font_size=10, annotation_font_color="#9a3412")
                fig_trf.add_vrect(x0=17, x1=19, fillcolor="rgba(220, 38, 38, 0.09)", line_width=0, layer="below", annotation_text="Sore", annotation_position="top", annotation_font_size=10, annotation_font_color="#991b1b")
                fig_trf.add_hline(y=100, line_dash="dot", line_color="rgba(100, 116, 139, 0.55)", line_width=1.2, annotation_text="100% (2× waktu tempuh normal)", annotation_position="top left", annotation_font_size=10, annotation_font_color="#64748b")

                for dtype, color, dash_style in [("Weekday", "#dc2626", "solid"), ("Weekend", "#1d7a74", "dash")]:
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
                                hovertemplate="<b>%{fullData.name}</b><br>Jam: %{x:02d}:00 WIB<br>Congestion: <b>%{y:.1f}%</b><br>Avg Speed: %{customdata:.1f} km/h<extra></extra>",
                            )
                        )
                fig_trf.update_layout(
                    title=dict(text=f"24-Hour Congestion Profile — {dash_station} (2 km zone)", font=dict(color="#1e293b", size=13), x=0.0, y=0.96),
                    font=dict(color="#1e293b", family="Poppins, sans-serif"),
                    height=340,
                    margin=dict(l=52, r=18, t=54, b=66),
                    paper_bgcolor="#ffffff",
                    plot_bgcolor="#ffffff",
                    xaxis=dict(title="Jam (WIB)", range=[-0.5, 23.5], tickmode="linear", dtick=3, tickfont=dict(color="#475569")),
                    yaxis=dict(title="Extra Travel Time / Congestion (%)", range=[0, y_max_trf], showgrid=True, gridcolor="rgba(0,0,0,0.06)", tickfont=dict(color="#475569")),
                    legend=dict(orientation="h", yanchor="top", y=-0.24, xanchor="center", x=0.5),
                )
                st.plotly_chart(fig_trf, use_container_width=True)
                st.caption("Congestion (%) mengikuti indeks TomTom (tambahan waktu tempuh dibanding kondisi lancar). Nilai >100% berarti waktu tempuh >2× normal.")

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
    render_pollutant_metric_grid(pred, quantiles, f"Ringkasan estimasi enam polutan ({engine_lbl})")
