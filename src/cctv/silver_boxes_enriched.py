"""Step 5, silver_boxes_enriched: one row per vehicle after merging duplicates, with taxi and static flags.

Rules (re-runnable without the GPU; the audit fixes are in docs/audit/SUMMARY.md):
  merge          car/bus/truck boxes of one frame with IoU >= MERGE_IOU are one vehicle; the highest-confidence
                 label is kept (`cls`), every label seen is in `classes`
  is_counted     conf >= COUNT_CONF and both sides >= MIN_SIDE px
  is_car         counted and cls == "car" (D2). Buses and trucks are not passenger cars...
  rule_taxi      ...patched colour baseline: pink >= TAXI_FRAC, or yellow + green >= TAXI_FRAC (orange dropped)
  rule_taxi_red  sensitivity: rule_taxi or red >= TAXI_FRAC (pink taxis often render in the red range)
  clf_taxi       crop classifier says taxi (D1); null until data/silver/taxi_scores.parquet exists
  is_taxi        clf_taxi when scores exist, else rule_taxi
  eligible_car   the taxi-share denominator: counted, both sides >= ELIGIBLE_MIN_SIDE px (the classifier's
                 training range), and (is_car or is_taxi), so a taxi YOLO called a bus or truck is recovered (D2)
  is_static      the box position (IoU >= STATIC_IOU) is occupied in >= STATIC_SHARE of the camera-day's valid
                 frames: parked cars, taxi ranks, signs. Flagged, never dropped; gold reports both ways.
Output: data/silver/boxes.parquet
"""
import numpy as np
import pandas as pd

from . import config
from .boxes import box_id, iou_matrix, merge_cross_class

DET_DIR = config.SILVER / "detections"
FRAMES = config.SILVER / "frames.parquet"
SCORES = config.SILVER / "taxi_scores.parquet"
OUT = config.SILVER / "boxes.parquet"

MERGE_IOU = 0.7
COUNT_CONF = 0.25
MIN_SIDE = 6
ELIGIBLE_MIN_SIDE = 14  # classifier training crops were >= 14 px; smaller cars get few taxi calls (4.6% vs 11%)
TAXI_FRAC = 0.22
# chosen on validation sites so the predicted taxi rate matches the labelled rate (data/classifier/threshold.json)
_TH = config.DATA / "classifier" / "threshold.json"
CLF_THRESHOLD = __import__("json").loads(_TH.read_text())["threshold"] if _TH.exists() else 0.5
STATIC_IOU = 0.5
STATIC_SHARE = 0.25
STATIC_MIN_FRAMES = 5


def load_detections() -> pd.DataFrame:
    shards = sorted(DET_DIR.glob("camera_*.parquet"))
    if not shards:
        raise FileNotFoundError(f"no detection shards in {DET_DIR}")
    return pd.concat([pd.read_parquet(p) for p in shards], ignore_index=True)


def static_flags(d: pd.DataFrame, usable: pd.Series) -> np.ndarray:
    """For each usable box, the number of distinct frames that day with a box at IoU >= STATIC_IOU."""
    occupied = np.zeros(len(d), dtype=np.int32)
    sub = d[usable]
    for _, idx in sub.groupby(["camera_id", "date"]).indices.items():
        rows = sub.index.to_numpy()[idx]
        xy = d.loc[rows, ["x1", "y1", "x2", "y2"]].to_numpy(float)
        frame = pd.factorize(d.loc[rows, "ts"])[0]
        hit = (iou_matrix(xy, xy) >= STATIC_IOU).astype(np.float32)
        onehot = np.zeros((len(rows), frame.max() + 1), np.float32)
        onehot[np.arange(len(rows)), frame] = 1
        occupied[rows] = ((hit @ onehot) > 0).sum(axis=1)  # includes the box's own frame
    return occupied


