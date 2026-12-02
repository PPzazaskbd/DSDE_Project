"""Taxi crop classifier (D1): train on hand labels, evaluate on held-out sites, score every car box.

    python -m cctv.taxi_classifier train     # build split folders, fine-tune, evaluate on the test sites
    python -m cctv.taxi_classifier score     # write data/silver/taxi_scores.parquet for every counted 4-wheeler

Labels: reference/taxi_labels.csv (human) and reference/taxi_labels_luna.csv (GPT-6 Luna pre-labels, D1b);
values taxi, car, other, bad, unsure. Binary target: taxi vs not taxi;
"unsure" crops are left out. Sites are camera groups linked by distances under 200 m, so two cameras on
the same footbridge never sit on both sides of the split. Crops for training and scoring come from the same
function, so the model sees identical inputs in both.
"""
import json
import math
import shutil
import sys

import cv2
import numpy as np
import pandas as pd

from . import config
from .boxes import box_id
from .images import read_bgr

LABELS = config.REFERENCE / "taxi_labels.csv"          # human labels
LUNA_LABELS = config.REFERENCE / "taxi_labels_ai.csv"  # AI pre-labels, Gemini 4 Neon (D1b); human labels win
CANDIDATES = config.DATA / "labels" / "candidates.csv"
WORK = config.DATA / "classifier"
SCORES = config.SILVER / "taxi_scores.parquet"
BASE_MODEL = config.ROOT / "models" / "yolo26s-cls.pt"
IMGSZ = 128
SITE_M = 200
SPLIT = {"train": 0.6, "val": 0.2, "test": 0.2}
SEED = 13


def model_crop(img: np.ndarray, x1, y1, x2, y2, margin: float = 0.15) -> np.ndarray:
    h, w = img.shape[:2]
    bw, bh = x2 - x1, y2 - y1
    X1, Y1 = int(max(0, x1 - margin * bw)), int(max(0, y1 - margin * bh))
    X2, Y2 = int(min(w, x2 + margin * bw)), int(min(h, y2 + margin * bh))
    return img[Y1:Y2, X1:X2]


