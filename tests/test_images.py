from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from cctv.images import decode, parse_filename, pixel_hash, sniff_format, trailer_bytes
from cctv import silver_frames


def _jpeg(color=(0, 0, 255)):
    img = np.full((32, 48, 3), color, np.uint8)
    return cv2.imencode(".jpg", img)[1].tobytes()


def test_parse_filename_thai_and_underscores():
    p = Path(r"E:\x\cctv_images(1)\cctv_images\1028\1028_แยก_สะพาน_แดง_20260825_061012.jpg")
    assert parse_filename(p) == (1028, datetime(2026, 8, 25, 6, 10, 12))


def test_parse_filename_without_stamp():
    assert parse_filename(Path("x/915/915_name.jpg")) == (915, None)


def test_html_trailer_does_not_change_pixel_hash():
    raw = _jpeg()
    with_html = raw + b"<html><body>ASP.NET page</body></html>"
    assert sniff_format(with_html) == "jpeg"
    assert trailer_bytes(raw) == 0
    assert trailer_bytes(with_html) == len(b"<html><body>ASP.NET page</body></html>")
    assert pixel_hash(decode(raw)) == pixel_hash(decode(with_html))


def test_png_named_jpg_is_detected_by_content():
    raw = cv2.imencode(".png", np.full((266, 400, 3), 255, np.uint8))[1].tobytes()
    assert sniff_format(raw) == "png"
    assert decode(raw) is not None


def _frames(rows):
    base = dict(file="f.jpg", path="p", decoded=True, format="jpeg", white_frac=0.0, brightness=120.0)
    return pd.DataFrame([base | r for r in rows])


def test_frame_rules(monkeypatch):
    monkeypatch.setattr(silver_frames, "cameras",
                        lambda: pd.DataFrame({"camera_id": [1], "lat": [13.75], "lon": [100.5]}))
    df = silver_frames.build(_frames([
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 0), pixel_hash="a"),
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 10), pixel_hash="a"),                    # frozen
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 20), pixel_hash="b", format="png"),      # blank
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 30), pixel_hash="c", brightness=10.0),   # stale night
        dict(camera_id=1, ts=datetime(2026, 9, 2, 12, 0), pixel_hash="d"),                      # out of range
        dict(camera_id=1, ts=datetime(2026, 8, 26, 22, 0), pixel_hash="e", brightness=10.0),    # real night
    ]))
    got = dict(zip(df.ts.dt.strftime("%d %H:%M"), df.invalid_reason.fillna("valid")))
    assert got == {"26 12:00": "valid", "26 12:10": "frozen", "26 12:20": "blank",
                   "26 12:30": "stale_night", "02 12:00": "out_of_range", "26 22:00": "valid"}
    night = df[df.ts.dt.hour == 22].iloc[0]
    assert not night.is_daylight
