import numpy as np
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st
from scipy.stats import linregress

st.set_page_config(
    page_title="Bangkok Taxi & Rail Dashboard",
    page_icon="🚕",
    layout="wide",
)

st.title("🚕 Bangkok Taxi & Rail Dashboard")
st.caption("CCTV-based taxi analysis | 25–31 August 2026 | All urban rail systems")

# Files are expected in TaxiDashboard/data/gold/
BASE_DIR = Path(__file__).resolve().parent
GOLD_DIR = BASE_DIR / "data" / "gold"
HOUR_FILE = GOLD_DIR / "camera_hour.parquet"
SUMMARY_FILE = GOLD_DIR / "camera_summary.parquet"
RAIL_FILE = BASE_DIR / "data" / "rail_lines.geojson"

if not HOUR_FILE.exists() or not SUMMARY_FILE.exists():
    st.error("หาไฟล์ Parquet ไม่เจอ กรุณาวางไฟล์ไว้ที่ data/gold/ ตามโครงสร้างที่แจ้ง")
    st.code(
        "TaxiDashboard/\n"
        "├── dashboard.py\n"
        "└── data/\n"
        "    └── gold/\n"
        "        ├── camera_hour.parquet\n"
        "        └── camera_summary.parquet"
    )
    st.stop()

@st.cache_data
def load_data():
    hourly = pd.read_parquet(HOUR_FILE)
    cameras = pd.read_parquet(SUMMARY_FILE)

    # Derive distance groups
    cameras = cameras.copy()
    cameras["distance_band"] = pd.cut(
        cameras["dist_rail_m"],
        bins=[-float("inf"), 500, 1000, float("inf")],
        labels=["Near", "Middle", "Far"],
        right=False,
    )

    data = hourly.merge(
        cameras[[
            "camera_id", "lat", "lon", "name_en", "road_name_en",
            "nearest_stop_name", "dist_rail_m", "distance_band"
        ]],
        on="camera_id",
        how="inner",
    )

    data = data.dropna(subset=["distance_band"])

    return data, cameras

try:
    data, camera_info = load_data()
except Exception as exc:
    st.error(f"อ่านไฟล์ข้อมูลไม่สำเร็จ: {exc}")
    st.stop()

try:
    with open(RAIL_FILE, encoding="utf-8") as f:
        rail_geojson = json.load(f)
except (OSError, json.JSONDecodeError):
    rail_geojson = {"type": "FeatureCollection", "features": []}
    st.warning("Rail lines are unavailable. Camera locations and all charts are still shown.")
    
# Data Quality Check
st.divider()
st.subheader("Data Quality Check")


quality = {
    "Hourly rows": len(data),
    "Cameras after merge and distance filter": data["camera_id"].nunique(),
    "Cameras in summary": camera_info["camera_id"].nunique(),
    "Missing latitude": camera_info["lat"].isna().sum(),
    "Missing longitude": camera_info["lon"].isna().sum(),
    "Zero vehicle detections": (data["n_vehicles"] == 0).sum(),
    "Negative taxi detections": (data["n_taxis"] < 0).sum(),
    "Taxi detections > vehicle detections": (
        data["n_taxis"] > data["n_vehicles"]
    ).sum(),
    "Missing distance": camera_info["dist_rail_m"].isna().sum(),
    "Zero sampled frames": (data["frames"] == 0).sum()
}


st.dataframe(
    pd.DataFrame(
        quality.items(),
        columns=["Check", "Result"]
    ),
    use_container_width=True,
    hide_index=True,
)

# Coverage Summary
coverage = data.groupby("camera_id").agg(
    hourly_records=("hour", "count"),
    total_frames=("frames", "sum"),
    first_hour=("hour", "min"),
    last_hour=("hour", "max")
)

