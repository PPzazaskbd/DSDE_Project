"""Namtang city rail and connecting public transport stops."""
from zipfile import ZipFile
import numpy as np
import pandas as pd
import requests
from cctv import config
from . import bounds, download, save, session

ZIP = "gtfs/namtang-gtfs.zip"
URLS = ["https://namtang-api.otp.go.th/download/namtang-gtfs.zip",
        "https://files.mobilitydatabase.org/mdb-1831/latest.zip"]
LINES = {("BTSC", s): "BTS "+s for s in ["Gold", "Silom", "Sukhumvit"]}
LINES.update({("BEM", s): "MRT "+s for s in ["Blue", "Purple"]})
LINES.update({("MRTA", s): "MRT "+s for s in ["Yellow", "Pink"]})
LINES["SRTET", "ARL"] = "Airport Rail Link"


def fetch():
    path = config.BRONZE/ZIP
    if not path.exists():
        with session() as s:
            try:
                download(s, URLS[0], path)
            except requests.RequestException:
                download(s, URLS[1], path)


def line(row):
    if (row.agency_id, row.route_short_name) == ("SRTET", "Red"):
        return next("SRT "+shade+" Red" for shade in ("Dark", "Light") if shade in row.route_long_name)
    return LINES.get((row.agency_id, row.route_short_name))


def mode(row):
    if row.agency_id == "DLT":
        if "City Mini Bus" in row.route_desc:
            return "songthaew"
        if "City Van" in row.route_desc:
            return "van"
    return {"3": "bus", "4": "boat"}.get(row.route_type, "other")


def tables():
    with ZipFile(config.BRONZE/ZIP) as z:
        def read(name, cols):
            with z.open(name+".txt") as f:
                return pd.read_csv(f, encoding="utf-8-sig", dtype=str, usecols=cols.split(), keep_default_na=False)
        routes = read("routes", "route_id route_short_name route_long_name route_desc route_type agency_id")
        trips = read("trips", "trip_id route_id")
        visits = read("stop_times", "trip_id stop_id")
        stops = read("stops", "stop_id stop_name stop_lat stop_lon").rename(columns={"stop_lat":"lat","stop_lon":"lon"})
    stops[["lat", "lon"]] = stops[["lat", "lon"]].astype(float)
    stops["name"] = [s.partition(";")[2].strip() or s.partition(";")[0].strip() for s in stops.stop_name]
    routes["line"] = [line(r) for r in routes.itertuples()]
    routes["mode"] = [mode(r) for r in routes.itertuples()]
    links = visits.merge(trips).drop(columns="trip_id").drop_duplicates().merge(routes)
    def unique(s):
        return sorted(set(s))
    rail = links.dropna(subset="line").groupby("stop_id").line.agg(unique).rename("lines")
    cols = ["stop_id", "name", "lat", "lon"]
    rail = stops[cols].merge(rail, on="stop_id")
    west, south, east, north = bounds(2000)
    subset = stops[stops.lon.between(west,east) & stops.lat.between(south,north)
                   & ~stops.stop_id.isin(rail.stop_id)]
    groups = links[links.line.isna()].groupby("stop_id")
    transit = subset[cols].merge(groups.agg(modes=("mode",unique), n_routes=("route_id","nunique")), on="stop_id", how="left")
    transit["n_routes"] = transit.n_routes.fillna(0).astype(int)
    transit["modes"] = [value if isinstance(value,list) else [] for value in transit.modes]
    buses = links[links["mode"].eq("bus")].groupby("stop_id").route_id.agg(unique)
    transit["bus_route_ids"] = [buses.get(k, []) for k in transit.stop_id]
    return rail, transit


def frequency():
    """Mean scheduled trains calling per clock hour, both directions, during the study."""
    with ZipFile(config.BRONZE/ZIP) as z:
        def read(name, cols=None):
            with z.open(name+".txt") as f:
                return pd.read_csv(f, encoding="utf-8-sig", usecols=cols, dtype={"stop_id":str})
        routes = read("routes")
        routes["line"] = [line(r) for r in routes.itertuples()]
        trips = read("trips", ["trip_id","route_id","service_id"]).merge(routes.dropna(subset="line"))
        visits = read("stop_times", ["trip_id","stop_id","stop_sequence","arrival_time","departure_time"]).merge(trips)
        headways = read("frequencies").merge(trips)
        calendar = read("calendar").set_index("service_id")
        exceptions = read("calendar_dates")
    visits = visits.sort_values(["trip_id","stop_sequence"])
    first = pd.to_timedelta(visits.groupby("trip_id").departure_time.first())
    visits["offset"] = (pd.to_timedelta(visits.arrival_time)-visits.trip_id.map(first)).dt.total_seconds().astype(int)
    starts = pd.to_timedelta(headways.start_time).dt.total_seconds().astype(int)
    ends = pd.to_timedelta(headways.end_time).dt.total_seconds().astype(int)
    headways["start"] = [range(s,e,h) for s,e,h in zip(starts,ends,headways.headway_secs)]
    calls = visits[["trip_id","stop_id","offset","line","service_id"]].merge(
        headways[["trip_id","start"]].explode("start"),on="trip_id").dropna(subset="start")
    calls["clock"] = pd.to_timedelta(calls.start.astype(int)+calls.offset, unit="s")
    start, end = pd.Timestamp(config.STUDY_START), pd.Timestamp(config.STUDY_END)
    observed = []
    for day in pd.date_range(start-pd.Timedelta(days=1),end):
        ymd = int(day.strftime("%Y%m%d"))
        active = set(calendar.index[(calendar[day.day_name().lower()] == 1)
                                    & (calendar.start_date <= ymd) & (calendar.end_date >= ymd)])
        edits = exceptions[exceptions.date == ymd]
        active.update(edits.loc[edits.exception_type == 1,"service_id"])
        active.difference_update(edits.loc[edits.exception_type == 2,"service_id"])
        valid = calls[calls.service_id.isin(active)].copy()
        at = day + valid.clock
        valid["hour"] = at.dt.hour
        valid["day_type"] = np.where(at.dt.weekday < 5, "weekday","weekend")
        observed.append(valid[(at >= start) & (at < end + pd.Timedelta(days=1))])
    keys = ["stop_id","line","day_type","hour"]
    total = pd.concat(observed).groupby(keys).size().rename("n")
    grid = visits[["stop_id","line"]].drop_duplicates().merge(pd.DataFrame(
        [(d,h) for d in ("weekday","weekend") for h in range(24)], columns=keys[2:]), how="cross")
    result = grid.merge(total,on=keys,how="left")
    day_counts = pd.Series(np.where(pd.date_range(start,end).weekday < 5,"weekday","weekend")).value_counts()
    result["trains_per_hour"] = result.pop("n").fillna(0)/result.day_type.map(day_counts)
    return result


def build():
    rail, transit = tables()
    pairs = pd.read_csv(config.REFERENCE/"interchanges.csv", dtype=str)
    ids = pairs.assign(stop_id=pairs.stop_ids.str.split("|", regex=False)).explode("stop_id")
    if ids.stop_id.duplicated().any() or not ids.stop_id.isin(rail.stop_id).all():
        raise ValueError("Interchanges contain duplicate or unknown stop IDs")
    rail["complex_id"] = rail.stop_id.map(ids.set_index("stop_id").complex_id).fillna(rail.stop_id)
    return save(rail,"rail_stops"), save(transit,"transit_stops"), save(frequency(),"rail_frequency")


if __name__ == "__main__":
    fetch()
    print("Rail stops, connecting stops, frequency rows:", build())
