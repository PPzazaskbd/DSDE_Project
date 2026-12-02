"""Step 3, silver_frames: one row per image with time features and validity flags (Q5, Q13).

A frame is never deleted. `is_valid` is False with a reason when the first matching rule fires:
  unreadable     file could not be read or decoded
  bad_name       no timestamp in the filename
  out_of_range   timestamp outside 25-31 Aug 2026
  blank          a PNG placeholder or a mostly white frame
  test_card      not a camera image size (246x205 colour bars from the streaming software)
  corrupt        neon-green decode error or grey H.264 wash (thresholds from the data audit)
  duplicate_ts   a second file for the same camera and timestamp
  frozen         pixels identical to an earlier frame of the same camera (stale image served again)
A brightness-based "stale night frame" rule was tried and dropped: camera auto-gain keeps night frames as bright
as cloudy mornings (it flagged normal 09:00 frames). Stale frames that repeat pixels are caught as frozen.
`is_daylight` needs a valid frame with the sun at least DAYLIGHT_SUN_ELEV degrees up; at 0-3 degrees the
audit found dark frames with headlights on.
Output: data/silver/frames.parquet
"""
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from astral import Observer
from astral.sun import elevation

from . import config

SRC = config.BRONZE / "images.parquet"
OUT = config.SILVER / "frames.parquet"
BKK = ZoneInfo("Asia/Bangkok")

BLANK_WHITE_FRAC = 0.90
MIN_WIDTH = 300
GREEN_CAST_FRAC = 0.30
GREY_WASH_CONTRAST = 16.0


def cameras() -> pd.DataFrame:
    cams = pd.read_csv(config.CAMERA_INFO, encoding="utf-8-sig")
    return cams.rename(columns={"latitude": "lat", "longitude": "lon"})[["camera_id", "lat", "lon"]]


def sun_elevation(df: pd.DataFrame) -> np.ndarray:
    out = np.full(len(df), np.nan)
    for i, (lat, lon, ts) in enumerate(zip(df.lat, df.lon, df.ts)):
        if pd.notna(ts) and pd.notna(lat):
            out[i] = elevation(Observer(lat, lon), ts.to_pydatetime().replace(tzinfo=BKK))
    return out


def build(img: pd.DataFrame) -> pd.DataFrame:
    df = img.merge(cameras(), on="camera_id", how="left")
    df["ts"] = pd.to_datetime(df["ts"])
    df["date"] = df.ts.dt.date
    df["hour"] = df.ts.dt.hour
    df["slot"] = df.ts.dt.floor("10min")
    df["dow"] = df.ts.dt.day_name()
    df["is_weekend"] = df.ts.dt.dayofweek >= 5
    df["sun_elev"] = sun_elevation(df)

    df = df.sort_values(["camera_id", "ts", "file"]).reset_index(drop=True)
    decoded = df["decoded"].astype("boolean").fillna(False).astype(bool) if "decoded" in df else \
        pd.Series(False, index=df.index)
    start = pd.Timestamp(config.STUDY_START)
    end = pd.Timestamp(config.STUDY_END) + pd.Timedelta(days=1)
    col = lambda name, fill: df[name].fillna(fill) if name in df else pd.Series(fill, index=df.index)  # noqa: E731
    blank = (df["format"] == "png") | (col("white_frac", 0.0) >= BLANK_WHITE_FRAC)
    test_card = decoded & (col("width", MIN_WIDTH) < MIN_WIDTH)
    corrupt = (col("green_cast_frac", 0.0) > GREEN_CAST_FRAC) | (decoded & (col("contrast", 99.0) < GREY_WASH_CONTRAST))
    dup_ts = df.duplicated(["camera_id", "ts"], keep="first") & df.ts.notna()
    frozen = df.pixel_hash.notna() & ~blank & ~test_card & df.duplicated(["camera_id", "pixel_hash"], keep="first")

    rules = [
        ("unreadable", ~decoded),
        ("bad_name", df.ts.isna()),
        ("out_of_range", (df.ts < start) | (df.ts >= end)),
        ("blank", blank),
        ("test_card", test_card),
        ("corrupt", corrupt),
        ("duplicate_ts", dup_ts),
        ("frozen", frozen),
    ]
    reason = pd.Series(pd.NA, index=df.index, dtype="string")
    for name, mask in rules:
        reason = reason.mask(reason.isna() & mask.fillna(False), name)
    df["invalid_reason"] = reason
    df["is_valid"] = reason.isna().astype(bool)
    df["is_daylight"] = (df.is_valid & (df.sun_elev >= config.DAYLIGHT_SUN_ELEV)).astype(bool)
    return df


def run():
    config.ensure_dirs()
    df = build(pd.read_parquet(SRC))
    df.to_parquet(OUT, index=False)
    counts = df.invalid_reason.fillna("valid").value_counts().to_dict()
    print(f"silver_frames: {len(df):,} frames {counts}, daylight {int(df.is_daylight.sum()):,} -> {OUT}")
    return OUT


if __name__ == "__main__":
    run()
