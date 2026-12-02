"""Step 7, gold: analysis and dashboard tables, plus a DuckDB file that holds them all.

Tables (data/gold/*.parquet and data/gold/cctv.duckdb):
  frame_counts    one row per frame: validity, daylight, rain, vehicle and taxi counts (static included and excluded)
  camera_hour     camera x date x hour sums over valid frames
  camera_summary  one row per camera: context, band, coverage, taxi share for the thesis definition and variants
  data_quality    frames per camera and invalid reason
Thesis definition (THESIS.md): taxi share = classifier taxis / eligible cars, summed over a camera's valid daylight
dry frames, static boxes included (D3); each camera weighs the same. Variants: static excluded, colour rule, all daylight.
"""
import duckdb
import pandas as pd

from . import config

FRAMES = config.SILVER / "frames.parquet"
BOXES = config.SILVER / "boxes.parquet"
CAMERA_CONTEXT = config.SILVER / "camera_context.parquet"
FRAME_CONTEXT = config.SILVER / "frame_context.parquet"
DB = config.GOLD / "cctv.duckdb"


def frame_counts() -> pd.DataFrame:
    f = pd.read_parquet(FRAMES)
    b = pd.read_parquet(BOXES)
    b = b[b.is_counted]
    flags = {
        "vehicles": b.cls.notna(),
        "cars": b.eligible_car,
        "taxis": b.is_taxi,
        "rule_taxis": b.rule_taxi & b.eligible_car,
        "rule_taxis_red": b.rule_taxi_red & b.eligible_car,
        "motorcycles": b.cls.eq("motorcycle"),
        "bus_truck": b.cls.isin(["bus", "truck"]) & ~b.is_taxi,
    }
    parts = []
    for suffix, keep in (("", ~b.is_static), ("_incl_static", pd.Series(True, index=b.index))):
        agg = pd.DataFrame({f"n_{k}{suffix}": (v & keep).astype(int) for k, v in flags.items()})
        agg[["camera_id", "ts"]] = b[["camera_id", "ts"]]
        parts.append(agg.groupby(["camera_id", "ts"]).sum())
    for h in ("pink", "yellowgreen", "red"):
        agg = (b.rule_colour.eq(h) & b.eligible_car & ~b.is_static).astype(int).rename(f"n_rule_{h}")
        parts.append(pd.concat([b[["camera_id", "ts"]], agg], axis=1).groupby(["camera_id", "ts"]).sum())
    counts = pd.concat(parts, axis=1)
    cols = ["camera_id", "ts", "date", "hour", "slot", "dow", "is_weekend", "sun_elev", "brightness", "sharpness",
            "is_valid", "invalid_reason", "is_daylight"]
    out = f[cols].join(counts, on=["camera_id", "ts"])
    num = [c for c in out.columns if c.startswith("n_")]
    out[num] = out[num].fillna(0).astype(int)
    if FRAME_CONTEXT.exists():
        rain = pd.read_parquet(FRAME_CONTEXT)
        keep = [c for c in ["camera_id", "ts", "mm_1h", "is_dry", "rain_source", "gauge_id_used", "gauge_dist_m"]
                if c in rain.columns]
        out = out.merge(rain[keep], on=["camera_id", "ts"], how="left")
    else:
        out["mm_1h"] = pd.NA
        out["is_dry"] = pd.NA
    dry = out.is_dry.astype("boolean").fillna(False).astype(bool)  # missing rain is never dry
    out["in_thesis"] = (out.is_valid.astype(bool) & out.is_daylight.astype(bool) & dry).astype(bool)
    return out


def camera_hour(fc: pd.DataFrame) -> pd.DataFrame:
    v = fc[fc.is_valid]
    num = [c for c in v.columns if c.startswith("n_")]
    g = v.groupby(["camera_id", "date", "hour"])
    out = g[num].sum()
    out["frames"] = g.size()
    out["dry_frames"] = g.in_thesis.sum()
    out["mm_1h_max"] = g.mm_1h.max()
    return out.reset_index()


def share(num, den):
    return num / den.where(den > 0)


def camera_summary(fc: pd.DataFrame) -> pd.DataFrame:
    g_all = fc.groupby("camera_id")
    s = pd.DataFrame({
        "frames": g_all.size(),
        "valid_frames": g_all.is_valid.sum(),
        "daylight_frames": g_all.is_daylight.sum(),
        "thesis_frames": g_all.in_thesis.sum(),
    })
    t = fc[fc.in_thesis].groupby("camera_id")
    d = fc[fc.is_valid & fc.is_daylight].groupby("camera_id")
    # D3: static boxes (taxi ranks, parked cars) are included in the primary share
    s["cars"] = t.n_cars_incl_static.sum()
    s["taxis"] = t.n_taxis_incl_static.sum()
    s["taxi_share"] = share(s.taxis, s.cars)
    s["taxi_share_excl_static"] = share(t.n_taxis.sum(), t.n_cars.sum())
    s["rule_taxi_share"] = share(t.n_rule_taxis.sum(), t.n_cars.sum())
    s["rule_taxi_share_incl_red"] = share(t.n_rule_taxis_red.sum(), t.n_cars.sum())
    s["taxi_share_all_daylight"] = share(d.n_taxis.sum(), d.n_cars.sum())
    s = s.reset_index()
    if CAMERA_CONTEXT.exists():
        s = pd.read_parquet(CAMERA_CONTEXT).merge(s, on="camera_id", how="right")
    num = ["frames", "valid_frames", "daylight_frames", "thesis_frames", "cars", "taxis"]
    s[num] = s[num].fillna(0).astype(int)
    return s


def data_quality(fc: pd.DataFrame) -> pd.DataFrame:
    return (fc.assign(reason=fc.invalid_reason.fillna("valid"))
            .groupby(["camera_id", "reason"]).size().rename("frames").reset_index())


def run():
    config.ensure_dirs()
    fc = frame_counts()
    tables = {
        "frame_counts": fc,
        "camera_hour": camera_hour(fc),
        "camera_summary": camera_summary(fc),
        "data_quality": data_quality(fc),
    }
    for name, df in tables.items():
        df.to_parquet(config.GOLD / f"{name}.parquet", index=False)
    tmp = DB.with_suffix(".tmp.duckdb")
    tmp.unlink(missing_ok=True)
    with duckdb.connect(str(tmp)) as con:
        for name in tables:
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_parquet(?)", [str(config.GOLD / f"{name}.parquet")])
    tmp.replace(DB)
    cs = tables["camera_summary"]
    print(f"gold: {len(fc):,} frames, {int(fc.in_thesis.sum()):,} thesis frames, "
          f"{cs.taxi_share.notna().sum()} cameras with a taxi share -> {config.GOLD}")
    return config.GOLD


if __name__ == "__main__":
    run()
