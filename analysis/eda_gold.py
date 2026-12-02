"""Exploratory data analysis of the gold tables.

    .venv\\Scripts\\python.exe analysis\\eda_gold.py

Writes figures to docs/eda/*.png and the numbers behind them to docs/eda/eda_stats.json.
Taxi share follows THESIS.md: classifier taxis / eligible cars, static boxes included (D3), summed per camera over
thesis frames (valid, sun >= 6 deg, dry), each camera weighted equally unless a chart says "pooled".
"""
import json
from pathlib import Path

import duckdb
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "eda"
OUT.mkdir(parents=True, exist_ok=True)
con = duckdb.connect(str(ROOT / "data" / "gold" / "cctv.duckdb"), read_only=True)
fc = con.execute("select * from frame_counts").df()
cs = con.execute("select * from camera_summary").df()
dq = con.execute("select * from data_quality").df()

# palette: reference instance from the dataviz skill (slots 1-3 validate all-pairs)
BAND = {"near": "#257de0", "far": "#f47230", "middle": "#00b894"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = matplotlib.colors.LinearSegmentedColormap.from_list(
    "blue", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.titlelocation": "left", "legend.frameon": False, "figure.dpi": 110,
})
stats = {}


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=150, facecolor="white")
    plt.close(fig)


def pooled(df, by):
    g = df.groupby(by)[["n_taxis_incl_static", "n_cars_incl_static"]].sum()
    return (g.n_taxis_incl_static / g.n_cars_incl_static.where(g.n_cars_incl_static > 0)).rename("share")


band = cs.set_index("camera_id").band
fc["band"] = fc.camera_id.map(band)
fc["daylight_valid"] = fc.is_valid & fc.is_daylight
thesis = fc[fc.in_thesis]
order = ["near", "middle", "far"]

# 1. funnel ------------------------------------------------------------------------------------------------
funnel = pd.Series({
    "All frames": len(fc),
    "Valid": int(fc.is_valid.sum()),
    "Valid, sun at 6° or higher": int(fc.daylight_valid.sum()),
    "...and dry (thesis frames)": int(fc.in_thesis.sum()),
})
reasons = fc.invalid_reason.dropna().value_counts()
stats["funnel"] = funnel.to_dict()
stats["invalid_reasons"] = reasons.to_dict()
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 3.4), gridspec_kw={"width_ratios": [1.6, 1]})
a.barh(funnel.index[::-1], funnel.values[::-1], color=["#84b9f3", "#519ced", "#257de0", "#1757ac"], height=0.6)
for i, v in enumerate(funnel.values[::-1]):
    a.text(v + 600, i, f"{v:,}  ({v / len(fc):.0%})", va="center", color=INK, fontsize=9)
a.set_xlim(0, len(fc) * 1.28)
a.set_title("From 61,319 frames to 41,492 thesis frames")
a.grid(axis="y", visible=False)
b.barh(reasons.index[::-1], reasons.values[::-1], color="#9c9c9c", height=0.55)
for i, v in enumerate(reasons.values[::-1]):
    b.text(v + 8, i, f"{v}", va="center", color=INK, fontsize=9)
b.set_xlim(0, reasons.max() * 1.25)
b.set_title("Why frames are invalid")
b.grid(axis="y", visible=False)
save(fig, "01_funnel")

# 2. coverage: valid frames per date x hour (whole fleet) ---------------------------------------------------
cov = fc[fc.is_valid].groupby(["date", "hour"]).size().unstack(fill_value=0)
fig, ax = plt.subplots(figsize=(11, 3.2))
im = ax.imshow(cov.values, aspect="auto", cmap=SEQ, vmin=0)
ax.set_yticks(range(len(cov.index)), [pd.Timestamp(d).strftime("%a %d Aug") for d in cov.index])
ax.set_xticks(range(len(cov.columns)), [f"{h:02d}" for h in cov.columns])
ax.set_xlabel("hour of day")
ax.grid(False)
ax.set_title("Valid frames per hour across all 100 cameras (full = about 600)")
fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
save(fig, "02_coverage")
stats["coverage_low_cells"] = {f"{d} {h:02d}h": int(v) for (d, h), v in cov.stack().items() if v < 300 and 7 <= h <= 20}

# 3. traffic volume by hour, weekday vs weekend ---------------------------------------------------------------
dv = fc[fc.daylight_valid]
vol = dv.groupby(["is_weekend", "hour"])[["n_cars_incl_static", "n_motorcycles_incl_static",
                                          "n_taxis_incl_static"]].mean()
