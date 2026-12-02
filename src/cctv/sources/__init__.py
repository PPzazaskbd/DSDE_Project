"""Shared coordinates and atomic cache writes."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
import time
import numpy as np
import pandas as pd
import requests
from cctv import config

RADIUS = 6371000


def cameras():
    return pd.read_csv(config.CAMERA_INFO).rename(columns={"latitude": "lat", "longitude": "lon"})


def distances(lat, lon, other_lat, other_lon):
    a = (np.sin(np.radians(other_lat - lat) / 2) ** 2
         + np.cos(np.radians(lat)) * np.cos(np.radians(other_lat))
         * np.sin(np.radians(other_lon - lon) / 2) ** 2)
    return 2 * RADIUS * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def bounds(padding):
    cam = cameras()
    dy = np.degrees(padding / RADIUS)
    dx = dy / np.cos(np.radians(cam.lat.abs().max() + dy))
    return cam.lon.min()-dx, cam.lat.min()-dy, cam.lon.max()+dx, cam.lat.max()+dy


@contextmanager
def atomic(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        yield tmp
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(df, name):
    with atomic(config.SILVER / (name + ".parquet")) as tmp:
        df.to_parquet(tmp, index=False)
    return len(df)


def session():
    s = requests.Session()
    s.headers["User-Agent"] = "cctv-course-project/1.0 (university coursework)"
    return s


def request(s, method, url, **kwargs):
    for attempt in range(4):
        try:
            time.sleep(1)
            response = s.request(method, url, timeout=(20, 100), **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def download(s, url, path):
    with request(s, "GET", url, stream=True) as resp, atomic(path) as tmp:
        with tmp.open("wb") as f:
            for chunk in resp.iter_content(1024 * 1024):
                f.write(chunk)