def enrich(raw: pd.DataFrame, frames: pd.DataFrame, scores: "pd.DataFrame | None" = None) -> pd.DataFrame:
    raw = raw.copy()
    raw["ts"] = pd.to_datetime(raw["ts"])
    d = merge_cross_class(raw, MERGE_IOU)
    d["box_id"] = box_id(d)
    d["w"], d["h"] = d.x2 - d.x1, d.y2 - d.y1
    d["is_counted"] = (d.conf >= COUNT_CONF) & (d.w >= MIN_SIDE) & (d.h >= MIN_SIDE)
    d["is_car"] = d.is_counted & d.cls.eq("car")
    fw = d.cls.isin(["car", "bus", "truck"])

    f = lambda c: d[c].fillna(0.0)  # noqa: E731
    d["rule_taxi"] = d.is_counted & fw & ((f("f_pink") >= TAXI_FRAC) | (f("f_yellow") + f("f_green") >= TAXI_FRAC))
    d["rule_taxi_red"] = d.rule_taxi | (d.is_counted & fw & (f("f_red") >= TAXI_FRAC))
    d["rule_colour"] = np.select(
        [f("f_pink") >= TAXI_FRAC, f("f_yellow") + f("f_green") >= TAXI_FRAC, f("f_red") >= TAXI_FRAC],
        ["pink", "yellowgreen", "red"], default=None)
    d.loc[~d.rule_taxi_red, "rule_colour"] = None

    if scores is not None and len(scores):
        d = d.merge(scores[["box_id", "taxi_prob"]], on="box_id", how="left")
        d["clf_taxi"] = (d.taxi_prob >= CLF_THRESHOLD).astype("boolean").where(d.taxi_prob.notna())
        d["is_taxi"] = d.is_counted & fw & d.clf_taxi.fillna(d.rule_taxi).astype(bool)
        d["taxi_source"] = np.where(d.taxi_prob.notna(), "classifier", "rule")
    else:
        d["taxi_prob"], d["clf_taxi"] = np.nan, pd.NA
        d["is_taxi"] = d.rule_taxi
        d["taxi_source"] = "rule"
    big_enough = (d.w >= ELIGIBLE_MIN_SIDE) & (d.h >= ELIGIBLE_MIN_SIDE)
    d["eligible_car"] = d.is_counted & big_enough & (d.is_car | d.is_taxi)
    d["is_taxi"] = d.is_taxi & big_enough  # numerator and denominator share the same size limit

    fr = frames[["camera_id", "ts", "is_valid", "invalid_reason", "is_daylight"]].copy()
    fr["ts"] = pd.to_datetime(fr["ts"])
    d = d.merge(fr, on=["camera_id", "ts"], how="left")
    d["is_valid"] = d.is_valid.astype("boolean").fillna(False).astype(bool)
    d["is_daylight"] = d.is_daylight.astype("boolean").fillna(False).astype(bool)
    d["date"] = d.ts.dt.date

    usable = d.is_valid & d.is_counted & fw
    day_frames = (fr[fr.is_valid.astype(bool)].assign(date=lambda x: x.ts.dt.date)
                  .groupby(["camera_id", "date"]).size().rename("day_valid_frames"))
    d = d.join(day_frames, on=["camera_id", "date"])
    d["static_frames"] = static_flags(d, usable)
    d["is_static"] = usable & (d.static_frames >= STATIC_MIN_FRAMES) & \
        (d.static_frames >= STATIC_SHARE * d.day_valid_frames.fillna(np.inf))
    return d


def run():
    frames = pd.read_parquet(FRAMES)
    scores = pd.read_parquet(SCORES) if SCORES.exists() else None
    raw = load_detections()
    d = enrich(raw, frames, scores)
    d.to_parquet(OUT, index=False)
    c = d[d.is_counted]
    print(f"silver_boxes_enriched: {len(raw):,} raw -> {len(d):,} merged boxes, {int(c.eligible_car.sum()):,} "
          f"eligible cars, {int(c.is_taxi.sum()):,} taxis ({d.taxi_source.iloc[0] if len(d) else '-'}), "
          f"{int(c.is_static.sum()):,} static -> {OUT}")
    return OUT


if __name__ == "__main__":
    run()
