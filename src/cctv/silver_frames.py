"""Step 3, silver_frames: one row per image with time features and validity flags (Q5, Q13).

A frame is never deleted. `is_valid` is False with a reason when the first matching rule fires:
  unreadable     - file could not be read or decoded
  bad_name       - no timestamp in the filename
  out_of_range   - timestamp outside 25-31 Aug 2026
  blank          - a PNG placeholder or a mostly white frame
  duplicate_ts   - a second file for the same camera and timestamp
  frozen         - pixels identical to an earlier frame of the same camera (stale image served again)
  stale_night    - dark image while the sun is up (an old night frame served again)
Output: data/silver/frames.parquet
"""
from datetime import datetime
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
STALE_SUN_ELEV = 10.0  # only call a dark frame stale when the sun is clearly up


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
    decoded = df.get("decoded", pd.Series(False, index=df.index)).fillna(False).astype(bool)
    start, end = pd.Timestamp(config.STUDY_START), pd.Timestamp(config.STUDY_END) + pd.Timedelta(days=1)
    blank = (df["format"] == "png") | (df["white_frac"].fillna(0) >= BLANK_WHITE_FRAC)
    dup_ts = df.duplicated(["camera_id", "ts"], keep="first") & df.ts.notna()
    # frozen: any earlier frame of the same camera with identical pixels (blank frames are handled separately)
    frozen = df.pixel_hash.notna() & ~blank & df.duplicated(["camera_id", "pixel_hash"], keep="first")
    stale_night = (df.sun_elev > STALE_SUN_ELEV) & (df.brightness < config.DARK_DAY_BRIGHTNESS)

    rules = [
        ("unreadable", ~decoded),
        ("bad_name", df.ts.isna()),
        ("out_of_range", (df.ts < start) | (df.ts >= end)),
        ("blank", blank),
        ("duplicate_ts", dup_ts),
        ("frozen", frozen),
        ("stale_night", stale_night),
    ]
    reason = pd.Series(pd.NA, index=df.index, dtype="string")
    for name, mask in rules:
        reason = reason.mask(reason.isna() & mask.fillna(False), name)
    df["invalid_reason"] = reason
    df["is_valid"] = reason.isna()
    df["is_daylight"] = df.is_valid & (df.sun_elev > config.DAYLIGHT_SUN_ELEV)
    return df


def run() -> "Path":
    config.ensure_dirs()
    df = build(pd.read_parquet(SRC))
    df.to_parquet(OUT, index=False)
    counts = df.invalid_reason.fillna("valid").value_counts().to_dict()
    print(f"silver_frames: {len(df):,} frames {counts} -> {OUT}")
    return OUT


if __name__ == "__main__":
    run()
