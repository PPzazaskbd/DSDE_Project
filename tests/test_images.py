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
    base = dict(file="f.jpg", path="p", decoded=True, format="jpeg", white_frac=0.0, brightness=120.0,
                width=352, contrast=40.0, green_cast_frac=0.0)
    return pd.DataFrame([base | r for r in rows])


def test_frame_rules(monkeypatch):
    monkeypatch.setattr(silver_frames, "cameras",
                        lambda: pd.DataFrame({"camera_id": [1], "lat": [13.75], "lon": [100.5]}))
    df = silver_frames.build(_frames([
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 0), pixel_hash="a"),
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 10), pixel_hash="a"),                    # frozen
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 20), pixel_hash="b", format="png"),      # blank
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 30), pixel_hash="c", width=246),        # test card
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 40), pixel_hash="f", contrast=5.0),     # grey wash
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12, 50), pixel_hash="g", green_cast_frac=0.5),  # neon green
        dict(camera_id=1, ts=datetime(2026, 8, 26, 6, 5), pixel_hash="h"),                     # twilight
        dict(camera_id=1, ts=datetime(2026, 9, 2, 12, 0), pixel_hash="d"),                      # out of range
        dict(camera_id=1, ts=datetime(2026, 8, 26, 22, 0), pixel_hash="e", brightness=10.0),    # real night
    ]))
    got = dict(zip(df.ts.dt.strftime("%d %H:%M"), df.invalid_reason.fillna("valid")))
    assert got == {"26 12:00": "valid", "26 12:10": "frozen", "26 12:20": "blank", "26 12:30": "test_card",
                   "26 12:40": "corrupt", "26 12:50": "corrupt", "02 12:00": "out_of_range",
                   "26 22:00": "valid", "26 06:05": "valid"}
    daylight = dict(zip(df.ts.dt.strftime("%d %H:%M"), df.is_daylight))
    assert daylight["26 12:00"] and not daylight["26 22:00"] and not daylight["26 06:05"]  # sun below 6 deg


def test_merge_cross_class_keeps_one_box_and_all_labels():
    from cctv.boxes import merge_cross_class
    d = pd.DataFrame([
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12), cls="truck", conf=0.8, x1=0, y1=0, x2=10, y2=10),
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12), cls="car", conf=0.6, x1=0, y1=0, x2=10, y2=10.5),
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12), cls="car", conf=0.9, x1=50, y1=50, x2=60, y2=60),
        dict(camera_id=1, ts=datetime(2026, 8, 26, 12), cls="motorcycle", conf=0.9, x1=0, y1=0, x2=10, y2=10),
    ])
    m = merge_cross_class(d)
    assert len(m) == 3
    merged = m[m.x2 == 10].query("cls != 'motorcycle'").iloc[0]
    assert merged.cls == "truck" and merged.classes == "car+truck" and merged.car_conf == 0.6


def test_static_flag_uses_overlap_not_grid():
    from cctv.silver_boxes_enriched import enrich
    ts = [datetime(2026, 8, 26, 12, m) for m in range(0, 60, 10)]
    raw = pd.DataFrame([dict(camera_id=1, ts=t, cls="car", conf=0.9, x1=7.0 + i % 2, y1=7.0, x2=40.0 + i % 2,
                             y2=30.0, f_pink=0, f_yellow=0, f_green=0, f_red=0) for i, t in enumerate(ts)])
    frames = pd.DataFrame(dict(camera_id=1, ts=ts, is_valid=True, invalid_reason=None, is_daylight=True))
    out = enrich(raw, frames)
    assert out.is_static.all()  # jitter across the old 8 px grid line no longer breaks it
