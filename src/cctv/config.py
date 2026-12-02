"""Paths and constants shared by every pipeline step.

Times are naive Asia/Bangkok local datetimes everywhere (filenames, gauges, gold tables).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = Path(os.environ.get("CCTV_DATASET", r"E:\CEDT\4_Y2T1\cctv_images(1)\cctv_images"))
DATA = Path(os.environ.get("CCTV_DATA", ROOT / "data"))
BRONZE = DATA / "bronze"
SILVER = DATA / "silver"
GOLD = DATA / "gold"
REFERENCE = ROOT / "reference"  # small source tables versioned in git
CAMERA_INFO = REFERENCE / "cctv_info.csv"  # from the course Drive folder

# optional subset for test runs, e.g. CCTV_CAMERAS=176,177
CAMERAS = [int(x) for x in os.environ.get("CCTV_CAMERAS", "").split(",") if x.strip()] or None

STUDY_START = "2026-08-25"
STUDY_END = "2026-08-31"  # inclusive

# thesis bands, metres from the nearest rail stop (Q16, Q22)
NEAR_M = 500
FAR_M = 1000

# detection (Q11)
YOLO_MODEL = os.environ.get("CCTV_YOLO", str(ROOT / "models" / "yolo26m.pt"))
YOLO_IMGSZ = 640       # source frames are 352x288; 640 upsamples about 2x for small cars
YOLO_CONF = 0.10       # keep low-confidence boxes; the threshold is chosen in silver
VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

# frame quality (Q5, Q13)
DAYLIGHT_SUN_ELEV = 0.0     # degrees; sun above the horizon
DARK_DAY_BRIGHTNESS = 40.0  # mean grey level; darker than this while the sun is up means a stale night frame


def ensure_dirs():
    for p in (BRONZE, SILVER, GOLD):
        p.mkdir(parents=True, exist_ok=True)
