"""Reading the raw CCTV files safely.

Known traps (verified in v1):
- Every JPEG has an ASP.NET HTML page appended after the end-of-image marker, so file hashes never match.
- About 500 files named .jpg are really 400x266 blank white PNGs.
- Paths contain Thai text and a folder named "cctv_images(1)"; cv2.imread fails on non-ASCII paths on Windows,
  so files are read as bytes and decoded from memory.
"""
import hashlib
import re
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

_STAMP = re.compile(r"^(\d{8})_(\d{6})$")


def parse_filename(path: Path):
    """Return (camera_id, timestamp) from '<camera>_<name>_<name>_<YYYYMMDD>_<HHMMSS>.jpg'.

    The camera id comes from the parent folder, and the stamp is split from the right so Thai name parts
    (which may contain underscores) cannot break parsing.
    """
    camera_id = int(path.parent.name)
    parts = path.stem.rsplit("_", 2)
    if len(parts) != 3 or not _STAMP.match(f"{parts[1]}_{parts[2]}"):
        return camera_id, None
    return camera_id, datetime.strptime(parts[1] + parts[2], "%Y%m%d%H%M%S")


def sniff_format(raw: bytes) -> str:
    if raw[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    return "unknown"


def trailer_bytes(raw: bytes) -> int:
    """Bytes after the last JPEG end-of-image marker (the appended HTML page). 0 for non-JPEG."""
    if sniff_format(raw) != "jpeg":
        return 0
    end = raw.rfind(b"\xff\xd9")
    if end < 0:
        return 0
    # the HTML page itself contains no FFD9, so the last marker ends the image
    return len(raw) - (end + 2)


def decode(raw: bytes):
    """Decode by content, not by extension. Returns a BGR array or None."""
    arr = np.frombuffer(raw, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def read_bgr(path) -> "np.ndarray | None":
    return decode(Path(path).read_bytes())


def pixel_hash(img: np.ndarray) -> str:
    """Hash of decoded pixels, so the appended HTML page does not affect duplicate detection."""
    return hashlib.blake2b(np.ascontiguousarray(img).tobytes(), digest_size=12).hexdigest()


def measures(img: np.ndarray) -> dict:
    """Cheap per-image measurements; the rules that use them live in silver_frames."""
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    b, g, r = (img[..., i].astype(np.int16) for i in range(3))
    return {
        "brightness": float(grey.mean()),
        "contrast": float(grey.std()),
        "sharpness": float(cv2.Laplacian(grey, cv2.CV_64F).var()),
        "saturation": float(hsv[..., 1].mean()),
        "white_frac": float((grey >= 245).mean()),
        "green_cast_frac": float(((g - np.maximum(r, b)) > 40).mean()),  # corrupted neon-green decode
    }
