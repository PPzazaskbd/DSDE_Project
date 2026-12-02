# Taxi Demand Generators & Commercial-Density Confounder — API Research

**Key thesis question:** *Is a near-station taxi-share difference just a "busy commercial area" effect, and which source best measures that confounder?*

**Answer:** **Overture Maps Places** (via DuckDB S3) is the single best source to measure the overall "busy commercial area" confounder across all 100 cameras (`lat 13.6983–13.8239, lon 100.3946–100.6295`, **VERIFIED** from `cctv_info.csv`). In a live 500 m test (`confidence >= 0.7`), Silom–Naradhiwas (near BTS, cam 603) has **1,173** POIs (**838** commercial, **102** hotels) vs. **249** (**145** commercial) at Bukkhalo (far, cam 26) and **232** (**149** commercial) at Rat Cha Wat (far, cam 332) — confirming commercial density is a real confounder. Because pin counts treat a corner shop and a mega-hospital equally, pair Overture with **BMA Open Data** (official bed/room/student capacity + mall hours) and **Wikidata SPARQL** (Wikipedia sitelinks as a landmark-prominence weight).

---

## Top 3 Picks

### 1. Overture Maps Places (AWS S3 GeoParquet via DuckDB)
- **Endpoint:** `s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*` (latest release via `https://stac.overturemaps.org/catalog.json`, **VERIFIED** HTTP 200)
- **Type:** Simple (direct S3 Parquet query via DuckDB `httpfs` + `spatial`; no scraping)
- **Auth / Limits:** None — public S3 bucket (`SET s3_region='us-west-2'`); no API key or rate limits (**VERIFIED**)
- **Coverage:** **VERIFIED** **229,581** POIs in camera bbox (**105,384** with `confidence >= 0.7`): `food_and_drink` (66,288), `shopping` (37,028; 1,193 malls/dept stores), `services_and_business` (35,380), `cultural_and_historic` (10,927), `lodging` (9,441), `education` (8,539; 1,628 universities), `health_care` (8,337; 2,791 hospitals), `arts_and_entertainment` (3,960; 3,133 nightlife), markets (205). Static current snapshot (`2026-10-21.0` & `2026-11-18.0` on STAC; no Aug 2026 archive).
- **Join key:** Spatial (haversine / 300 m & 500 m buffers around camera `lat, lon` in DuckDB)
- **What it does for the thesis:** Quantifies overall commercial density and 8 distinct taxi-demand POI buckets per camera so regression/stratification can separate "near BTS/MRT" from "dense commercial district."
- **Effort:** **S** (one ~20-line DuckDB SQL query runs in ~5–15 s using `bbox` predicate pushdown)
- **Risks:** Equal weight per pin (small specialty clinics appear under `hospital`); schema v2.0+ uses `taxonomy` / `basic_category` instead of legacy `categories` (**VERIFIED**); filter `confidence >= 0.7` and `operating_status = 'open'` to drop noisy/closed POIs.
- **Example response (VERIFIED):**
```json
{"id": "4fe4df48-3e4b-4bfd-99c3-68fc384f38ae", "name": "โรงแรมอินดิโก้", "basic_category": "hotel", "taxonomy.primary": "hotel", "confidence": 0.84, "lat": 13.7302, "lon": 100.5454}
```

### 2. BMA Open Data Portal (CKAN API + Direct Capacity-Weighted CSVs)
- **Endpoint:** `https://data.bangkok.go.th/api/3/action/package_search` + verified direct CSVs (HTTP 200):
  - Malls (151 rows): `https://data.bangkok.go.th/dataset/d8f814ac-cbaf-43c3-9576-f533b2554776/resource/438101c3-5535-4fe2-bc5e-83aa73703d4a/download/department_store.csv`
  - Private Hospitals (129 rows): `https://data.bangkok.go.th/dataset/406e8d14-1fca-472a-9ee4-634d9cf073ed/resource/15a3103a-d219-4872-9cb4-c95bd8fd2e10/download/priv_hos.csv`
  - Gov Hospitals (35 rows): `https://data.bangkok.go.th/dataset/9d6ad6d1-6888-4b74-b9c3-2f57fb6626d4/resource/141579ea-2112-4f36-9e67-8add2e04e94c/download/gov_hos.csv`
  - THA Hotels (71 rows): `https://data.bangkok.go.th/dataset/bac2e301-1fdf-493e-b49c-2fc201545b16/resource/d2b08c18-9071-4d5c-ae3d-bd35740a9393/download/hotel.csv`
  - Universities (62 rows): `https://data.bangkok.go.th/dataset/e68f451c-96b4-4bfe-b05f-5cc0be352f9f/resource/61a90fb2-2e85-4457-8a23-44e983bb75ad/download/university.csv`
