"""Put labelling crops on numbered contact sheets for AI pre-labelling (D1, option c).

    .venv\\Scripts\\python.exe tools\\make_label_sheets.py [n_batches]

Writes data/labels/sheets/sheet_NNN.jpg (4 x 6 tiles, numbered 1-24) and data/labels/sheets/index.csv
(sheet, tile, crop_id, batch). Crops already labelled by a human are skipped.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cctv import config  # noqa: E402

CROPS = config.DATA / "labels" / "crops"
OUT = config.DATA / "labels" / "sheets"
TILE, COLS, ROWS = 224, 6, 4


def main(n_batches=4):
    cand = pd.read_csv(config.DATA / "labels" / "candidates.csv")
    human = config.REFERENCE / "taxi_labels.csv"
    if human.exists():
        cand = cand[~cand.crop_id.isin(pd.read_csv(human).crop_id)]
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    ids = cand.crop_id.tolist()
    per = COLS * ROWS
    n_sheets = (len(ids) + per - 1) // per
    for s in range(n_sheets):
        canvas = np.full((ROWS * (TILE + 28), COLS * TILE, 3), 255, np.uint8)
        for t, cid in enumerate(ids[s * per:(s + 1) * per]):
            im = cv2.imdecode(np.fromfile(str(CROPS / f"{cid}.jpg"), np.uint8), cv2.IMREAD_COLOR)
            sc = (TILE - 8) / max(im.shape[:2])
            im = cv2.resize(im, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
            r, c = divmod(t, COLS)
            y0, x0 = r * (TILE + 28) + 28, c * TILE + 4
            canvas[y0:y0 + im.shape[0], x0:x0 + im.shape[1]] = im
            cv2.putText(canvas, str(t + 1), (c * TILE + 6, r * (TILE + 28) + 22), cv2.FONT_HERSHEY_SIMPLEX,
                        0.75, (0, 0, 0), 2, cv2.LINE_AA)
            rows.append({"sheet": f"sheet_{s:03d}", "tile": t + 1, "crop_id": cid, "batch": s % n_batches})
        cv2.imencode(".jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(OUT / f"sheet_{s:03d}.jpg"))
    pd.DataFrame(rows).to_csv(OUT / "index.csv", index=False)
    print(f"{n_sheets} sheets, {len(rows)} crops -> {OUT}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
