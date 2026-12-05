
import json
import time
from urllib.request import Request, urlopen
from urllib.parse import urlencode

API = "https://ovp.dresel.systems/api-as/interpreter"

# Relation IDs found from OpenStreetMap
RAIL_LINES = {
    "BTS Sukhumvit": {
        "ids": [444651, 7989376],
        "color": [54, 168, 83, 230],
    },
    "BTS Silom": {
        "ids": [2067854, 7989385],
        "color": [0, 112, 74, 230],
    },
    "BTS Gold": {
        "ids": [11681439, 11681440],
        "color": [198, 155, 53, 230],
    },
    "MRT Blue": {
        "ids": [444659, 7725025],
        "color": [23, 105, 170, 230],
    },
    "MRT Purple": {
        "ids": [6988563, 7725057],
        "color": [128, 80, 165, 230],
    },
    "MRT Yellow": {
        "ids": [15806897, 15806898],
        "color": [213, 173, 34, 230],
    },
    "MRT Pink": {
        "ids": [16740886, 16740887, 19149752, 19150155],
        "color": [215, 106, 156, 230],
    },
    "Airport Rail Link": {
        "ids": [2148241, 9921500],
        "color": [169, 67, 67, 230],
    },
    "SRT Dark Red": {
        "ids": [13058384, 13058390],
        "color": [157, 48, 48, 230],
    },
    "SRT Light Red": {
        "ids": [13178788, 14071495],
        "color": [220, 119, 119, 230],
    },
}


all_ids = sorted({
    relation_id
    for line in RAIL_LINES.values()
    for relation_id in line["ids"]
})

query = (
    "[out:json][timeout:120];"
    f"relation(id:{','.join(map(str, all_ids))});"
    "out geom;"
)

request = Request(
    API,
    data=urlencode({"data": query}).encode(),
    headers={"User-Agent": "BangkokTaxiRailDashboard/1.0"},
)

print("Downloading rail relations...")

with urlopen(request, timeout=180) as response:
    osm_data = json.loads(response.read().decode("utf-8"))

relations = {
    element["id"]: element
    for element in osm_data.get("elements", [])
    if element["type"] == "relation"
}

features = []
seen_ways = set()

for line_name, config in RAIL_LINES.items():
    line_count = 0

    for relation_id in config["ids"]:
        relation = relations.get(relation_id)

        if relation is None:
            print(f"Missing relation: {relation_id} ({line_name})")
            continue

        for member in relation.get("members", []):
            if member.get("type") != "way":
                continue

            geometry = member.get("geometry", [])

            if len(geometry) < 2:
                continue

            way_id = member["ref"]
            key = (line_name, way_id)

            if key in seen_ways:
                continue

            seen_ways.add(key)

            coordinates = [
                [point["lon"], point["lat"]]
                for point in geometry
            ]

            features.append({
                "type": "Feature",
                "properties": {
                    "line_name": line_name,
                    "color": config["color"],
                    "relation_id": relation_id,
                    "way_id": way_id,
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": coordinates,
                },
            })

            line_count += 1

    print(f"{line_name}: {line_count} segments")

geojson = {
    "type": "FeatureCollection",
    "features": features,
}

output_file = "dashboard/data/rail_lines.geojson"

with open(output_file, "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False)

print("\nSaved:", output_file)
print("Total rail segments:", len(features))
print("Total rail lines:", len(RAIL_LINES))
