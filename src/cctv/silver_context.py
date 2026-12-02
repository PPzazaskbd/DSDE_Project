"""Assign camera context and align rain observations to local frame timestamps."""
from datetime import datetime

import duckdb
import pandas as pd
from cctv import config
from cctv.sources import cameras, distances, save, gtfs, rain, osm, overture


def read(name, columns=None):
    return pd.read_parquet(config.SILVER/(name+".parquet"), columns=columns)


def band(dist):
    if dist <= config.NEAR_M:
        return "near"
    return "middle" if dist <= config.FAR_M else "far"


def rail_transit_context():
    rail, transit = read("rail_stops"), read("transit_stops")
    btsmrt = rail.lines.map(lambda ls:any(s.startswith(("BTS","MRT")) for s in ls))
    no_arl_gold = rail.lines.map(lambda ls:any(s not in {"Airport Rail Link","BTS Gold"} for s in ls))
    rows = []
    for c in cameras().itertuples():
        d = distances(c.lat,c.lon,rail.lat,rail.lon)
        stop = rail.loc[d.idxmin()]
        nearby = rail[d <= config.NEAR_M]
        # Include all lines at complexes accessible within the radius.
        lines = rail.loc[rail.complex_id.isin(nearby.complex_id), "lines"]
        close = transit[distances(c.lat,c.lon,transit.lat,transit.lon) <= 300]
        d1, d2 = d[btsmrt].min(), d[no_arl_gold].min()
        name = str(c.location_en).strip()
        rows.append(dict(camera_id=c.camera_id, lat=c.lat, lon=c.lon,
            name_en=None if not name or name.lower() in {"nan","connect bmacctv"} else name,
            nearest_stop_id=stop.stop_id, nearest_stop_name=stop["name"], nearest_lines=stop.lines,
            dist_rail_m=d.min(), band=band(d.min()), dist_btsmrt_m=d1, band_btsmrt=band(d1),
            dist_no_arl_gold_m=d2, band_no_arl_gold=band(d2), n_complexes_500m=nearby.complex_id.nunique(),
            n_lines_500m=len(set().union(*lines)), n_transit_stops_300m=len(close),
            n_bus_routes_300m=len(set().union(*close.bus_route_ids))))
    return pd.DataFrame(rows)


def build_camera_context():
    context = rail_transit_context()
    places = read("camera_places")
    mapping = read("camera_gauge")
    for rank in (1,2):
        gauges = mapping[mapping["rank"] == rank].drop(columns="rank").rename(columns={
            "gauge_id":f"gauge{rank}_id", "dist_m":f"gauge{rank}_dist_m"})
        context = context.merge(gauges,on="camera_id",validate="one_to_one")
    context = context.merge(places.filter(regex="^camera_id$|_500m$"),on="camera_id",validate="one_to_one")
    context = context.merge(read("camera_roads"),on="camera_id",validate="one_to_one")
    if len(context) != 100:
        raise ValueError(f"Expected 100 cameras, found {len(context)}")
    return save(context, "camera_context")


def attach_rain(frames):
    mapping = read("camera_gauge")
    observations = read("rain_5min", ["gauge_id","ts","mm_1h"])
    keys = frames[["camera_id","ts"]].reset_index(drop=True).rename_axis("frame_idx").reset_index()
    with duckdb.connect() as con:
        result = con.execute("""
            WITH paired AS (
                SELECT k.*, m.rank, m.gauge_id, m.dist_m FROM keys k JOIN mapping m USING(camera_id)
            ), aligned AS (
                SELECT p.*, r.mm_1h FROM paired p ASOF LEFT JOIN observations r
                ON p.gauge_id=r.gauge_id AND p.ts>=r.ts
                WHERE r.ts>=p.ts-INTERVAL '10 minutes' AND r.mm_1h IS NOT NULL
                QUALIFY row_number() OVER (PARTITION BY frame_idx ORDER BY rank)=1
            )
            SELECT a.gauge_id AS gauge_id_used, a.mm_1h,
                   CASE a.rank WHEN 1 THEN 'gauge1' WHEN 2 THEN 'gauge2' ELSE 'missing' END AS rain_source,
                   a.dist_m AS gauge_dist_m, a.mm_1h=0 AS is_dry
            FROM keys k LEFT JOIN aligned a USING(frame_idx) ORDER BY k.frame_idx
        """).df()
    out = frames.copy()
    for col in result.columns:
        out[col] = result[col].array
    return out


def build_frame_context():
    if (config.SILVER/"frames.parquet").exists():
        frames = read("frames", ["camera_id","ts"])
    else:
        rows = []
        for cam in cameras().camera_id:
            folder = config.DATASET/str(cam)
            if not folder.is_dir():
                raise FileNotFoundError(folder)
            for path in sorted(folder.glob("*.jpg")):
                _, day, time = path.stem.rsplit("_",2)
                rows.append((cam, datetime.strptime(day+time,"%Y%m%d%H%M%S")))
        frames = pd.DataFrame(rows,columns=["camera_id","ts"])
    frames["ts"] = frames.ts.astype("datetime64[ns]")
    return save(attach_rain(frames), "frame_context")


def run():
    for source in (gtfs,rain,overture,osm):
        source.fetch()
        source.build()
    return build_camera_context(), build_frame_context()


if __name__ == "__main__":
    print("Camera and frame context rows:", run())
