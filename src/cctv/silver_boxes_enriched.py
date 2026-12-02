"""Step 5, silver_boxes_enriched: taxi colour rule, size filter and static flag per box (Q9, Q12).

Rules (all re-runnable without the GPU):
  is_counted   conf >= COUNT_CONF
  is_big       a four-wheeler larger than BIG_BOX x the camera's median four-wheeler (bus or van, not a taxi)
  eligible_car a counted four-wheeler that is not big; the taxi-share denominator
  taxi_colour  pink, orange, yellow or green when that hue fills >= TAXI_FRAC of the box interior
  is_red_car   eligible, not a taxi, red >= TAXI_FRAC (sensitivity: pink taxis sometimes render red)
  is_static    the same coarse box position appears in >= STATIC_SHARE of the camera-day's usable frames
               (parked vehicles, taxi ranks, signs). Flagged, never dropped; gold reports both versions.
Static detection only counts valid frames, so a frozen camera cannot make every box look static.
Output: data/silver/boxes.parquet
"""
import pandas as pd

from . import config

DET_DIR = config.SILVER / "detections"
FRAMES = config.SILVER / "frames.parquet"
OUT = config.SILVER / "boxes.parquet"

COUNT_CONF = 0.25
TAXI_HUES = ["pink", "orange", "yellow", "green"]
TAXI_FRAC = 0.22
BIG_BOX = 4.0
STATIC_CELL_PX = 8
STATIC_SHARE = 0.25
STATIC_MIN_FRAMES = 5
FOUR_WHEEL = {"car", "bus", "truck"}


def load_detections() -> pd.DataFrame:
    shards = sorted(DET_DIR.glob("camera_*.parquet"))
    if not shards:
        raise FileNotFoundError(f"no detection shards in {DET_DIR}")
    return pd.concat([pd.read_parquet(p) for p in shards], ignore_index=True)


def enrich(d: pd.DataFrame, frames: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["ts"] = pd.to_datetime(d["ts"])
    d["area"] = (d.x2 - d.x1) * (d.y2 - d.y1)
    d["is_counted"] = d.conf >= COUNT_CONF
    d["is_four_wheel"] = d.cls.isin(FOUR_WHEEL)
    med = d[d.is_four_wheel & d.is_counted].groupby("camera_id").area.median().rename("cam_median_area")
    d = d.join(med, on="camera_id")
    d["is_big"] = d.is_four_wheel & (d.area > BIG_BOX * d.cam_median_area)
    d["eligible_car"] = d.is_counted & d.is_four_wheel & ~d.is_big

    fr = d[[f"f_{h}" for h in TAXI_HUES]].fillna(0.0)
    best = fr.idxmax(axis=1).str[2:]
    is_taxi = d.eligible_car & (fr.max(axis=1) >= TAXI_FRAC)
    d["taxi_colour"] = best.where(is_taxi)
    d["is_taxi"] = is_taxi
    d["is_red_car"] = d.eligible_car & ~is_taxi & (d.f_red.fillna(0.0) >= TAXI_FRAC)

    f = frames[["camera_id", "ts", "is_valid", "invalid_reason", "is_daylight"]].copy()
    f["ts"] = pd.to_datetime(f["ts"])
    d = d.merge(f, on=["camera_id", "ts"], how="left")
    d["date"] = d.ts.dt.date

    usable = d.is_valid.fillna(False) & d.is_counted
    cells = (d.x1 // STATIC_CELL_PX).astype(int).astype(str) + "_" + (d.y1 // STATIC_CELL_PX).astype(int).astype(str) \
        + "_" + (d.x2 // STATIC_CELL_PX).astype(int).astype(str) + "_" + (d.y2 // STATIC_CELL_PX).astype(int).astype(str)
    d["cell"] = cells
    n_frames = (f[f.is_valid].assign(date=lambda x: x.ts.dt.date)
                .groupby(["camera_id", "date"]).size().rename("day_valid_frames"))
    cell_n = (d[usable].groupby(["camera_id", "date", "cell"]).ts.nunique().rename("cell_frames"))
    d = d.join(cell_n, on=["camera_id", "date", "cell"]).join(n_frames, on=["camera_id", "date"])
    d["is_static"] = (d.cell_frames.fillna(0) >= STATIC_MIN_FRAMES) & \
        (d.cell_frames.fillna(0) >= STATIC_SHARE * d.day_valid_frames.fillna(1e9))
    return d.drop(columns=["cell"])


def run():
    frames = pd.read_parquet(FRAMES)
    d = enrich(load_detections(), frames)
    d.to_parquet(OUT, index=False)
    c = d[d.is_counted]
    print(f"silver_boxes_enriched: {len(d):,} boxes, {int(c.eligible_car.sum()):,} eligible cars, "
          f"{int(c.is_taxi.sum()):,} colour-rule taxis, {int(c.is_static.sum()):,} static -> {OUT}")
    return OUT


if __name__ == "__main__":
    run()
