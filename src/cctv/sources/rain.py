"""BMA daily gauge history, in Bangkok local time."""
from datetime import datetime
import gzip
import json
import re

from bs4 import BeautifulSoup
import pandas as pd


from cctv import config
from . import atomic, cameras, distances, request, save, session

URL = "https://weather.bangkok.go.th/rain/RainHistory"
MM = ["mm_5m", "mm_15m", "mm_30m", "mm_1h", "mm_3h"]


def timestamp(value):
    day, month, year, hour, minute = map(int, re.split(r"[/ :]", value.strip()))
    return datetime(year - 543, month, day, hour, minute)


def parse_html(content, gauge_id, expected_code=None, expected_day=None):
    soup = BeautifulSoup(content.decode("utf-8-sig"), "html.parser")
    bodies = soup.find_all("tbody", id="rainhistorybody")
    if len(bodies) != 1:
        raise ValueError("Missing BMA rain history table")
    rows = []
    for row in bodies[0].find_all("tr", recursive=False):
        cells = [td.get_text().strip() for td in row.find_all("td", recursive=False)]
        if len(cells) < 9:
            if len(cells) <= 1:
                continue
            raise ValueError(f"Unexpected BMA columns: {cells}")
        ts = timestamp(cells[3])
        if expected_code is not None and cells[0] != expected_code:
            raise ValueError(f"Gauge {gauge_id} returned code {cells[0]} (expected {expected_code})")
        if expected_day is not None and ts.date() != expected_day:
            raise ValueError(f"Gauge {gauge_id} returned {ts.date()} for {expected_day}")
        rows.append([gauge_id, ts, *cells[4:9]])
    df = pd.DataFrame(rows, columns=["gauge_id", "ts", *MM])
    df["ts"] = pd.to_datetime(df.ts).astype("datetime64[ns]")
    for col in MM:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def gauges():
    records = json.loads((config.BRONZE/"rain/stations.json").read_text(encoding="utf8"))
    names = dict(rain_id="gauge_id", rain_code="code", rain_name_en="name_en",
                 latitude="lat", longitude="lon")
    return pd.DataFrame(records)[list(names)].rename(columns=names)


def nearest(stations):
    rows = []
    for c in cameras().itertuples():
        d = distances(c.lat, c.lon, stations.lat, stations.lon)
        for rank, (i, dist) in enumerate(d.nsmallest(2).items(), 1):
            rows.append((c.camera_id, rank, stations.at[i, "gauge_id"], dist))
    return pd.DataFrame(rows, columns=["camera_id", "rank", "gauge_id", "dist_m"])


def days(mapping):
    for gauge_id in sorted(mapping.gauge_id.unique()):
        for day in pd.date_range(config.STUDY_START, config.STUDY_END):
            path = config.BRONZE/f"rain/html/{gauge_id}_{day:%Y%m%d}.html.gz"
            yield int(gauge_id), day, path


def fetch():
    root = config.BRONZE/"rain"
    index = root/"index.html.gz"
    with session() as s:
        if not index.exists():
            response = request(s, "GET", URL)
            with atomic(root/"cookies.json") as tmp:
                tmp.write_text(json.dumps(s.cookies.get_dict()))
            with atomic(index) as tmp:
                tmp.write_bytes(gzip.compress(response.content))
        if not (root/"stations.json").exists():
            page = gzip.decompress(index.read_bytes()).decode("utf-8-sig")
            data = json.JSONDecoder().raw_decode(re.split(r"var\s+datawater\s*=\s*", page, maxsplit=1)[1])[0]
            with atomic(root/"stations.json") as tmp:
                tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
        s.cookies.update(json.loads((root/"cookies.json").read_text()))
        for gauge, day, path in days(nearest(gauges())):
            if path.exists():
                continue
            date = day.strftime("%d/%m/%Y")
            response = request(s, "POST", URL, data=dict(rain_station=gauge, datePick_start=date,
                datePick_end=date, StationTime_start="00:00", StationTime_end="23:55"))
            if b'rainhistorybody' not in response.content:
                raise ValueError(f"Missing history table for gauge {gauge} on {date}")
            with atomic(path) as tmp:
                tmp.write_bytes(gzip.compress(response.content))


def build():
    stations = gauges()
    mapping = nearest(stations)
    codes = stations.set_index("gauge_id").code
    frames = [parse_html(gzip.decompress(path.read_bytes()), gauge, codes[gauge], day.date())
              for gauge, day, path in days(mapping)]
    rain = pd.concat(frames, ignore_index=True).drop_duplicates()
    if rain.duplicated(["gauge_id", "ts"]).any():
        raise ValueError("Conflicting BMA gauge observations at the same timestamp")
    return save(stations, "rain_gauges"), save(mapping, "camera_gauge"), save(rain, "rain_5min")


if __name__ == "__main__":
    fetch()
    print("Rain gauges, camera mappings, observations:", build())

