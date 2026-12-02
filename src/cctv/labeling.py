"""Sample car crops for hand labelling (D1).

Run again after more detection shards exist: it adds crops from new cameras and never removes or relabels
existing ones. Crops are daylight, valid, merged four-wheeler boxes with confidence >= 0.25 and both sides
>= 14 px. Colourful boxes (possible taxis) are oversampled so the classifier sees enough positives;
`stratum` records why each crop was picked so the label set can be reweighted later.

Outputs:
  data/labels/crops/<crop_id>.jpg   crop with a 30% margin, the box outlined, scaled to 192 px
  data/labels/candidates.csv        one row per crop with its source box
Labels are written by tools/label_server.py to reference/taxi_labels.csv (versioned in git).
"""
import argparse

import cv2
import numpy as np
import pandas as pd

from . import config
from .boxes import box_id, merge_cross_class
from .images import read_bgr

LABEL_DIR = config.DATA / "labels"
CROPS = LABEL_DIR / "crops"
CANDIDATES = LABEL_DIR / "candidates.csv"
MIN_SIDE = 14
DAY_SUN = 6.0


def stratum(row) -> str:
    f = {k: row.get(f"f_{k}", 0) or 0 for k in ("pink", "red", "yellow", "green", "blue", "orange")}
    if f["pink"] + f["red"] >= 0.15:
        return "pinkred"
    if f["yellow"] + f["green"] >= 0.15:
        return "yellowgreen"
    if f["blue"] >= 0.15:
        return "blue"
    if f["orange"] >= 0.15:
        return "orange"
    return "plain"


def save_crop(img, r, path):
    h, w = img.shape[:2]
    bw, bh = r.x2 - r.x1, r.y2 - r.y1
    mx, my = 0.3 * bw, 0.3 * bh
    X1, Y1 = int(max(0, r.x1 - mx)), int(max(0, r.y1 - my))
    X2, Y2 = int(min(w, r.x2 + mx)), int(min(h, r.y2 + my))
    crop = img[Y1:Y2, X1:X2].copy()
    s = 192 / max(crop.shape[:2])
    crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    p1 = (int((r.x1 - X1) * s), int((r.y1 - Y1) * s))
    p2 = (int((r.x2 - X1) * s), int((r.y2 - Y1) * s))
    cv2.rectangle(crop, p1, p2, (0, 255, 255), 1)
    cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(path))


def sample(per_camera: int, colour_share: float, seed: int) -> pd.DataFrame:
    frames = pd.read_parquet(config.SILVER / "frames.parquet",
                             columns=["camera_id", "ts", "path", "is_valid", "sun_elev"])
    shards = sorted((config.SILVER / "detections").glob("camera_*.parquet"))
    old = pd.read_csv(CANDIDATES) if CANDIDATES.exists() else pd.DataFrame(columns=["camera_id"])
    done = set(old.camera_id.astype(int))
    picks = []
    rng = np.random.default_rng(seed)
    for p in shards:
        cam = int(p.stem.split("_")[1])
        if cam in done:
            continue
        d = pd.read_parquet(p)
        d = d[d.cls.isin(["car", "bus", "truck"])]
        d = merge_cross_class(d)
        d = d.merge(frames, on=["camera_id", "ts"])
        d = d[d.is_valid & (d.sun_elev >= DAY_SUN) & (d.conf >= 0.25)
              & ((d.x2 - d.x1) >= MIN_SIDE) & ((d.y2 - d.y1) >= MIN_SIDE)]
        if d.empty:
            continue
        d = d.assign(stratum=d.apply(stratum, axis=1))
        n_col = int(per_camera * colour_share)
        col = d[d.stratum != "plain"]
        col = col.sample(min(n_col, len(col)), random_state=int(rng.integers(1e9)))
        rest = d.drop(col.index)
        plain = rest.sample(min(per_camera - len(col), len(rest)), random_state=int(rng.integers(1e9)))
        picks.append(pd.concat([col, plain]))
    if not picks:
        return old
    new = pd.concat(picks, ignore_index=True)
    start = 0 if old.empty else int(old.crop_id.str[1:].astype(int).max()) + 1
    new["crop_id"] = [f"c{start + i:05d}" for i in range(len(new))]
    new["box_id"] = box_id(new)
    new = new.sample(frac=1, random_state=seed).reset_index(drop=True)  # shuffle so pages mix cameras
    CROPS.mkdir(parents=True, exist_ok=True)
    for path, grp in new.groupby("path"):
        img = read_bgr(path)
        if img is None:
            continue
        for r in grp.itertuples():
            save_crop(img, r, CROPS / f"{r.crop_id}.jpg")
    cols = ["crop_id", "box_id", "camera_id", "ts", "cls", "classes", "conf", "x1", "y1", "x2", "y2", "stratum",
            "f_pink", "f_red", "f_yellow", "f_green", "f_blue", "f_orange", "path"]
    if not old.empty and "box_id" not in old:
        old["box_id"] = box_id(old)
    out = pd.concat([old, new[cols]], ignore_index=True)
    out.to_csv(CANDIDATES, index=False)
    print(f"labeling: +{len(new)} crops from {new.camera_id.nunique()} new cameras, {len(out)} total; "
          f"strata {new.stratum.value_counts().to_dict()}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-camera", type=int, default=16)
    ap.add_argument("--colour-share", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    sample(a.per_camera, a.colour_share, a.seed)
