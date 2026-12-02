"""Step 1, bronze_images: one row per image file with file facts and pixel measurements.

Nothing is filtered here. Rules that turn these facts into valid/invalid flags live in silver_frames.
Output: data/bronze/images.parquet
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from . import config
from .images import decode, measures, parse_filename, pixel_hash, sniff_format, trailer_bytes

OUT = config.BRONZE / "images.parquet"


def list_files(cameras=None):
    files = []
    for folder in sorted(config.DATASET.iterdir()):
        if not folder.is_dir() or not folder.name.isdigit():
            continue
        if cameras and int(folder.name) not in cameras:
            continue
        files.extend(sorted(folder.iterdir()))
    return files


def inspect(path: Path) -> dict:
    camera_id, ts = parse_filename(path)
    row = {"camera_id": camera_id, "ts": ts, "file": path.name, "path": str(path)}
    try:
        raw = path.read_bytes()
    except OSError as e:
        return row | {"read_error": str(e)}
    img = decode(raw)
    row |= {
        "file_bytes": len(raw),
        "format": sniff_format(raw),
        "trailer_bytes": trailer_bytes(raw),
        "decoded": img is not None,
    }
    if img is not None:
        h, w = img.shape[:2]
        row |= {"width": w, "height": h, "pixel_hash": pixel_hash(img)} | measures(img)
    return row


def run(cameras=None, workers=8) -> Path:
    config.ensure_dirs()
    files = list_files(cameras)
    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(inspect, files, chunksize=64))
    df = pd.DataFrame(rows).sort_values(["camera_id", "ts", "file"], na_position="last")
    df.to_parquet(OUT, index=False)
    print(f"bronze_images: {len(df):,} files from {df.camera_id.nunique()} cameras -> {OUT}")
    return OUT


if __name__ == "__main__":
    run(config.CAMERAS)
