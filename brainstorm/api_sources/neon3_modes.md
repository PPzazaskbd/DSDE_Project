# Competing & Feeder Modes — Extra Data Sources Brainstorm

Angle: Do competing and feeder modes (buses, songthaews/vans, motorcycle-taxi *win* stands, boat piers, ride-hailing, taxi ranks) around Bangkok's 100 CCTV cameras (`lat 13.698–13.824, lon 100.395–100.630`) explain where taxis cluster near vs. far from BTS/MRT stations?

---

## Top 3 Picks

### 1. OTP NAMTANG Thailand GTFS Schedule (Direct & Mobility Database Mirror)
- **URL / Endpoint**: `https://namtang-api.otp.go.th/download/namtang-gtfs.zip` (daily mirror: `https://files.mobilitydatabase.org/mdb-1831/latest.zip`) — **VERIFIED** HTTP 200 (41.3 MB ZIP, valid SSL, `Last-Modified: 2026-12-01`).
- **Type**: Simple (single HTTP GET ZIP of standard GTFS CSVs).
- **Auth**: None (public, no API key, no rate limit) — **VERIFIED**.
- **Coverage**: **VERIFIED** `feed_start_date=20260101` to `20261231` (`calendar.txt` spans `20230101–20261231`; `calendar_dates.txt` has holiday exceptions only on `20260812`, none during 25–31 Aug 2026). Inside the CCTV bbox (`13.68–13.84, 100.38–100.65`): **4,346 stops** and **1,416 routes** covering **BMTA** (208 bus routes), **Thai Smile Bus / TSB** (136 bus routes), **DLT** (433 routes: city vans `รถตู้`, soi mini-buses/songthaews `รถโดยสารในซอย`, provincial buses), **BMA** (7 BRT/feeder routes), and **30 ferry/boat routes** (Chao Phraya Express `ST` + cross-river ferries, `TSB (BOAT)`, Khlong Saen Saep `FT`, Khlong Phasi Charoen `BTK`). **100% of BMTA, TSB, BMA, Ferry, and 431/433 DLT routes have `frequencies.txt`** time-of-day headways.
- **Join key**: **Both** — spatial buffer around each camera & nearest rail station (stop/route counts) + temporal hour-of-day & weekday/weekend scheduled vehicles/hour (06:00–21:00, Tue 25–Mon 31 Aug 2026).
- **What it does for the thesis**: Quantifies formal bus, van, songthaew, and boat supply by location and hour to test whether near-station taxi share reflects a last-mile transit gap or simply rises at multi-modal hubs.
- **Collection effort**: **S** (1 ZIP download; load CSVs straight into DuckDB).
- **Risks**: Headways are scheduled, not GPS-realized; feed is a Dec 2026 snapshot rather than an Aug 2026 archive (minor route edits possible); `shapes.txt` is 153 MB uncompressed (skip if using `stops.txt` + `stop_times.txt`).
- **Tiny response example** (`routes.txt` & `frequencies.txt`, **VERIFIED**):
  ```csv
  route_id,agency_id,route_short_name,route_long_name,route_desc,route_type
  ...,DLT,1038,"พหลโยธิน - ซอยเสนานิคม 2;Phahon Yothin - Soi Sena Nikhom 2","รถโดยสารในซอย;City Mini Bus",3
  trip_id,start_time,end_time,headway_secs
  5,07:00:00,09:00:00,207
  ```

