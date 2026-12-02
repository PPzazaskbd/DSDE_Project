"""Places in the padded camera bounding box, release 2026-11-18.0."""
import json
import duckdb
import pandas as pd
from cctv import config
from . import atomic, bounds, cameras, distances, download, save, session

BRONZE = "overture/places_bbox.parquet"
GROUPS = {
    "hotel": "hotel motel resort hostel guest_house bed_and_breakfast lodging apartment_hotel",
    "mall_retail": "shopping_center shopping_mall retail shopping flea_market auto_dealer motorcycle_dealer bookstore department_store convenience_store supermarket grocery_store clothing_store electronics_store jewelry_store furniture_store shoe_store cosmetics_store market mobile_phone_store",
    "food_drink": "restaurant cafe coffee_shop bakery dessert_shop food_stand thai_restaurant chinese_restaurant japanese_restaurant korean_restaurant asian_restaurant seafood_restaurant fast_food_restaurant bubble_tea_shop ice_cream_shop food_and_drink steakhouse tea_room food_truck_stand delicatessen food_court",
    "nightlife": "bar pub nightclub dance_club karaoke cocktail_bar beer_bar lounge",
    "office_business": "office corporate_office business_service professional_services bank insurance_agency real_estate_agency advertising_agency lawyer accountant company government_office corporate_or_business_office bank_or_credit_union professional_service real_estate_service financial_service engineering_service money_transfer_service information_technology_company software_development home_developer",
    "hospital_health": "hospital medical_center clinic medical_clinic dental_clinic dentist doctor health_care physiotherapist doctors_office pharmacy plastic_and_reconstructive_surgery",
    "education": "school university college preschool kindergarten tutoring_center language_school college_university education campus_building tutoring_service",
    "tourism_culture": "museum art_gallery tourist_attraction temple buddhist_temple historic_site monument performing_arts theater arts_and_entertainment buddhist_place_of_worship christian_place_of_worship music_venue tour_operator",
    "transport": "bus_station train_station subway_station ferry_terminal taxi_service bus_stop public_transportation_station parking airport travel_and_transportation freight_and_cargo_service travel_service gas_station",
}
CATEGORY_GROUP = {c:g for g, categories in GROUPS.items() for c in categories.split()}


def shards(extent):
    """Prune the release's STAC partitions before DuckDB reads row-group metadata."""
    root = config.BRONZE/"overture"
    catalog_url = "https://stac.overturemaps.org/2026-11-18.0/places/place/collection.json"
    def cached(s, url, name):
        p = root/name
        if not p.exists():
            download(s,url,p)
        return json.loads(p.read_bytes())
    west,south,east,north = extent
    with session() as s:
        catalog = cached(s,catalog_url,"collection.json")
        items = [link["href"] for link in catalog["links"] if link["rel"] == "item"]
        boxes = catalog["extent"]["spatial"]["bbox"][1:]
        urls = []
        for i,(url,box) in enumerate(zip(items,boxes,strict=True)):
            if box[0] <= east and box[2] >= west and box[1] <= north and box[3] >= south:
                item = cached(s,url,f"item_{i}.json")
                if item["bbox"] != box:
                    raise ValueError("STAC item extent disagrees with release collection")
                urls.append(item["assets"]["aws"]["href"])
    return urls


def fetch():
    path = config.BRONZE/BRONZE
    if path.exists():
        return
    west,south,east,north = bounds(1000)
    with duckdb.connect() as con, atomic(path) as tmp:
        con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial")
        con.execute("SET s3_region='us-west-2'")
        con.execute("""COPY (SELECT id, names.primary AS name, coalesce(taxonomy.primary,basic_category) AS category,
                    taxonomy.alternates AS alternate, confidence,
                    ST_X(geometry) AS lon, ST_Y(geometry) AS lat
                    FROM read_parquet($1, hive_partitioning=true)
                    WHERE bbox.xmin >= $2 AND bbox.ymin >= $3 AND bbox.xmax <= $4 AND bbox.ymax <= $5)
                    TO $6 (FORMAT PARQUET)""", [shards((west,south,east,north)),west,south,east,north,str(tmp)])


def group(category):
    if isinstance(category, str):
        if category.endswith("_restaurant"):
            return "food_drink"
        if category.endswith("_store"):
            return "mall_retail"
        if category.endswith("_school"):
            return "education"
    return CATEGORY_GROUP.get(category, "other")


def build():
    places = pd.read_parquet(config.BRONZE/BRONZE).query("confidence >= 0.5").drop(columns="alternate")
    places["group"] = places.category.map(group)
    high = places[places.confidence >= 0.7]
    rows = []
    for c in cameras().itertuples():
        d = distances(c.lat,c.lon,high.lat,high.lon)
        row = {"camera_id": c.camera_id}
        for radius in [250,500]:
            counts = high.loc[d <= radius, "group"].value_counts()
            row.update({f"n_{g}_{radius}m": int(counts.get(g,0)) for g in [*GROUPS,"other"]})
        rows.append(row)
    return save(places,"places"), save(pd.DataFrame(rows),"camera_places")


if __name__ == "__main__":
    fetch()
    print("Places and camera counts:", build())