def sites() -> pd.Series:
    cams = pd.read_csv(config.CAMERA_INFO, encoding="utf-8-sig")
    lat, lon = np.radians(cams.latitude.to_numpy()), np.radians(cams.longitude.to_numpy())
    dlat, dlon = lat[:, None] - lat[None, :], lon[:, None] - lon[None, :]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2) ** 2
    dist = 2 * 6371000 * np.arcsin(np.sqrt(a))
    parent = list(range(len(cams)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(cams)):
        for j in range(i + 1, len(cams)):
            if dist[i, j] < SITE_M:
                parent[find(i)] = find(j)
    roots = [find(i) for i in range(len(cams))]
    site_of_root = {r: int(cams.camera_id.iloc[[k for k in range(len(cams)) if roots[k] == r]].min()) for r in set(roots)}
    return pd.Series([site_of_root[r] for r in roots], index=cams.camera_id.astype(int), name="site_id")


def labelled() -> pd.DataFrame:
    parts = []
    if LUNA_LABELS.exists():
        parts.append(pd.read_csv(LUNA_LABELS)[["crop_id", "label"]].assign(label_source="ai"))
    if LABELS.exists():
        parts.append(pd.read_csv(LABELS)[["crop_id", "label"]].assign(label_source="human"))
    lab = pd.concat(parts).drop_duplicates("crop_id", keep="last")  # human rows come last and win
    cand = pd.read_csv(CANDIDATES)
    if "box_id" not in cand:
        cand["box_id"] = box_id(cand)
    d = cand.merge(lab, on="crop_id")
    d = d[d.label != "unsure"].copy()
    d["target"] = np.where(d.label == "taxi", "taxi", "not_taxi")
    d["site_id"] = d.camera_id.astype(int).map(sites())
    return d


def assign_splits(d: pd.DataFrame) -> pd.DataFrame:
    """Shuffle sites, then fill train/val/test by crop count so each split gets about its share of taxis."""
    rng = np.random.default_rng(SEED)
    per_site = d.groupby("site_id").agg(n=("crop_id", "size"), taxi=("target", lambda s: (s == "taxi").sum()))
    order = rng.permutation(per_site.index.to_numpy())
    target = {k: v * per_site.taxi.sum() for k, v in SPLIT.items()}
    got = {k: 0 for k in SPLIT}
    split = {}
    for s in order:  # greedy: give each site to the split furthest below its taxi quota
        k = min(SPLIT, key=lambda k: got[k] / max(target[k], 1))
        split[s] = k
        got[k] += per_site.loc[s, "taxi"]
    return d.assign(split=d.site_id.map(split))


def build_folders(d: pd.DataFrame):
    if WORK.exists():
        shutil.rmtree(WORK / "data", ignore_errors=True)
    for path, grp in d.groupby("path"):
        img = read_bgr(path)
        if img is None:
            continue
        for r in grp.itertuples():
            out = WORK / "data" / r.split / r.target
            out.mkdir(parents=True, exist_ok=True)
            crop = model_crop(img, r.x1, r.y1, r.x2, r.y2)
            cv2.imencode(".jpg", crop)[1].tofile(str(out / f"{r.crop_id}.jpg"))


def metrics(y_true: np.ndarray, prob: np.ndarray, thr: float = 0.5) -> dict:
    pred = prob >= thr
    tp, fp = int((pred & y_true).sum()), int((pred & ~y_true).sum())
    fn, tn = int((~pred & y_true).sum()), int((~pred & ~y_true).sum())
    prec = tp / (tp + fp) if tp + fp else math.nan
    rec = tp / (tp + fn) if tp + fn else math.nan
    return {"n": len(y_true), "taxis": int(y_true.sum()), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": prec, "recall": rec, "f1": 2 * prec * rec / (prec + rec) if prec + rec else math.nan,
            "true_share": float(y_true.mean()), "predicted_share": float(pred.mean())}


def predict_crops(model, crops: list) -> np.ndarray:
    names = model.names
    taxi_idx = [k for k, v in names.items() if v == "taxi"][0]
    out = []
    for i in range(0, len(crops), 256):
        res = model.predict(crops[i:i + 256], imgsz=IMGSZ, verbose=False, device=0)
        out.extend(float(r.probs.data[taxi_idx]) for r in res)
    return np.array(out)


def train(epochs: int = 40):
    from ultralytics import YOLO
    d = assign_splits(labelled())
    build_folders(d)
    print(d.groupby(["split", "target"]).size().unstack(fill_value=0))
    model = YOLO(str(BASE_MODEL) if BASE_MODEL.exists() else "yolo26s-cls.pt")
    model.train(data=str(WORK / "data"), epochs=epochs, imgsz=IMGSZ, batch=64, project=str(WORK / "runs"),
                name="taxi", exist_ok=True, seed=SEED, patience=10, verbose=False, plots=False)
    best = YOLO(str(WORK / "runs" / "taxi" / "weights" / "best.pt"))
    report = {}
    for split in ("val", "test"):
        t = d[d.split == split]
        crops, ys = [], []
        for path, grp in t.groupby("path"):
            img = read_bgr(path)
            for r in grp.itertuples():
                crops.append(model_crop(img, r.x1, r.y1, r.x2, r.y2))
                ys.append(r.target == "taxi")
        prob = predict_crops(best, crops)
        report[split] = metrics(np.array(ys), prob)
        # colour-rule baseline on the same crops
        fr = t.fillna(0)
        rule = ((fr.f_pink >= 0.22) | (fr.f_yellow + fr.f_green >= 0.22)).to_numpy()
        report[split + "_rule"] = metrics(np.array(ys), rule.astype(float))
    (WORK / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return report


def score():
    """Score every counted four-wheeler box (all frames) with the trained model."""
    from ultralytics import YOLO
    from .silver_boxes_enriched import COUNT_CONF, MERGE_IOU, MIN_SIDE, load_detections
    from .boxes import merge_cross_class
    model = YOLO(str(WORK / "runs" / "taxi" / "weights" / "best.pt"))
    d = merge_cross_class(load_detections(), MERGE_IOU)
    d = d[d.cls.isin(["car", "bus", "truck"]) & (d.conf >= COUNT_CONF)
          & ((d.x2 - d.x1) >= MIN_SIDE) & ((d.y2 - d.y1) >= MIN_SIDE)].copy()
    d["box_id"] = box_id(d)
    paths = pd.read_parquet(config.SILVER / "frames.parquet", columns=["camera_id", "ts", "path"])
    d = d.merge(paths, on=["camera_id", "ts"])
    ids, probs, buf, buf_ids = [], [], [], []
    for k, (path, grp) in enumerate(d.groupby("path")):
        img = read_bgr(path)
        if img is None:
            continue
        buf.extend(model_crop(img, r.x1, r.y1, r.x2, r.y2) for r in grp.itertuples())
        buf_ids.extend(grp.box_id)
        if len(buf) >= 1024:
            probs.extend(predict_crops(model, buf)); ids.extend(buf_ids); buf, buf_ids = [], []
        if k % 5000 == 0:
            print(f"  scored {k:,} frames", flush=True)
    if buf:
        probs.extend(predict_crops(model, buf)); ids.extend(buf_ids)
    pd.DataFrame({"box_id": ids, "taxi_prob": probs}).to_parquet(SCORES, index=False)
    print(f"taxi_classifier: scored {len(ids):,} boxes -> {SCORES}")


if __name__ == "__main__":
    {"train": train, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "train"]()