- **Type:** Simple (HTTP GET JSON/CSV)
- **Auth / Limits:** None (**VERIFIED**); small files (15–50 KB each)
- **Coverage:** **VERIFIED** Bangkok-wide with `lat`/`lng` (or `lon`) AND physical scale fields absent from OSM/Overture: hospital `num_bed` (e.g., Phramongkutklao 1,236 beds, Rajavithi 909 beds), hotel `room` & `grade` (star rating), university `num_studen`, and mall opening hours (`time`, e.g., `09:00-21:00`). Static snapshots mostly updated 2023–2024; markets CSV (`ข้อมูลตลาดของกรุงเทพมหานคร`, 1,026 rows, updated 2026-09-14) has district/address only, **no lat/lon** (**VERIFIED**).
- **Join key:** Spatial (`lat, lon` buffer/nearest distance); mall `time` also supports temporal open-vs-closed checks (06:00–09:00 vs. 10:00–21:00).
- **What it does for the thesis:** Supplies official Bangkok-specific capacity weights (hospital beds, hotel rooms, university enrollment, mall hours) to distinguish major taxi magnets from small venues.
- **Effort:** **S** (5 tiny UTF-8 CSV downloads loaded straight into DuckDB)
- **Risks:** 2023–2024 snapshots miss newer 2025–2026 openings (e.g., One Bangkok); `hotel.csv` only covers 71 THA-registered hotels and has `-` in some `room` cells (**VERIFIED**); `lat`/`lng` vs `lat`/`lon` column names vary by file.
- **Example response (VERIFIED, `gov_hos.csv`):**
```json
{"id_hos": "11481", "name": "โรงพยาบาลพระมงกุฎเกล้า", "num_bed": 1236, "dname": "ราชเทวี", "lat": 13.76785, "lng": 100.53477}
```

### 3. Wikidata SPARQL Endpoint (`wikibase:box` Landmark Prominence)
- **Endpoint:** `https://query.wikidata.org/sparql` (HTTP GET with `Accept: application/sparql-results+json` and `SERVICE wikibase:box`)
- **Type:** Simple (single HTTP GET returning JSON)
- **Auth / Limits:** None; requires a descriptive `User-Agent` header (**VERIFIED** HTTP 200 in ~2 s with `wikibase:box`; **UNVERIFIED** public limit ~60 s query timeout)
- **Coverage:** **VERIFIED** **726** notable Bangkok landmarks inside the exact camera bbox across malls, hotels, hospitals, universities, museums, skyscrapers, markets, and tourist attractions, each with `wikibase:sitelinks` (Wikipedia language editions as an objective fame/scale weight: Bangkok National Museum = 25, Siam Paragon = 21, Vimanmek = 18, MBK = 14, Siriraj Hospital = 14, CentralWorld = 13). Current static snapshot.
- **Join key:** Spatial (WKT `Point(lon lat)` → camera 500 m / 1 km buffer sum of `sitelinks` and distance to nearest top-tier landmark)
- **What it does for the thesis:** Measures *destination prominence* (tourist/mega-mall pull) so the model separates major international magnets from ordinary high-density local streets.
- **Effort:** **S** (one SPARQL query returns all ~726 rows in one JSON payload)
- **Risks:** Unindexed `wdt:P31/wdt:P279*` queries return `502` timeout (**VERIFIED** — must use `SERVICE wikibase:box` + explicit `VALUES ?type`); favors famous/English-notable landmarks over local Thai markets or office towers.
- **Example response (VERIFIED):**
```json
{"itemLabel": "Siam Paragon", "typeLabel": "shopping center", "sitelinks": 21, "coord": "Point(100.535 13.746389)"}
```