coverage_summary = {
    "Missing frame values": data["frames"].isna().sum(),
    "Negative sampled frames": (data["frames"] < 0).sum(),
    "Duplicate camera-date-hour rows": (
        data.duplicated(["camera_id", "date", "hour"]).sum()
    ),
    "Duplicate camera IDs in summary": (
        camera_info["camera_id"].duplicated().sum()
    ),
    "Cameras in summary but not hourly data": len(
        set(camera_info["camera_id"]) - set(data["camera_id"])
    ),
    "Cameras in hourly data but not summary": len(
        set(data["camera_id"]) - set(camera_info["camera_id"])
    ),
}

st.subheader("Coverage Summary")

st.dataframe(
    pd.DataFrame(
        coverage_summary.items(),
        columns=["Check", "Result"]
    ),
    use_container_width=True,
    hide_index=True,
)

st.write("Hourly records per camera:")
st.write(coverage["hourly_records"].describe())
st.write("Cameras with fewer than 100 hourly records:")
st.dataframe(
    coverage[coverage["hourly_records"] < 100]
    .sort_values("hourly_records")
)


low_cameras = coverage[coverage["hourly_records"] < 100].index

st.write("Daily records for cameras with low coverage:")

daily_coverage = (
    data[data["camera_id"].isin(low_cameras)]
    .groupby(["camera_id", "date"])
    .size()
    .unstack(fill_value=0)
)

daily_coverage = daily_coverage.reindex(
    columns=sorted(data["date"].unique()),
    fill_value=0
)

st.dataframe(daily_coverage, use_container_width=True)
st.write("Missing hours for low-coverage cameras:")


all_dates = pd.date_range(
    start="2026-08-25",
    end="2026-08-31",
    freq="D"
)

expected_hours = set(range(6, 22))

missing_rows = []

for camera_id in low_cameras:
    for date in all_dates:
        observed_hours = set(
            data.loc[
                (data["camera_id"] == camera_id) &
                (data["date"] == date),
                "hour"
            ]
        )

        missing_rows.append({
            "camera_id": camera_id,
            "date": date,
            "missing_hours": sorted(expected_hours - observed_hours)
        })

missing_hours = pd.DataFrame(missing_rows)

st.dataframe(missing_hours, use_container_width=True)

st.write("Date columns:")
st.write([str(d) for d in daily_coverage.columns])


# Summary metrics
all_taxis = data["n_taxis"].sum()
all_vehicles = data["n_vehicles"].sum()
overall_share = (all_taxis / all_vehicles * 100) if all_vehicles else 0
camera_count = data["camera_id"].nunique()

pooled = (
    data.groupby("distance_band", observed=False)
    .agg(taxis=("n_taxis", "sum"), vehicles=("n_vehicles", "sum"), cameras=("camera_id", "nunique"))
    .reindex(["Near", "Middle", "Far"])
    .reset_index()
)
pooled["taxi_share_pct"] = (
    pooled["taxis"] / pooled["vehicles"].replace(0, float("nan")) * 100
)
near_row = pooled.loc[pooled["distance_band"] == "Near"]
near_share = float(near_row["taxi_share_pct"].iloc[0]) if not near_row.empty else 0

hourly = (
    data.groupby(["hour", "distance_band"], observed=False)
    .agg(
        cameras=("camera_id", "nunique"),
        taxi_detections=("n_taxis", "sum"),
        vehicle_detections=("n_vehicles", "sum"),
        sampled_frames=("frames", "sum"),
    )
    .reset_index()
)
hourly["taxi_share_pct"] = (
    hourly["taxi_detections"]
    / hourly["vehicle_detections"].replace(0, float("nan"))
    * 100
)

st.subheader("Sample Coverage by Hour")

coverage_hourly = (
    data.groupby(["hour", "distance_band"], observed=False)
    .agg(
        cameras=("camera_id", "nunique"),
        sampled_frames=("frames", "sum"),
        vehicle_detections=("n_vehicles", "sum"),
        taxi_detections=("n_taxis", "sum"),
    )
    .reset_index()
)

st.dataframe(
    coverage_hourly,
    use_container_width=True,
    hide_index=True,
)

