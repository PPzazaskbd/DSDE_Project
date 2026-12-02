"""Step 4, silver_detections: YOLO vehicle boxes, one row per box (Q10, Q11, Q19).

Runs on every decodable frame, including night and invalid frames; filtering happens later.
Colour fractions are measured here, while the pixels are in memory, so later steps never decode again.
The taxi decision itself is made in silver_boxes_enriched.

Output: one shard per camera in data/silver/detections/, so an interrupted run resumes where it stopped.
"""
import os
import time

import cv2
import numpy as np
import pandas as pd

from . import config
from .images import read_bgr

FRAMES = config.SILVER / "frames.parquet"
OUT_DIR = config.SILVER / "detections"
FOUR_WHEEL = {"car", "bus", "truck"}  # from footbridges YOLO often labels taxis as bus or truck

# OpenCV HSV ranges (H in 0-180) carried over from v1, tuned on its contact sheets.
HUES = {
    "pink": [((145, 70, 110), (168, 255, 255))],
    "orange": [((8, 150, 140), (18, 255, 255))],
    "yellow": [((19, 90, 120), (38, 255, 255))],
    "green": [((39, 90, 80), (85, 255, 255))],
    "red": [((0, 120, 90), (6, 255, 255)), ((169, 120, 90), (180, 255, 255))],
    "blue": [((95, 120, 70), (125, 255, 255))],
}


def colour_fracs(crop: np.ndarray) -> dict:
    """Share of the box's inner 70% (edges hold road and background) in each hue range."""
    h, w = crop.shape[:2]
    if h < 6 or w < 6:
        return {f"f_{k}": np.nan for k in HUES}
    inner = crop[int(h * 0.15):int(h * 0.85), int(w * 0.15):int(w * 0.85)]
    hsv = cv2.cvtColor(inner, cv2.COLOR_BGR2HSV)
    n = hsv.shape[0] * hsv.shape[1]
    out = {}
    for name, ranges in HUES.items():
        m = np.zeros(hsv.shape[:2], bool)
        for lo, hi in ranges:
            m |= cv2.inRange(hsv, np.array(lo), np.array(hi)) > 0
        out[f"f_{name}"] = float(m.sum()) / n
    return out


def shard_path(camera_id: int):
    return OUT_DIR / f"camera_{camera_id}.parquet"


def detect_camera(model, frames: pd.DataFrame, batch: int = 32) -> pd.DataFrame:
    rows = []
    recs = frames[["camera_id", "ts", "path"]].to_dict("records")
    for i in range(0, len(recs), batch):
        chunk = recs[i:i + batch]
        imgs = [read_bgr(r["path"]) for r in chunk]
        ok = [(r, im) for r, im in zip(chunk, imgs) if im is not None]
        if not ok:
            continue
        results = model.predict([im for _, im in ok], imgsz=config.YOLO_IMGSZ, conf=config.YOLO_CONF,
                                classes=list(config.VEHICLE_CLASSES), verbose=False, device=0)
        for (r, im), res in zip(ok, results):
            b = res.boxes
            for (x1, y1, x2, y2), cls, conf in zip(b.xyxy.cpu().numpy(), b.cls.cpu().numpy().astype(int),
                                                   b.conf.cpu().numpy()):
                name = config.VEHICLE_CLASSES[int(cls)]
                row = {"camera_id": r["camera_id"], "ts": r["ts"], "cls": name, "conf": float(conf),
                       "x1": float(x1), "y1": float(y1), "x2": float(x2), "y2": float(y2)}
                if name in FOUR_WHEEL:
                    row |= colour_fracs(im[int(y1):int(y2), int(x1):int(x2)])
                rows.append(row)
    cols = ["camera_id", "ts", "cls", "conf", "x1", "y1", "x2", "y2"] + [f"f_{k}" for k in HUES]
    return pd.DataFrame(rows, columns=cols)


def run(cameras=None):
    from ultralytics import YOLO

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = pd.read_parquet(FRAMES, columns=["camera_id", "ts", "path", "decoded"])
    frames = frames[frames.decoded.fillna(False)]
    if cameras:
        frames = frames[frames.camera_id.isin(cameras)]
    todo = [c for c in sorted(frames.camera_id.unique()) if not shard_path(c).exists()]
    print(f"silver_detections: {len(todo)} cameras to run, {frames.camera_id.nunique() - len(todo)} already done")
    if not todo:
        return OUT_DIR
    model = YOLO(config.YOLO_MODEL)
    t0, done = time.time(), 0
    for k, cam in enumerate(todo, 1):
        f = frames[frames.camera_id == cam]
        boxes = detect_camera(model, f)
        tmp = shard_path(cam).with_suffix(".tmp")
        boxes.to_parquet(tmp, index=False)
        os.replace(tmp, shard_path(cam))
        done += len(f)
        print(f"  [{k}/{len(todo)}] camera {cam}: {len(f)} frames, {len(boxes)} boxes, "
              f"{done / (time.time() - t0):.1f} frames/s", flush=True)
    return OUT_DIR


if __name__ == "__main__":
    run(config.CAMERAS)