---

## Other Candidates
- **OSM Overpass API / Geofabrik Thailand PBF (`download.geofabrik.de/asia/thailand-latest.osm.pbf`):** **VERIFIED** `overpass-api.de` returned `502` (server at capacity) and `overpass.private.coffee`/`kumi.systems` timed out; `maps.mail.ru/osm/tools/overpass/api/interpreter` returned HTTP 200 on single-tag `shop=mall` queries, while Geofabrik PBF is HTTP 200 (331.1 MB, updated 2 Dec 2026) and DuckDB-readable via `ST_ReadOSM()` as a reliable offline fallback for OSM POIs + `office` tags.
- **Longdo Map Search/POI API (`search.longdo.com/mapsearch/json/search`, `api.longdo.com/POIService/json/search`):** **VERIFIED** live endpoints requiring an API key (`Search Service API Key Error` without key) and reachable console (`map.longdo.com/console/`, HTTP 200); **UNVERIFIED** free-tier limits (60 req/min, 5k/day, 100k/mo) and instant key approval — strong Thai-language mall/office/condo/market coverage if a student registers.
- **TAT Data API (`tatdataapi.io`):** **VERIFIED** OpenAPI 3.0 spec live at `tatdataapi.io/swagger-json.json` (HTTP 200: `/api/v1/places`, `/api/v1/events`, `/api/v1/routes`), API returns HTTP 401 without `x-api-key`; **UNVERIFIED** whether free signup is instant or whether `/api/v1/events` includes Aug 2026 historical events.
- **Thailand Open Data (`data.go.th` CKAN API):** **VERIFIED** returns Bangkok hospital/attraction packages (28 hospital matches), but returned an empty response on `โรงแรม กรุงเทพ` and largely duplicates BMA Open Data for Bangkok.
- **Overture Maps Buildings (`s3://overturemaps-us-west-2/release/2026-11-18.0/theme=buildings/type=building/*`):** **UNVERIFIED** Bangkok row count (S3 scan exceeded 60 s across global shards); could provide building footprint/height density if pre-clipped, but much slower to collect than `theme=places`.
- **Wongnai (`wongnai.com/businesses?regions=9681`):** **VERIFIED** HTTP 200 SSR HTML (690 KB) with rich Bangkok dining/nightlife/mall listings and review counts, but requires Playwright/HTML scraping (satisfies the interactive-source option, with scraping/ToS fragility).

---

## Rejected
- **Legacy TAT API (`tatapi.tourismthailand.org/tatapi/v5/places/search`):** Dead/broken TLS — **VERIFIED** `SSLCertVerificationError` (hostname mismatch); replaced by `tatdataapi.io`.
- **Foursquare Open Source Places (`huggingface.co/datasets/foursquare/fsq-os-places`):** Gated & unpartitioned — **VERIFIED** 100 global parquet shards (~109 MB each, ~11 GB total; `dt=2026-08-11` and `dt=2026-11-17` listed), but downloads return HTTP `401 Unauthorized` without HF auth/terms acceptance and lack spatial partitioning (strictly worse UX than Overture S3).
- **Google Places API (`places.googleapis.com/v1/places:searchNearby`):** Paywalled — **VERIFIED** HTTP `403 PERMISSION_DENIED`; requires billing-enabled Google Cloud account.
- **TripAdvisor (`tripadvisor.com`):** Anti-bot blocked — **VERIFIED** HTTP `403` challenge response on direct fetch.

---

## Analysis Idea Enabled by Top Source
**Dashboard hypothesis:** *After stratifying cameras into equal commercial-density terciles using Overture 500 m commercial POI counts (or controlling for `log(commercial_pois_500m)` plus BMA hospital beds / hotel rooms), test whether the near-vs-far BTS/MRT taxi-share gap shrinks toward zero (pure CBD/commercial confounder) or persists within matched commercial-density strata (true transit-hub transfer effect).*