### 2. BMA GIS 50-District Motorcycle-Taxi ("Win") Stands FeatureServer
- **URL / Endpoint**: `https://bmagis.bangkok.go.th/arcgis/rest/services/Hosted/%E0%B8%95%E0%B8%B3%E0%B9%81%E0%B8%AB%E0%B8%99%E0%B9%88%E0%B8%87%E0%B8%A7%E0%B8%B4%E0%B8%99%E0%B8%A3%E0%B8%96%E0%B8%88%E0%B8%B1%E0%B8%81%E0%B8%A3%E0%B8%A2%E0%B8%B2%E0%B8%99%E0%B8%A2%E0%B8%99%E0%B8%95%E0%B9%8C_(%E0%B8%A3%E0%B8%A7%E0%B8%A1_50_%E0%B9%80%E0%B8%82%E0%B8%95)/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson` — **VERIFIED** HTTP 200 (valid SSL; discovered via BMA WebMap `9f6dcda9578b4e91bd59d5c1f73b316e`).
- **Type**: Simple (ArcGIS REST GET; `maxRecordCount=2000`, so 3 paginated requests using `resultOffset=0,2000,4000` fetch the full city).
- **Auth**: None (public, no token) — **VERIFIED**.
- **Coverage**: **VERIFIED** **5,341** registered *win* stands across **all 50 Bangkok districts**, totaling **86,438** registered riders (`num_vin`), with **3,416** stands inside the CCTV bbox. Static snapshot (`last_edited_date` = 20 Sep 2023). (By contrast, OSM maps only 1 `amenity=motorcycle_taxi` in the same bbox.)
- **Join key**: **Spatial** (stand count and summed rider capacity `num_vin` within 250 m / 500 m of each camera and nearest BTS/MRT station).
- **What it does for the thesis**: Measures Bangkok's dominant informal last-mile feeder/substitute to taxis so we can test whether dense *win* capacity near stations absorbs short trips and lowers car-taxi share, or co-clusters with taxi demand.
- **Collection effort**: **S** (3 JSON/GeoJSON GET requests).
- **Risks**: Static Sep 2023 BMA census (misses unregistered/app motorbike riders and post-2023 shifts; no time-of-day availability); Thai service name must stay URL-encoded.
- **Tiny response example** (`f=json`, **VERIFIED**):
  ```json
  {"attributes":{"objectid":2,"names_vin":"หัวมุมถนนเจริญรัถ - ตากสิน","num_vin":18,"type_place":"อยู่บนทางเท้า","lat":13.725251,"long_":100.495347,"district":"คลองสาน"},"geometry":{"x":100.495347,"y":13.725251}}
  ```

### 3. BMA Open Data — Official Boat Piers & Bus Shelters (CKAN API + CSVs)
- **URL / Endpoint**: CKAN metadata at `https://data.bangkok.go.th/api/3/action/package_show?id=<pkg>` for `terminal` (Chao Phraya piers CSV), `sansab_pier` (Saen Saep piers CSV), and `shelter_bma` (BMA bus shelters CSV, e.g. `.../r002__107_bus_shelter_20251117_14.23_1.csv`) — **VERIFIED** HTTP 200 on all 3 CSVs.
- **Type**: Simple (HTTP GET CKAN API / direct CSV downloads).
- **Auth**: None (public) — **VERIFIED**.
- **Coverage**: **VERIFIED** static inventories: **26** Chao Phraya express piers (with boat flag tiers `ธงแดง/เขียวเหลือง/เหลือง/ส้ม`, updated Jun 2024), **40** Khlong Saen Saep piers (with line IDs, updated Jun 2024), and **2,328** BMA bus shelters (`Type`, `Status`, `District`, `[lat,lon]`, updated Feb 2026).
- **Join key**: **Spatial** (distance to nearest express-boat pier and count of sheltered bus hubs vs. bare GTFS stops within 300 m / 500 m of each camera).
- **What it does for the thesis**: Separates major sheltered bus stops and express-flag river/canal piers from minor stops, controlling for non-rail water/bus interchange hubs that also attract taxis far from BTS/MRT.
- **Collection effort**: **S** (3 small CSV downloads).
- **Risks**: Static snapshots (`terminal` and `sansab_pier` last updated Jun 2024; `shelter_bma` covers BMA-managed shelters only, not all private/pole-only stops); `coordinates` in `shelter_bma` is a stringified `[lat,lon]` pair needing parsing.
- **Tiny response example** (`terminal.csv`, **VERIFIED**):
  ```csv
  id_termina,name,typeboat,dcode,dname,lat,lng
  CEN,ท่าเรือสาทร (สะพานตากสิน),เรือด่วน ธงแดง ธงเขียวเหลือง ธงเหลือง และธงส้ม,1028,สาทร,13.71862319,100.5127792
  ```

---