all_hourly = (
    data.groupby("hour")
    .agg(taxis=("n_taxis", "sum"), vehicles=("n_vehicles", "sum"), frames=("frames", "sum"))
    .reset_index()
)
all_hourly["detections_per_frame"] = (
    all_hourly["taxis"]
    / all_hourly["frames"].replace(0, float("nan"))
)
peak_row = all_hourly.loc[all_hourly["taxis"].idxmax()]
peak_hour = int(peak_row["hour"])

st.subheader("Overview")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Camera points", f"{camera_count:,}")
k2.metric("Overall taxi share", f"{overall_share:.2f}%")
k3.metric("Near taxi share", f"{near_share:.2f}%")
k4.metric("Most taxi detections", f"{peak_hour:02d}:00")

st.divider()
st.subheader("1. Taxi Share by Hour")
st.caption("Taxi share = taxi detections ÷ all vehicle detections. Hover over a point to see the number of cameras and sampled frames.")
fig = px.line(
    hourly,
    x="hour",
    y="taxi_share_pct",
    color="distance_band",
    markers=True,
    category_orders={"distance_band": ["Near", "Middle", "Far"]},
    labels={
        "hour": "Hour",
        "taxi_share_pct": "Taxi share (%)",
        "distance_band": "Distance group",
        "cameras": "Cameras",
        "sampled_frames": "Sampled frames",
    },
    hover_data={"cameras": True, "sampled_frames": True, "taxi_share_pct": ":.2f", "hour": True},
)
fig.update_layout(legend_title_text="Distance to nearest rail station", xaxis=dict(dtick=1), hovermode="x unified")
st.plotly_chart(fig, use_container_width=True)

with st.expander("See hourly data table"):
    st.dataframe(hourly.sort_values(["hour", "distance_band"]), use_container_width=True, hide_index=True)

st.divider()
st.subheader("2. Camera Hotspot Map")
st.caption("Each marker is a CCTV camera. Larger taxi detections per frame means more taxi detections in each sampled image.")

camera_totals = (
    data.groupby("camera_id")
    .agg(
        taxis=("n_taxis", "sum"),
        vehicles=("n_vehicles", "sum"),
        sampled_frames=("frames", "sum"),
        observation_days=("date", "nunique"),
    )
    .reset_index()
)
map_df = camera_totals.merge(
    camera_info[[
        "camera_id", "lat", "lon", "name_en", "road_name_en",
        "nearest_stop_name", "dist_rail_m", "distance_band"
    ]],
    on="camera_id",
    how="left",
)
map_df["taxi_share_pct"] = (
    map_df["taxis"]
    / map_df["vehicles"].replace(0, float("nan"))
    * 100
)

map_df["taxi_detections_per_frame"] = (
    map_df["taxis"]
    / map_df["sampled_frames"].replace(0, float("nan"))
)
map_df = map_df.dropna(subset=["lat", "lon", "taxi_detections_per_frame"])

selected_band = st.selectbox("Filter camera group", ["All", "Near", "Middle", "Far"])
visible_map = map_df if selected_band == "All" else map_df[map_df["distance_band"] == selected_band]

# Marker color indicates relative taxi detections per sampled frame.
q1 = visible_map["taxi_detections_per_frame"].quantile(0.33) if not visible_map.empty else 0
q2 = visible_map["taxi_detections_per_frame"].quantile(0.66) if not visible_map.empty else 0

def marker_color(value):
    if value <= q1:
        return [90, 160, 220, 190]
    if value <= q2:
        return [255, 190, 70, 210]
    return [220, 70, 70, 220]

visible_map = visible_map.copy()
visible_map["marker_color"] = visible_map["taxi_detections_per_frame"].apply(marker_color)

rail_layer = pdk.Layer(
    "GeoJsonLayer",
    data=rail_geojson,
    stroked=True,
    filled=False,
    get_line_color="properties.color",
    get_line_width=4,
    line_width_min_pixels=2,
    pickable=False,
)

