# Rail Supply Side — Bangkok Urban Rail Data Sources

**Verified line opening status as of Aug 2026 (VERIFIED via DRT `drt2565_02-1.csv`, MRTA `openingstation.xlsx`, & OTP GTFS):**
- **Open (10 lines, 195 DRT `Status=1` stations):** BTS Sukhumvit (47), BTS Silom (14), BTS Gold (3), MRT Blue (38), MRT Purple (16), MRT Yellow (23), MRT Pink (32, incl. Muang Thong Thani spur `MT01`/`MT02` opened Jun 2025), ARL (8), SRT Dark Red (10), SRT Light Red (4).
- **Not yet open (must exclude!):** MRT Orange East (trial Dec 2027 / open Jan 2028) & West (2030), MRT Purple South (~2028–29). **Trap (VERIFIED):** 2 of our 100 cameras sit <=500 m from OSM `railway=construction` nodes; naive station scrapes will misclassify them as "near".

**Best "rail access" measure beyond plain distance:**
Replace raw centroid haversine with **exit-adjusted hourly rail supply** (`SUM(trains_per_hour)` over all open rail lines within 500 m of the camera's nearest **station entrance/exit**, weighted by line daily ridership or station ridership share). On our 100 BMA cameras (**VERIFIED**), switching from station centroid to OSM `subway_entrance` shifts distances by up to **152 m** and **flips 6/100 cameras across the 500 m Near/Middle threshold**; adding GTFS hourly headways separates high-frequency interchanges (e.g., Asok/Sukhumvit: 2 lines, ~36+ trains/hr peak) from single-line monorail/feeder stops (Yellow/Pink: 6 trains/hr; SRT Light Red: 2 trains/hr) and tracks peak vs off-peak & weekday vs weekend supply across 25–31 Aug 2026.

---

## Top 3 Picks

### 1. OTP Namtang Official Bangkok GTFS (`namtang-gtfs.zip`)
- **URL / Endpoint:** `https://namtang-api.otp.go.th/download/namtang-gtfs.zip` (mirror: Mobility Database `mdb-1831`, `https://storage.googleapis.com/storage/v1/b/mdb-latest/o/th-krung-thep-maha-nakhon-office-of-transport-and-traffic-policy-and-planning-gtfs-1831.zip?alt=media`) — **VERIFIED** (`200 OK`, 41.3 MB, `Last-Modified: 01 Dec 2026`).
- **Collection type:** Simple (single HTTP GET ZIP -> parse CSVs into DuckDB).
- **Auth / Rate limit:** None / single download (**VERIFIED**).
- **Coverage:** **VERIFIED** — `feed_start_date=20260101`, `feed_end_date=20261231` (`feed_version=20261201`), explicitly covers **25–31 Aug 2026**; all **10 operational urban rail lines** (191 rail stops, 257 rail trips, **1,825 rail rows in `frequencies.txt`** with weekday vs weekend time-of-day headways, plus fares & shapes). On our 100 cameras: 36 Near (<=500 m: 13 Blue, 8 Sukhumvit, 7 Silom, 5 Yellow, 2 Gold, 1 ARL), 24 Middle, 40 Far.
- **Join key:** **Both** — spatial (camera lat/lon to rail stops + interchange/terminal flags derived from multi-route clusters & `stop_sequence` endpoints) and temporal (hour + weekday/weekend to `frequencies.txt` headway).
- **Thesis value:** Turns static distance into time-varying rail supply (`trains/hour` + interchange count) so we can test whether taxi share tracks actual rail service frequency rather than mere proximity.
- **Difficulty:** **S** (1 ZIP download, standard GTFS tables).
- **Risks:** Pink Line spur `MT01`/`MT02` missing from GTFS stop count (191 vs DRT 195 — none of our 100 cameras are near Muang Thong Thani, **VERIFIED**); interchanges across different agencies (e.g., Asok/Sukhumvit) have separate `stop_id`s so cluster stops within ~250 m to flag interchanges.
- **Example response (`frequencies.txt` & `routes.txt` — VERIFIED):**
  ```csv
  route_id,agency_id,route_short_name,route_type
  1,BTSC,Sukhumvit,0
  3,BEM,Blue,1
  trip_id,start_time,end_time,headway_secs
  5,07:00:00,09:00:00,207
  257,05:30:00,07:00:00,300
  ```

### 2. DRT Open Data Catalog — Daily Rail Ridership & Station Status (`drt.gdcatalog.go.th`)
- **URL / Endpoint:** CKAN API `https://drt.gdcatalog.go.th/api/3/action/package_show?id=drt2565_03` -> direct CSV `https://drt.gdcatalog.go.th/dataset/6b47ab28-60ac-400f-a977-7baabe888303/resource/8a8d53fc-0c9c-4301-a354-8529bf487ceb/download/daily_passenger.csv` (ridership) and `drt2565_02` -> `https://drt.gdcatalog.go.th/dataset/0462230b-f87e-4335-a870-08b3d7559f9a/resource/1f03a45d-e3b5-4e37-95e6-092dcc75f6ba/download/drt2565_02-1.csv` (official station open/planned status) — **VERIFIED** (`200 OK`).
- **Collection type:** Simple (HTTP GET CSV / CKAN JSON).
- **Auth / Rate limit:** None (**VERIFIED**; Thai gov portal occasionally takes 5–20 s, retry once on timeout).
- **Coverage:** **VERIFIED** — `daily_passenger.csv` runs `1/10/2022` through `30/11/2026` (13,037 rows), with **all 63 rows for Tue 25 – Mon 31 Aug 2026** (7 days x 9 systems: BTS Green, BTS Gold, MRT Blue, Purple, Yellow, Pink, ARL, Red Line, SRT). `drt2565_02-1.csv` (updated Sep 2026) flags 195 `Status=1` open vs 167 `Status=0` planned/construction stations.
- **Join key:** **Both** — temporal (`Date` 25–31 Aug 2026) + line/system of camera's nearest station.
- **Thesis value:** Tests whether day-to-day rail ridership swings across Tue 25 – Mon 31 Aug 2026 (weekday vs Sat/Sun drop) co-move with taxi share near each rail line (complement vs substitute).
- **Difficulty:** **S** (two direct CSV downloads; strip commas in `Number_Passenger`, parse `d/m/YYYY`).
- **Risks:** Daily ridership is line-level (not station-level — pair with MRTA `otd-0017` below for station weights); **VERIFIED trap:** 55 of 195 open stations in `drt2565_02-1.csv` (all 32 Pink + 23 Yellow) have blank lat/lon, so use it for official open-status filtering, not coordinates.
- **Example response (`daily_passenger.csv` — VERIFIED):**
  ```csv
  No.,Date,Organization,Number_Passenger,Note
  12159,25/8/2026,MRT Blue Line,"510,428",
  12161,25/8/2026,MRT Yellow Line,"52,668",
  12163,25/8/2026,BTS Green Line,"780,036",
  ```

### 3. OpenStreetMap Station Entrances & Hierarchy via QLever SPARQL (`qlever.dev`)
- **URL / Endpoint:** `https://qlever.dev/api/osm-planet` (GET/POST SPARQL with `Accept: application/sparql-results+json`; fallback bulk file: Geofabrik `https://download.geofabrik.de/asia/thailand-latest.osm.pbf`, 331 MB, updated `02 Dec 2026`) — **VERIFIED** (`200 OK`).
- **Collection type:** Simple (1–2 HTTP SPARQL queries returning JSON).
- **Auth / Rate limit:** None (**VERIFIED**; polite UA recommended).
- **Coverage:** **VERIFIED** — static current OSM snapshot: **419 mapped `railway=subway_entrance` exits**, **181 urban `railway=station` nodes**, and `railway=construction` nodes in Bangkok (`13.55–14.00, 100.32–100.85`). No Aug 2026 historical diff needed (no new Bangkok rail line opened between Aug and Dec 2026).
- **Join key:** **Spatial** — haversine (or Valhalla walk distance) from camera lat/lon to nearest station exit (`min(dist_exit, dist_station)`).
- **Thesis value:** Fixes station-box measurement error (6/100 cameras cross the 500 m Near cutoff when measured to actual street exits, e.g., cam 1060 shifts 617 m -> 470 m; cam 1408 shifts 497 m -> 347 m) and flags exit-density hubs.
- **Difficulty:** **S** (single SPARQL query, parse `POINT(lon lat)` WKT).
- **Risks:** `railway=subway_entrance` is dense on MRT Blue & central BTS but incomplete on outer/monorail stations, so take `min(dist_to_exit, dist_to_open_station)` rather than exits alone.
- **Example response (QLever JSON binding — VERIFIED):**
  ```json
  {"node":"https://www.openstreetmap.org/node/10286995516","ref":"4","name":"MRT บางอ้อ ทางเข้า-ออก 4","wkt":"POINT(100.510068 13.799097)"}
  ```

---

## Other Candidates
- **MRTA Open Data `otd-0017` (station-level ridership)** (`https://mrta.gdcatalog.go.th/api/3/action/package_show?id=otd-0017`) — **VERIFIED**: 4 XLSX files with annual 2025 (BE 2568) entry & exit totals for all 109 MRT Blue/Purple/Yellow/Pink stations (covers 18/36 Near cameras; excludes BTS/ARL/SRT).
- **MRTA Open Data `bdd-0027` (Park & Ride)** (`https://mrta.gdcatalog.go.th/dataset/dd7ad903-743c-4e45-8ccd-27ee8f299db5/resource/2102f9a0-7d66-4fc0-b434-21826e4ecbcb/download/parking.xlsx`) — **VERIFIED**: 31 official Park & Ride buildings/lots with `ParkingOpeningStationCode`, floors, and car capacity across MRT + BTS N23/N24/E23 (tests whether Park & Ride hubs suppress or attract taxis).
- **BMA Skywalk ArcGIS FeatureServer** (`https://cpudgiportal.bangkok.go.th/arcgis/rest/services/OKR2568/HighValueDataset/FeatureServer/2/query?where=1=1&outFields=*&outSR=4326&f=json`) — **VERIFIED**: 56 GeoJSON skywalk polylines linked to BTS station codes & lengths (extends effective pedestrian catchment).
- **BTS/EBM RouteMap JSON API** (`https://www.ebm.co.th/mobapi-routemap/api/RouteMap/StationList?lang=en` & `/api/AreaMap/StationFacility`) — **VERIFIED**: zero-auth POST JSON for 119 stations across Sukhumvit/Silom/Gold/Yellow/Pink with lat/lon, headway tables, and `Skybridge Connection With Station` flags (`AreaMAP_ExitDetail` returned empty `[]` without undocumented filter).
- **Valhalla Pedestrian Routing API** (`https://valhalla1.openstreetmap.de/route`, `costing: "pedestrian"`) — **VERIFIED**: zero-auth true walking distance & duration from each camera to nearest exit (e.g., cam 542 -> Chit Lom = 1.45 km, 21.7 min; rate-limited, batch gently for 100 cameras).
- **`Nukaze/thai-open-transit` (GitHub)** (`https://api.github.com/repos/Nukaze/thai-open-transit/contents/data/source/stations`) — **VERIFIED**: 191 station JSONs (updated 30 Nov 2026) with `interchange_group`, `structure` (`underground`/`elevated`), and opening dates; community repo (0 stars), best as a cross-check.

## Rejected
- **Public Overpass API mirrors (`overpass-api.de`, `kumi.systems`, `private.coffee`, `maps.mail.ru`)** — **VERIFIED** unreliable: timed out or returned HTTP 406/502/504 on Bangkok rail queries (replaced by QLever SPARQL / Geofabrik PBF).
- **DRT `drt2566_02.csv` (station ridership)** — **VERIFIED** incomplete/stale: contains only ARL (8 stations) and ends `3/31/2026` (no BTS/MRT, no Aug 2026).
- **DRT `drt2565_06` (rail service incidents)** — **VERIFIED** no Aug 2026 history: last recorded incident is `29 July 2026`.
- **MRTA `otd-0009` daily passenger XLSX** — **VERIFIED** stale: ends `30 June 2026` (superseded by DRT `daily_passenger.csv`).
- **BEM website (`metro.bemplc.co.th/Line-Blue`)** — **VERIFIED** dead/broken: returned `HTTP 500 Internal Server Error`.
- **Public OSRM demo (`router.project-osrm.org/route/v1/foot`)** — **VERIFIED** broken for walking: demo server ignores `/foot/` and returns car speeds (~40 km/h).
- **BMA Open Data `bts_bma_green` & BTSGIF (`set.or.th`)** — **VERIFIED** too coarse: monthly/annual system totals only (e.g., BTSGIF Aug 2026 = 17.5M core trips), no station or daily breakdown.

---

## One Analysis Idea Enabled by Top Sources
**Hypothesis for the dashboard:** *Among "near" cameras (<=500 m of an open rail exit), taxi share increases monotonically with effective hourly rail service supply (`trains/hour` from OTP GTFS, separating high-frequency BTS/MRT Blue interchanges from lower-frequency monorail/single-line stations) and dips more sharply on Sat–Sun 29–30 Aug in lockstep with DRT daily line ridership—evidence that taxis act as first/last-mile complements to high-volume rail hubs rather than substitutes for poor rail access.*