## Other Candidates
- **BMA CPUD ArcGIS REST — Official Bus Stops & Piers** (`cpudgiportal.bangkok.go.th/.../TRANSPORTATION/MapServer/0`, 5,029 bus stops / 2,813 in bbox, and `GI_Platform/.../MapServer/39`, 130 piers / 111 in bbox + `MapServer/40`, 56 canal piers): **VERIFIED** HTTP 200, no auth, static; good cross-check for GTFS stops, though 38/130 piers have blank `TYPE`.
- **OpenStreetMap Overpass API (`amenity=taxi`, `amenity=ferry_terminal`, `highway=bus_stop`)**: **VERIFIED** via mirror `maps.mail.ru/osm/tools/overpass/api/interpreter` (106 `amenity=taxi`, 147 `ferry_terminal`, 2,297 `bus_stop`, 1 `motorcycle_taxi`, 0 `route=share_taxi` in bbox); only free source for formal car-taxi ranks, but `amenity=taxi` mixes in *win* stands (`motorcycle=yes`), tuk-tuks, and depots, and `overpass-api.de` returned HTTP 502 during testing.
- **Transitous REST API (`https://api.transitous.org/api/v1/map/stops` & `/stoptimes`)**: **VERIFIED** HTTP 200, no auth, ingests `namtang-gtfs.zip` (`stopId: th-th-namtang_*`), but `/stoptimes` for `2026-08-26` returned Oct/Nov dates (rolling window only — no Aug 2026 history; direct GTFS ZIP is strictly better).
- **BMA Open Data Category-4 Feeder Bus Registry (`data.bangkok.go.th`, `route4` -> `g4.csv`)**: **VERIFIED** HTTP 200 (1.03M vehicle-plate rows, static May 2025), lists songthaew/soi feeder route names & fleet sizes, but lacks stop coordinates (already geocoded inside OTP GTFS `DLT` routes).
- **Thailand `data.go.th` OTP Taxi GPS Analyses (`otp_69_04`, `otp_69_05`)**: **UNVERIFIED** contents (metadata **VERIFIED** via CKAN search); lists top-20 taxi pickup/dropoff areas from OTP GPS study, potentially useful external validation rather than a competing-mode predictor.

---

## Rejected
- **Grab / Bolt / LINE MAN live fares & supply** (`grab.com/th/en/fare-check/`, `bolt.eu/en-th/cities/bangkok/`, `lineman.line.me/service/taxi/`): **VERIFIED** unusable — Grab/Bolt web pages only show generic marketing/static base-fare text (live pricing requires authenticated mobile app, no historical Aug 2026 surge/supply), and LINE MAN returned HTTP 403 JS anti-bot challenge.
- **BMTA (`bmta.co.th/th/bus-lines`) & Thai Smile Bus (`thaismilebus.com/bus-route/`) websites**: **VERIFIED** redundant/fragile — BMTA is a JS-rendered site, TSB `/bus-route/` returned HTTP 404 (homepage redirects to `thaismilegroup.com`), and all 208 BMTA + 136 TSB routes in our bbox are already cleanly structured with headways in OTP GTFS.
- **BMA GIS `DISTRICT66/MapServer/53` (`data.go.th` `motorcycle-taxis` link)**: **VERIFIED** broken/auth-walled — returns ArcGIS error 500 `Error generating token` (superseded by Pick #2's open `Hosted` FeatureServer).
- **`data.go.th` `pubmotorcycle` (DLT win counts)**: **VERIFIED** outdated & non-spatial — district-level PDF/XLS aggregates from 2015–2019 only (2558–2562 BE).
- **`khlongsaensaep.com`**: **VERIFIED** dead/hijacked — serves an unrelated Indonesian (`lang="id"`) page; use OTP GTFS (`FT`) or BMA `sansab_pier.csv` instead.

---

## One Analysis Idea
**Hypothesis for dashboard**: *Near-station CCTV locations (0–500 m from BTS/MRT) have significantly higher taxi share when surrounding scheduled bus/songthaew frequency (OTP GTFS) and registered motorcycle-taxi rider capacity (BMA Win GIS) are low, indicating that station-area taxi clustering is driven by last-mile feeder gaps rather than station proximity alone.*