if not visible_map.empty:
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=visible_map,
        get_position="[lon, lat]",
        get_fill_color="marker_color",
        get_radius=100,
        pickable=True,
        auto_highlight=True,
    )
    view = pdk.ViewState(latitude=13.7563, longitude=100.5018, zoom=10, pitch=0)
    deck = pdk.Deck(
        layers=[rail_layer, layer],
        initial_view_state=view,
        tooltip={
            "html": (
                "<b>{name_en}</b><br/>"
                "Road: {road_name_en}<br/>"
                "Nearest station: {nearest_stop_name}<br/>"
                "Distance: {dist_rail_m} m<br/>"
                "Taxi share: {taxi_share_pct}%<br/>"
                "Taxi detections / frame: {taxi_detections_per_frame}<br/>"
                "Sampled frames: {sampled_frames}"
            ),
            "style": {"backgroundColor": "steelblue", "color": "white"},
        },
        map_style="light",
    )
    st.pydeck_chart(deck, use_container_width=True)
    st.caption("Legend: blue = lower, yellow = middle, red = higher taxi detections per frame within the selected group.")
else:
    st.info("No camera points available for this filter.")

st.divider()
st.subheader("3. Top 10 Taxi Hotspots")
st.caption("Ranked by taxi detections per sampled frame, not by taxi share.")
top10 = map_df.sort_values("taxi_detections_per_frame", ascending=False).head(10).copy()
top10_display = top10[[
    "camera_id", "name_en", "road_name_en", "nearest_stop_name",
    "distance_band", "dist_rail_m", "observation_days", "taxi_detections_per_frame",
    "taxi_share_pct", "sampled_frames"
]].rename(columns={
    "camera_id": "Camera ID",
    "name_en": "Camera location",
    "road_name_en": "Road",
    "nearest_stop_name": "Nearest rail station",
    "distance_band": "Group",
    "dist_rail_m": "Distance (m)",
    "observation_days": "Days observed",
    "taxi_detections_per_frame": "Taxi detections / frame",
    "taxi_share_pct": "Taxi share (%)",
    "sampled_frames": "Sampled frames",
})
st.dataframe(
    top10_display.round({"Distance (m)": 1, "Taxi detections / frame": 2, "Taxi share (%)": 2}),
    use_container_width=True,
    hide_index=True,
)




# 4. Scatter Plot: Rail Distance vs Taxi Activity
st.divider()
st.subheader("4. Rail Distance vs Taxi Activity")
st.caption(
    "Relationship between distance from the nearest rail station "
    "and taxi detections per sampled frame. Each point is a camera. "
    "The linear trend uses only the displayed cameras. Outliers are defined "
    "by the 1.5×IQR limits on rail distance or taxi detections per frame."
)

# Remove missing and infinite values
scatter_data = map_df.replace(
    [np.inf, -np.inf], np.nan
).dropna(
    subset=["dist_rail_m", "taxi_detections_per_frame"]
).copy()

exclude_outliers = st.checkbox("Exclude IQR outliers", value=True)
outlier_columns = ["dist_rail_m", "taxi_detections_per_frame"]
q1 = scatter_data[outlier_columns].quantile(0.25)
q3 = scatter_data[outlier_columns].quantile(0.75)
iqr = q3 - q1
within_limits = (
    scatter_data[outlier_columns].ge(q1 - 1.5 * iqr)
    & scatter_data[outlier_columns].le(q3 + 1.5 * iqr)
).all(axis=1)
outliers = scatter_data.loc[~within_limits]
total_cameras = len(scatter_data)
if exclude_outliers:
    scatter_data = scatter_data.loc[within_limits].copy()
st.caption(
    f"Showing {len(scatter_data)} of {total_cameras} cameras; "
    f"{len(outliers) if exclude_outliers else 0} excluded. "
    "This filter affects only this scatterplot and its statistics."
)
if not outliers.empty:
    with st.expander("See cameras flagged as outliers"):
        st.dataframe(
            outliers[["camera_id", "name_en", *outlier_columns]],
            use_container_width=True,
            hide_index=True,
        )

