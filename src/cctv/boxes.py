"""Box geometry helpers shared by enrichment and labelling."""
import numpy as np
import pandas as pd

FOUR_WHEEL = ("car", "bus", "truck")


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Pairwise IoU between boxes a (N,4) and b (M,4) in x1,y1,x2,y2."""
    ix1 = np.maximum(a[:, None, 0], b[None, :, 0])
    iy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix2 = np.minimum(a[:, None, 2], b[None, :, 2])
    iy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    union = area_a[:, None] + area_b[None, :] - inter
    return np.where(union > 0, inter / union, 0.0)


def merge_cross_class(d: pd.DataFrame, iou: float = 0.7) -> pd.DataFrame:
    """Collapse four-wheeler boxes that YOLO labelled twice (car and bus/truck) for the same vehicle.

    Within each frame, boxes are taken in descending confidence; any lower-confidence four-wheeler box with
    IoU >= iou against a kept box is dropped. Kept boxes record every class seen (`classes`) and the best car
    confidence (`car_conf`). Motorcycles pass through untouched.
    """
    d = d.reset_index(drop=True)
    fw = d[d.cls.isin(FOUR_WHEEL)]
    keep = np.ones(len(d), bool)
    classes = d.cls.astype(object).copy()
    car_conf = np.where(d.cls.eq("car"), d.conf, np.nan)
    xy = d[["x1", "y1", "x2", "y2"]].to_numpy(float)
    conf = d.conf.to_numpy(float)
    for _, idx in fw.groupby(["camera_id", "ts"]).indices.items():
        rows = fw.index.to_numpy()[idx]
        if len(rows) < 2:
            continue
        rows = rows[np.argsort(-conf[rows])]
        m = iou_matrix(xy[rows], xy[rows])
        alive = np.ones(len(rows), bool)
        for i in range(len(rows)):
            if not alive[i]:
                continue
            dup = np.where(alive & (m[i] >= iou))[0]
            dup = dup[dup != i]
            if len(dup):
                alive[dup] = False
                keep[rows[dup]] = False
                seen = {classes[rows[i]], *[d.cls.iat[r] for r in rows[dup]]}
                classes[rows[i]] = "+".join(sorted(seen))
                cc = [car_conf[rows[i]], *[car_conf[r] for r in rows[dup]]]
                car_conf[rows[i]] = np.nanmax(cc) if not np.all(np.isnan(cc)) else np.nan
    out = d.assign(classes=classes, car_conf=car_conf)
    return out[keep].reset_index(drop=True)


def box_id(d: pd.DataFrame) -> pd.Series:
    """Stable id from camera, time and box corners rounded to 0.1 px (shared by crops, scores and boxes)."""
    ts = pd.to_datetime(d["ts"]).dt.strftime("%Y%m%d%H%M%S")
    xy = d[["x1", "y1", "x2", "y2"]].astype(float).round(1)
    return (d["camera_id"].astype(int).astype(str) + "_" + ts + "_" + xy.x1.map("{:.1f}".format) + "_"
            + xy.y1.map("{:.1f}".format) + "_" + xy.x2.map("{:.1f}".format) + "_" + xy.y2.map("{:.1f}".format))
