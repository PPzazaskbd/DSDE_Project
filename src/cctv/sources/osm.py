"""Nearest OSM road polylines and uncertainty at intersections."""
from xml.etree import ElementTree as ET
import duckdb
import numpy as np
import pandas as pd
import requests
from cctv import config
from . import RADIUS, atomic, cameras, download, request, save, session

URL = "https://api.openstreetmap.org/api/0.6/map"
PBF = "osm/thailand-latest.osm.pbf"
# carriageways only: an allowlist, so bus stops, pedestrian streets and busways can never be "the road"
ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link",
         "secondary_link", "tertiary_link", "residential", "unclassified", "living_street"}
FIELDS = {"road_name":"name","road_name_en":"name:en","highway":"highway","lanes":"lanes",
          "oneway":"oneway","maxspeed":"maxspeed"}


def path(cam):
    return config.BRONZE/f"osm/camera_{cam.camera_id}.osm.xml"


def fetch():
    with session() as s:
        for c in cameras().itertuples():
            if path(c).exists():
                continue
            if (config.BRONZE/PBF).exists():
                break
            bbox = f"{c.lon-.0008},{c.lat-.0008},{c.lon+.0008},{c.lat+.0008}"
            try:
                resp = request(s,"GET",URL,params={"bbox":bbox})
            except requests.RequestException:
                download(s,"https://download.geofabrik.de/asia/thailand-latest.osm.pbf", config.BRONZE/PBF)
                break
            ET.fromstring(resp.content)
            with atomic(path(c)) as tmp:
                tmp.write_bytes(resp.content)


def xml_ways(cam):
    root = ET.parse(path(cam))
    nodes = {n.get("id"):(float(n.get("lon")),float(n.get("lat"))) for n in root.findall("node")}
    for way in root.findall("way"):
        tags = {t.get("k"):t.get("v") for t in way.findall("tag")}
        yield int(way.get("id")), tags, [nodes[n.get("ref")] for n in way.findall("nd")]


def pbf_ways(con, cam):
    return con.execute("""
        SELECT w.id, any_value(w.tags), list([n.lon,n.lat] ORDER BY r.ord)
        FROM camera_ways c JOIN ways w ON w.id=c.way_id
        CROSS JOIN unnest(w.refs) WITH ORDINALITY r(ref,ord)
        JOIN nodes n ON n.id=r.ref WHERE c.camera_id=? GROUP BY w.id
        """, [cam.camera_id]).fetchall()


def distance(cam, coords):
    xy = np.radians(np.asarray(coords)-[cam.lon,cam.lat]) * RADIUS * [np.cos(np.radians(cam.lat)),1]
    start, delta = xy[:-1], np.diff(xy, axis=0)
    lengths = (delta * delta).sum(axis=1)
    t = np.divide(-(start * delta).sum(axis=1), lengths, out=np.zeros_like(lengths), where=lengths>0)
    return np.linalg.norm(start + delta*np.clip(t,0,1)[:,None], axis=1).min()


def nearest(cam, ways):
    candidates = []
    for way_id, tags, coords in ways:
        highway = tags.get("highway")
        if highway in ROADS and len(coords)>=2:
            candidates.append((distance(cam,coords),way_id,tags))
    candidates.sort(key=lambda item:item[:2])
    dist, way_id, tags = candidates[0] if candidates else (None,None,{})
    name = tags.get("name") or tags.get("name:en")
    second = next(((d,t) for d,_,t in candidates[1:]
                   if (t.get("name") or t.get("name:en")) != name), (None,{}))
    d2,t2 = second
    rank = {"motorway":1,"trunk":1,"primary":2,"secondary":3,"tertiary":4}
    return dict(camera_id=cam.camera_id, way_id=way_id, **{k:tags.get(v) for k,v in FIELDS.items()},
                dist_m=dist, second_highway=t2.get("highway"), second_dist_m=d2,
                ambiguous=d2 is not None and d2-dist <= 15,
                road_rank=rank.get(tags["highway"].removesuffix("_link"),5) if tags else None)


def build():
    rows = []
    with duckdb.connect() as con:
        cams = list(cameras().itertuples())
        if any(not path(c).exists() for c in cams):
            con.execute("INSTALL spatial; LOAD spatial")
            con.execute("CREATE TEMP TABLE nodes AS SELECT id,lon,lat FROM ST_ReadOSM(?) WHERE kind='node'",[str(config.BRONZE/PBF)])
            con.execute("CREATE TEMP TABLE ways AS SELECT id,tags,refs FROM ST_ReadOSM(?) WHERE kind='way' AND tags['highway'] IS NOT NULL",[str(config.BRONZE/PBF)])
            cam_bounds = cameras()[["camera_id","lon","lat"]]
            con.execute("""CREATE TEMP TABLE nearby_nodes AS
                SELECT c.camera_id,n.id FROM nodes n JOIN cam_bounds c
                ON n.lon BETWEEN c.lon-.0008 AND c.lon+.0008
                AND n.lat BETWEEN c.lat-.0008 AND c.lat+.0008""")
            con.execute("""CREATE TEMP TABLE camera_ways AS
                SELECT DISTINCT n.camera_id,w.id AS way_id
                FROM (SELECT id,unnest(refs) AS node_id FROM ways) w
                JOIN nearby_nodes n ON n.id=w.node_id""")
        for c in cams:
            rows.append(nearest(c, xml_ways(c) if path(c).exists() else pbf_ways(con,c)))
    roads = pd.DataFrame(rows).astype({"way_id":"Int64","road_rank":"Int64"})
    return save(roads,"camera_roads")


if __name__ == "__main__":
    fetch()
    print("Camera road rows:", build())