# Classify taxi activity by detections per frame
scatter_data["activity_level"] = pd.cut(
    scatter_data["taxi_detections_per_frame"],
    bins=[-float("inf"), 0.5, 1.0, float("inf")],
    labels=["Low (< 0.5)", "Medium (0.5–1.0)", "High (>= 1.0)"],
    right=False,
)
scatter_data["is_henri"] = scatter_data["name_en"].str.contains(
    "Henri Dunant", case=False, na=False
)


if not scatter_data.empty:
    
    fig_scatter = px.scatter(
        scatter_data,
        x="dist_rail_m",
        y="taxi_detections_per_frame",
        color="activity_level",
        symbol="is_henri",
        color_discrete_map={
            "Low (< 0.5)": "#636EFA",
            "Medium (0.5–1.0)": "#FECB52",
            "High (>= 1.0)": "#EF553B",
        },
        symbol_map={
            True: "diamond",
            False: "circle",
        },
        hover_name="name_en",
        hover_data={
            "camera_id": True,
            "nearest_stop_name": True,
            "dist_rail_m": ":.0f",
            "taxi_detections_per_frame": ":.3f",
            "activity_level": True,
            "is_henri": False,
        },
        labels={
            "dist_rail_m": "Distance from Nearest Rail Station (m)",
            "taxi_detections_per_frame": "Taxi Detections per Frame",
            "activity_level": "Taxi Activity Level",
            "is_henri": "Henri Dunant",
        },
        opacity=0.7,
    )


    x = scatter_data["dist_rail_m"].to_numpy(dtype=float)
    y = scatter_data["taxi_detections_per_frame"].to_numpy(dtype=float)
    if len(x) >= 2 and np.ptp(x) > 0:
        slope, intercept = np.polyfit(x, y, 1)
        line_x = [float(x.min()), float(x.max())]
        fig_scatter.add_scatter(
            x=line_x,
            y=[float(slope * value + intercept) for value in line_x],
            mode="lines",
            name="Linear trend (displayed cameras)",
            line={"color": "#20A486", "width": 3, "dash": "dash"},
            hovertemplate="Linear trend<br>Distance: %{x:.0f} m<br>Taxi detections / frame: %{y:.3f}<extra></extra>",
        )
        if np.ptp(y) > 0:
            regression = linregress(x, y)
            correlation = float(regression.rvalue)
            st.caption(
                f"Pearson r = {correlation:.3f} | R² = {correlation ** 2:.3f} | "
                f"n = {len(x)} cameras. Dashed line: ordinary least-squares fit. "
                "Association does not establish causation."
            )
            if len(x) >= 3:
                significance = "significant" if regression.pvalue < 0.05 else "not significant"
                st.caption(
                    f"Two-sided p = {regression.pvalue:.4g}: {significance} at α = 0.05 "
                    "for a zero linear slope. This exploratory test assumes independent "
                    "camera observations; spatial dependence and data-based exclusions "
                    "can affect inference."
                )
            else:
                st.caption("At least three cameras are needed to assess significance.")
        else:
            st.caption("Taxi activity is constant; Pearson correlation is undefined.")
    else:
        st.caption("A linear trend needs at least two cameras with different rail distances.")

    fig_scatter.update_layout(
        legend_title_text="Point Type",
    )

    st.plotly_chart(fig_scatter, use_container_width=True)

else:
    st.info("No valid camera data available for scatter plot.")


st.divider()
st.subheader("Taxi Share by Distance Group")
st.dataframe(
    pooled.rename(columns={
        "distance_band": "Distance group",
        "cameras": "Cameras",
        "taxis": "Taxi detections",
        "vehicles": "Vehicle detections",
        "taxi_share_pct": "Taxi share (%)",
    })[["Distance group", "Cameras", "Taxi detections", "Vehicle detections", "Taxi share (%)"]].round(2),
    use_container_width=True,
    hide_index=True,
)

st.info("Interpretation note: these are detections in sampled CCTV frames, not unique taxis or passenger counts. 21:00 has much lower sample coverage than most other hours, so interpret its taxi-share percentage cautiously.")
st.caption("Distance groups: Near < 500 m | Middle 500 to < 1,000 m | Far ≥ 1,000 m. Distance is to the nearest stop across the project's all-rail scope.")