fig, axs = plt.subplots(1, 2, figsize=(11, 3.4), sharex=True)
for ax, col, title in [(axs[0], "n_cars_incl_static", "Passenger cars per frame"),
                       (axs[1], "n_motorcycles_incl_static", "Motorcycles per frame")]:
    for wk, color, lab in [(False, BAND["near"], "weekday"), (True, BAND["far"], "weekend")]:
        s = vol.loc[wk][col]
        ax.plot(s.index, s.values, color=color, lw=2, label=lab)
        ax.text(s.index[-1] + 0.2, s.values[-1], lab, color=INK2, fontsize=9, va="center")
    ax.set_title(title + " (valid daylight frames)")
    ax.set_xlabel("hour of day")
    ax.set_ylim(bottom=0)
    ax.set_xlim(right=21.5)
save(fig, "03_volume_by_hour")
stats["cars_per_frame_weekday_peak_hour"] = int(vol.loc[False].n_cars_incl_static.idxmax())

# 4. taxi share by hour of day, by band (pooled within band) ---------------------------------------------------
sh = pooled(thesis, ["band", "hour"]).unstack(0)
fig, ax = plt.subplots(figsize=(11, 3.6))
for b in order:
    s = sh[b].dropna()
    ax.plot(s.index, s.values * 100, color=BAND[b], lw=2, marker="o", ms=4, label=b)
ax.set_title("Taxi share by hour of day, thesis frames (pooled within each band)")
ax.set_ylabel("taxi share, %")
ax.set_xlabel("hour of day")
ax.legend(loc="upper left", ncols=3)
save(fig, "04_share_by_hour")
stats["share_by_hour"] = (sh * 100).round(2).to_dict()

# 5. taxi share by date + rain ---------------------------------------------------------------------------------
day_share = pooled(fc[fc.daylight_valid], ["band", "date"]).unstack(0)
wet = fc[fc.daylight_valid].groupby("date").is_dry.apply(lambda s: 1 - s.astype(float).mean())
fig, (a, b) = plt.subplots(2, 1, figsize=(11, 5.2), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
x = np.arange(len(day_share.index))
for bnd in order:
    a.plot(x, day_share[bnd] * 100, color=BAND[bnd], lw=2, marker="o", ms=5, label=bnd)
a.set_title("Taxi share by day, all valid daylight frames (wet and dry)")
a.set_ylabel("taxi share, %")
a.legend(loc="upper left", ncols=3)
b.bar(x, wet.values * 100, color="#519ced", width=0.55)
b.set_title("Share of daylight frames with rain in the past hour")
b.set_ylabel("% wet")
b.set_xticks(x, [pd.Timestamp(d).strftime("%a %d") for d in day_share.index])
b.grid(axis="x", visible=False)
save(fig, "05_share_by_day_rain")
stats["wet_share_by_day"] = {str(k): round(v * 100, 1) for k, v in wet.items()}

# 6. wet vs dry taxi share per band (camera-level means) --------------------------------------------------------
dvb = fc[fc.daylight_valid].copy()
dvb["cond"] = np.where(dvb.is_dry.astype("boolean").fillna(False), "dry", "wet")
cam_cond = (dvb.groupby(["camera_id", "cond"])[["n_taxis_incl_static", "n_cars_incl_static"]].sum())
cam_cond = cam_cond[cam_cond.n_cars_incl_static >= 30]
cam_cond["share"] = cam_cond.n_taxis_incl_static / cam_cond.n_cars_incl_static
wd = cam_cond.share.unstack().dropna()
wd["band"] = wd.index.map(band)
wdm = wd.groupby("band")[["dry", "wet"]].mean().loc[order] * 100
stats["wet_vs_dry_mean_share"] = wdm.round(2).to_dict()
stats["wet_vs_dry_cameras"] = int(len(wd))
fig, ax = plt.subplots(figsize=(6.5, 3.4))
for i, bnd in enumerate(order):
    ax.plot([wdm.loc[bnd, "dry"], wdm.loc[bnd, "wet"]], [i, i], color=GRID, lw=3, zorder=1)
    ax.scatter(wdm.loc[bnd, "dry"], i, s=70, color="white", edgecolor=BAND[bnd], lw=2, zorder=2)
    ax.scatter(wdm.loc[bnd, "wet"], i, s=70, color=BAND[bnd], zorder=3)
    ax.text(max(wdm.loc[bnd]) + 0.25, i, f"dry {wdm.loc[bnd, 'dry']:.1f}%  wet {wdm.loc[bnd, 'wet']:.1f}%",
            va="center", fontsize=9, color=INK)
ax.set_yticks(range(3), order)
ax.set_xlim(wdm.values.min() - 1, wdm.values.max() + 4.5)
ax.set_xlabel("mean camera taxi share, %  (hollow = dry, filled = wet)")
ax.set_title(f"Rain and taxi share ({len(wd)} cameras with 30+ cars in both)")
ax.grid(axis="y", visible=False)
save(fig, "06_wet_vs_dry")

# 7. camera taxi share by band (dots + median) ------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 3.4))
rng = np.random.default_rng(1)
for i, bnd in enumerate(order):
    v = cs[cs.band == bnd].taxi_share * 100
    ax.scatter(v, i + rng.uniform(-0.18, 0.18, len(v)), s=36, color=BAND[bnd], edgecolor="white", lw=1, alpha=0.9)
    ax.plot([v.median()] * 2, [i - 0.3, i + 0.3], color=INK, lw=2)
    ax.text(72, i, f"n={len(v)}\nmedian {v.median():.1f}%\nmean {v.mean():.1f}%", va="center",
            fontsize=9, color=INK)
ax.set_yticks(range(3), order)
ax.set_xlabel("camera taxi share, %  (black tick = median)")
ax.set_title("Each camera's taxi share by distance band")
ax.set_xlim(0, 84)
r177 = cs[cs.camera_id == 177].iloc[0]
ax.annotate("camera 177: taxi rank at Mo Chit", (r177.taxi_share * 100, order.index("near")),
            xytext=(r177.taxi_share * 100 - 2, 0.55), ha="right", fontsize=9, color=INK2,
            arrowprops={"arrowstyle": "-", "color": INK2, "lw": 0.8})
ax.grid(axis="y", visible=False)
save(fig, "07_share_by_band")
stats["band_summary"] = (cs.groupby("band").taxi_share.describe()[["count", "mean", "50%", "min", "max"]]
                         .mul([1, 100, 100, 100, 100]).round(2).to_dict())
top = cs.nlargest(5, "taxi_share")[["camera_id", "name_en", "band", "taxi_share", "dist_rail_m"]]
bottom = cs.nsmallest(5, "taxi_share")[["camera_id", "name_en", "band", "taxi_share", "dist_rail_m"]]
stats["top5"] = top.assign(taxi_share=(top.taxi_share * 100).round(1)).to_dict("records")
stats["bottom5"] = bottom.assign(taxi_share=(bottom.taxi_share * 100).round(1)).to_dict("records")

# 8. distance vs taxi share -----------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 3.8))
for bnd in order:
    d = cs[cs.band == bnd]
    ax.scatter(d.dist_rail_m, d.taxi_share * 100, s=40, color=BAND[bnd], edgecolor="white", lw=1, label=bnd)
for xline in (500, 1000):
    ax.axvline(xline, color=INK2, lw=1, ls="--")
ax.set_xscale("log")
ax.set_xlabel("distance to nearest rail stop, m (log scale)")
ax.set_ylabel("taxi share, %")
rho, p = spearmanr(cs.dist_rail_m, cs.taxi_share)
ax.set_title(f"Distance to rail vs taxi share (Spearman rho {rho:+.2f}, p {p:.2f})")
ax.legend(loc="upper right", ncols=3)
save(fig, "08_distance_vs_share")
stats["spearman_distance"] = {"rho": round(rho, 3), "p": round(p, 3)}

# 9. confounders: balance between near and far, and their link to taxi share ---------------------------------
poi_cols = [c for c in cs.columns if c.startswith("n_") and c.endswith("_500m") and c not in
            ("n_complexes_500m", "n_lines_500m")]
cs["places_500m"] = cs[poi_cols].sum(axis=1)
cs["moto_share"] = (fc[fc.in_thesis].groupby("camera_id").n_motorcycles_incl_static.sum()
                    / fc[fc.in_thesis].groupby("camera_id").n_vehicles_incl_static.sum()).reindex(cs.camera_id).values
cs["primary_or_bigger"] = cs.road_rank <= 2
conf = {
    "places_500m": "places within 500 m",
    "n_hotel_500m": "hotels within 500 m",
    "n_transit_stops_300m": "bus/boat stops within 300 m",
    "moto_share": "motorcycle share of vehicles",
    "cars": "eligible cars seen (thesis frames)",
}
bal = cs.groupby("band")[list(conf)].median().loc[order]
bal["% primary road or bigger"] = cs.groupby("band").primary_or_bigger.mean().loc[order] * 100
stats["balance_medians"] = bal.round(3).to_dict()
corr = {lab: spearmanr(cs[c], cs.taxi_share, nan_policy="omit") for c, lab in conf.items()}
corr["road rank (1 = motorway/trunk)"] = spearmanr(cs.road_rank, cs.taxi_share, nan_policy="omit")
corr["distance to rail"] = spearmanr(cs.dist_rail_m, cs.taxi_share)
stats["spearman_vs_share"] = {k: {"rho": round(v.statistic, 3), "p": round(v.pvalue, 3)} for k, v in corr.items()}
fig, axs = plt.subplots(1, 3, figsize=(11, 3.6))
for ax, col, lab in [(axs[0], "places_500m", "places within 500 m"), (axs[1], "moto_share", "motorcycle share"),
                     (axs[2], "n_hotel_500m", "hotels within 500 m")]:
    for bnd in order:
        d = cs[cs.band == bnd]
        ax.scatter(d[col], d.taxi_share * 100, s=28, color=BAND[bnd], edgecolor="white", lw=0.8, label=bnd)
    r = corr[conf[col]]
    ax.set_title(f"{lab}\nrho {r.statistic:+.2f}, p {r.pvalue:.3f}", fontsize=10)
    ax.set_xlabel(lab)
axs[0].set_ylabel("taxi share, %")
axs[0].legend(loc="upper left", fontsize=8)
save(fig, "09_confounders")

# 10. classifier vs colour rule, per camera ----------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(5.5, 4.2))
ax.scatter(cs.rule_taxi_share * 100, cs.taxi_share * 100, s=30, color=BAND["near"], edgecolor="white", lw=1)
m = max(cs.taxi_share.max(), cs.rule_taxi_share.max()) * 100
ax.plot([0, m], [0, m], color=INK2, lw=1, ls="--")
ax.text(m * 0.62, m * 0.55, "equal", color=INK2, fontsize=9, rotation=35)
ax.set_xlabel("colour-rule taxi share, %")
ax.set_ylabel("classifier taxi share, %")
rho_r, _ = spearmanr(cs.rule_taxi_share, cs.taxi_share, nan_policy="omit")
n_rule_higher = int((cs.rule_taxi_share > cs.taxi_share).sum())
ax.set_title(f"Classifier vs colour rule per camera\nrule is lower at {100 - n_rule_higher} of 100 cameras; "
             f"rho {rho_r:+.2f}", fontsize=10)
save(fig, "10_classifier_vs_rule")
stats["rule_vs_classifier_rho"] = round(rho_r, 3)

# 11. map of cameras coloured by taxi share -----------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.5, 6.2))
sc = ax.scatter(cs.lon, cs.lat, c=cs.taxi_share * 100, cmap=SEQ, vmin=0, vmax=30, s=20 + cs.cars / 40, edgecolor="#9c9c9c", lw=0.6)
for _, r in cs[cs.band == "near"].iterrows():
    ax.scatter(r.lon, r.lat, s=20 + r.cars / 40, facecolor="none", edgecolor=INK, lw=1.8)
fig.colorbar(sc, ax=ax, fraction=0.04, pad=0.01, extend="max", label="taxi share, % (30+ shown as darkest)")
ax.set_aspect(1 / np.cos(np.radians(13.75)))
ax.set_xlabel("longitude")
ax.set_ylabel("latitude")
ax.set_title("Cameras by taxi share\nblack ring = near a station; dot size = cars seen", fontsize=11)
save(fig, "11_map")

# 12. vehicle mix by band -----------------------------------------------------------------------------------------
mix = thesis.groupby("band")[["n_taxis_incl_static", "n_cars_incl_static", "n_motorcycles_incl_static",
                              "n_bus_truck_incl_static"]].sum().loc[order]
mix["other_cars"] = mix.n_cars_incl_static - mix.n_taxis_incl_static
mix = mix[["n_taxis_incl_static", "other_cars", "n_motorcycles_incl_static", "n_bus_truck_incl_static"]]
mix.columns = ["taxis", "other cars", "motorcycles", "buses and trucks"]
mixp = mix.div(mix.sum(axis=1), axis=0) * 100
stats["vehicle_mix_pct"] = mixp.round(1).to_dict()
fig, ax = plt.subplots(figsize=(11, 2.8))
cols = ["#257de0", "#9dc8f7", "#f47230", "#00b894"]
left = np.zeros(3)
for c, colr in zip(mixp.columns, cols):
    ax.barh(range(3), mixp[c], left=left, color=colr, edgecolor="white", lw=2, height=0.6, label=c)
    for i, v in enumerate(mixp[c]):
        if v > 6:
            ax.text(left[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=9, color=INK)
    left += mixp[c].values
ax.set_yticks(range(3), order)
ax.set_xlim(0, 100)
ax.set_xlabel("% of vehicles in thesis frames")
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.02), ncols=4)
ax.set_title("Vehicle mix by band", pad=26)
ax.grid(axis="y", visible=False)
save(fig, "12_vehicle_mix")

(OUT / "eda_stats.json").write_text(json.dumps(stats, indent=2, default=str), encoding="utf-8")
print(json.dumps(stats, indent=1, default=str))
