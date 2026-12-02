# Task: extra data sources and per-camera context

You are implementing one self-contained part of a data pipeline. Another agent is writing the image and YOLO steps in the same checkout at the same time. Stay inside the files listed under "You own".

## Read first
1. `THESIS.md`: the research question and definitions.
2. `DE_DECISIONS.md`: every agreed design decision (Q1 to Q23) and the verified facts. Q6/Q15, Q16, Q17, Q22 and Q23 are yours.
3. `brainstorm/api_sources/neon1_rail.md`, `neon2_demand.md`, `neon3_modes.md`, `neon4_confounders.md`: live-verified endpoints and response samples for your sources.
4. `src/cctv/config.py`: paths (`config.BRONZE`, `config.SILVER`, `config.REFERENCE`, `config.CAMERA_INFO`) and band thresholds (`config.NEAR_M`, `config.FAR_M`). Import it; don't edit it.

## Project facts you need
- Repository: `E:\CEDT\4_Y2T1\DSDE\DSDE_project`. Windows 11.
- Python: `.venv\Scripts\python.exe` (3.13). It has pandas, numpy, pyarrow, duckdb and requests now. The parent agent is installing astral, beautifulsoup4 and lxml right after a large torch install that is running now. If one of those imports fails, write code that doesn't need it yet, or wait and retry later. **Never run pip yourself**: two pip processes in one venv can corrupt it. If you need any other package, say so in your report.
- Run modules from the repo root with `PYTHONPATH=src`, for example `.venv\Scripts\python.exe -m cctv.sources.gtfs`.
- Cameras: `reference/cctv_info.csv`. 100 rows with `camera_id, location, location_detail, location_en, location_detail_en, latitude, longitude, ip_address, image_count`.
- Study window: 25 to 31 Aug 2026. Frames are about every 10 minutes, 06:00 to 21:00.
- **All times are naive Asia/Bangkok local datetimes** (`datetime64[ns]`, no tz). This is required for DuckDB `ASOF JOIN` against the frames table.
- Distances: haversine metres, unrounded.
- Use a generic User-Agent such as `cctv-course-project/1.0 (university coursework)`. Don't put any personal name or email in requests.
- Be polite: at most 1 request per second to BMA and OSM. Cache every raw response in bronze and never refetch one that exists.

## You own (create or edit only these)
- `src/cctv/sources/__init__.py`, `src/cctv/sources/gtfs.py`, `rain.py`, `overture.py`, `osm.py`
- `src/cctv/silver_context.py`
- `reference/interchanges.csv`
- `tests/test_sources.py`, plus small fixtures under `tests/fixtures/sources/`
- Data under `data/bronze/{gtfs,rain,overture,osm}/` and the silver tables listed below

Don't edit `config.py`, `images.py`, `bronze_images.py`, `silver_frames.py`, `silver_detections.py` or anything in `flows/`. Don't commit to git; the parent agent commits. Don't touch `archive/`.

Each source module exposes `fetch()`, which writes bronze and is idempotent, and `build()`, which reads bronze and writes silver. Each has a `__main__` that runs both and prints a one-line summary.

## Source 1: Namtang GTFS (rail plus other modes)
- URL: `https://namtang-api.otp.go.th/download/namtang-gtfs.zip` (41 MB). Mirror: `https://files.mobilitydatabase.org/mdb-1831/latest.zip`.
- Bronze: `data/bronze/gtfs/namtang-gtfs.zip`.
- **Trap 1.** BTS lines are coded `route_type=0` (tram). Select the 10 city rail lines by `(agency_id, route_short_name)`:
  - `BTSC`: Sukhumvit, Silom, Gold
  - `BEM`: Blue, Purple
  - `MRTA`: Yellow, Pink
  - `SRTET`: ARL, and Red, which is two routes. Tell them apart by `route_long_name` containing "Dark" or "Light".
  - Don't take every `route_type` 1 or 2 route: that includes about 180 intercity SRT train routes.
  - Line names to use: `BTS Sukhumvit`, `BTS Silom`, `BTS Gold`, `MRT Blue`, `MRT Purple`, `MRT Yellow`, `MRT Pink`, `Airport Rail Link`, `SRT Dark Red`, `SRT Light Red`.
- **Trap 2.** The files are UTF-8 with a BOM, and stop names look like `Thai;English`. When the English part is empty, keep the Thai.
- Expected result: **191 rail stops**. Some stops already serve several lines: Siam, Tao Poon, Nonthaburi Civic Center, Krung Thep Aphiwat.
- Silver outputs:
  - `rail_stops.parquet`: `stop_id, name, lat, lon, lines (list<str>), complex_id`.
  - `transit_stops.parquet`: every non-rail stop inside the camera bounding box padded by 2 km, with `stop_id, name, lat, lon, modes (list: bus/van/songthaew/boat/other), n_routes`. Derive mode from `route_type` (3 is bus, 4 is ferry) and the agency.
  - `rail_frequency.parquet`, optional and lower priority: trains per hour per rail stop, `stop_id, line, day_type (weekday/weekend), hour, trains_per_hour`, from `frequencies.txt` plus `calendar.txt`.

## Interchanges: `reference/interchanges.csv` (Q23)
A hand-written CSV with columns `complex_id, name, stop_ids` (stop IDs joined by `|`). Include:
- The 14 cross-line stop pairs within 400 m of each other:
  - Mo Chit and Chatuchak Park
  - Wat Phrasri Mahathat (Sukhumvit and Pink)
  - Bang Wa
  - Krung Thon Buri (Silom and Gold)
  - Phaya Thai (Sukhumvit and ARL)
  - Asok and Sukhumvit
  - Samrong
  - Lat Phrao (Blue and Yellow)
  - Lak Si (Dark Red and Pink)
  - Makkasan and Phetchaburi
  - Bang Son (Purple and Light Red)
  - Sala Daeng and Si Lom
  - Bang Sue (Blue and Krung Thep Aphiwat)
  - Phahon Yothin and Ha Yaek Lat Phrao
- **Plus Hua Mak** (ARL and Yellow, 484 m apart).

Look up the real stop IDs in the GTFS file. `build()` assigns `complex_id` from this CSV; every other stop is its own complex. A test checks that every stop ID in the CSV exists in the feed.

## Source 2: BMA rain gauges, the one real scrape (Q17)
- Page: `https://weather.bangkok.go.th/rain/RainHistory`.
  - A GET returns HTML that embeds a JSON array of 127 gauges (`var datawater = [...]`) with `rain_id, rain_code, rain_name_en, latitude, longitude`, among other fields. Parse it as the gauge table.
- A POST to the same URL with form fields `rain_station=<rain_id>`, `datePick_start=DD/MM/YYYY`, `datePick_end=DD/MM/YYYY`, `StationTime_start=HH:MM`, `StationTime_end=HH:MM` returns an HTML table, one gauge and one day per request.
  - Keep the cookie from the GET.
  - Request 00:00 to 23:55, because 06:00 frames need rain from 05:00.
- **Verified live:**
  - Gauge 95 on 29/08/2026, 06:00 to 21:00, returned 183 rows.
  - Columns are gauge code, district, gauge name, timestamp `DD/MM/2569 HH:MM` (Buddhist year: subtract 543), then mm totals over the trailing 5 min, 15 min, 30 min, 1 h, 3 h, 6 h, 12 h and 24 h, then a details link.
  - A whole-week POST returns 0 rows, so always send one day per request.
  - Responses are about 700 KB. Store each one gzipped as `data/bronze/rain/html/<rain_id>_<YYYYMMDD>.html.gz`, and the gauge JSON as `data/bronze/rain/stations.json`.
- Which gauges: for every camera, take the nearest and second-nearest gauge. That's about 55 unique gauges × 7 days, roughly 385 POSTs at 1 per second.
- **Check and report** how the site shows missing data. Find a gauge-day with a gap: does it leave rows out, show a blank, or show `-`? Missing must become null, never 0.
- **Sanity check to report:** at least one gauge near cameras 177 or 915 should show rain around 13:00 to 16:00 on 29 Aug. v1 saw a storm in the images then.
- Silver outputs:
  - `rain_gauges.parquet`: `gauge_id, code, name_en, lat, lon`.
  - `rain_5min.parquet`: `gauge_id, ts (naive local), mm_5m, mm_15m, mm_30m, mm_1h, mm_3h`, with null for missing values.
  - `camera_gauge.parquet`: `camera_id, rank (1 or 2), gauge_id, dist_m`.

## Source 3: Overture Maps Places (demand confounder)
- DuckDB with the `httpfs` and `spatial` extensions: `SET s3_region='us-west-2';` then read `s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*` with `hive_partitioning=1`. Filter on the `bbox` struct columns to the camera bounding box padded by 1 km before anything else.
- The agent who checked this found about 230k places in the box (105k with `confidence >= 0.7`).
- Bronze: `data/bronze/overture/places_bbox.parquet`. Keep `id, names.primary, categories.primary, categories.alternate, confidence, lon, lat`; drop geometry blobs.
- Map `categories.primary` into these groups: `hotel, mall_retail, food_drink, nightlife, office_business, hospital_health, education, tourism_culture, transport, other`. Put the mapping in a dict in `overture.py` and show the top 40 unmapped categories in your report.
- Silver outputs:
  - `places.parquet`: id, name, category, group, confidence, lat, lon. Keep confidence >= 0.5.
  - `camera_places.parquet`: one row per camera, with counts per group within 250 m and within 500 m, using places with confidence >= 0.7.

## Source 4: OSM road attributes (road confounder)
- Overpass mirrors were failing. Use the OSM API v0.6: `https://api.openstreetmap.org/api/0.6/map?bbox=minlon,minlat,maxlon,maxlat` with a box of about ±0.0008° around each camera, at 1 request per second. Cache each response as `data/bronze/osm/camera_<id>.osm.xml`. If the API refuses, fall back to the Geofabrik extract `https://download.geofabrik.de/asia/thailand-latest.osm.pbf` (331 MB) read with DuckDB `ST_ReadOSM`, and say so in your report.
- For each camera, find `highway=*` ways (ignore footway, path, steps, service, cycleway and construction). Measure the distance from the camera point to each way's polyline (point-to-segment in local metres).
- Silver output, `camera_roads.parquet`:
  - `camera_id`
  - `way_id, road_name, road_name_en, highway, lanes, oneway, maxspeed, dist_m` for the nearest way
  - `second_highway, second_dist_m` for the nearest way with a **different name**
  - `ambiguous`: true when the second road is within 15 m of the first
  - `road_rank`: 1 motorway or trunk, 2 primary, 3 secondary, 4 tertiary, 5 other

## silver_context.py
- `build_camera_context()` writes `data/silver/camera_context.parquet` with one row per camera (exactly 100 rows):
  - `camera_id, lat, lon, name_en` (placeholder names such as "connect BMAcctv" become null)
  - `nearest_stop_id, nearest_stop_name, nearest_lines, dist_rail_m, band` (near if 500 m or less, middle if 1,000 m or less, otherwise far)
  - `dist_btsmrt_m, band_btsmrt`: the same computation, limited to BTS and MRT lines only (sensitivity check)
  - `dist_no_arl_gold_m, band_no_arl_gold`: excluding the Airport Rail Link and BTS Gold (sensitivity check)
  - `n_complexes_500m, n_lines_500m`, counted over interchange complexes so an interchange counts once
  - `n_transit_stops_300m, n_bus_routes_300m`
  - gauge 1 and gauge 2 IDs and distances
  - the 500 m place-group counts
  - the road columns
- Expected bands: **36 near, 24 middle, 40 far**. BTS/MRT only: 35 near (camera 82 becomes middle, camera 938 becomes far). Without ARL and Gold: 33 near (cameras 1078 and 1132 also become middle). Assert these in a test.
- `attach_rain(frames: DataFrame) -> DataFrame` takes `camera_id (int64), ts (datetime64 naive)` and returns it with these columns added:
  - `gauge_id_used`, `mm_1h`, `rain_source` (`gauge1`, `gauge2` or `missing`), `gauge_dist_m`
  - `is_dry`: True when mm_1h is 0, False when mm_1h is above 0, null when missing
  - Use a DuckDB `ASOF JOIN` (the latest gauge row at or before the frame time, no older than 10 minutes), falling back to gauge 2 when gauge 1 has no row.
- `build_frame_context()` reads `data/silver/frames.parquet` (columns `camera_id, ts`, among others). That file is written by the other agent and may not exist yet. If it's missing, build a frame list from the image filenames: folder `E:\CEDT\4_Y2T1\cctv_images(1)\cctv_images\<camera_id>\`, names `..._<YYYYMMDD>_<HHMMSS>.jpg`, parsed with `rsplit('_', 2)`. Write `data/silver/frame_context.parquet` with `camera_id, ts` and the rain columns.
- `run()` runs every source's fetch and build, then both builders. It must be safe to rerun.

## Tests: `tests/test_sources.py` (pytest, offline, quick)
- Buddhist-year timestamp parsing (`29/08/2569 15:15` becomes 2026-08-29 15:15).
- Rain table parsing from a small saved HTML fixture, cut down from one real response.
- Band assignment at the edges: 500 is near, 500.1 is middle, 1000 is middle, 1000.1 is far.
- Every stop ID in `interchanges.csv` exists in the parsed rail stops (skip if the GTFS bronze file is missing).
- Band counts 36/24/40, 35 and 33 (skip if silver is missing).
- `attach_rain` on a tiny synthetic gauge table: the ASOF picks the right row, gauge 2 is used as a fallback, and missing stays null rather than becoming dry.

Run with `.venv\Scripts\python.exe -m pytest tests/test_sources.py -q`.

## Definition of done
1. All 4 sources fetched into bronze and built into silver. `camera_context.parquet` has 100 rows; `frame_context.parquet` covers every frame.
2. Tests pass.
3. A short report (under 60 lines) at `docs/tasks/sources_report.md` covering:
   - row counts per table
   - band counts
   - how missing rain is represented
   - the result of the 29 Aug storm check
   - the share of frames with `is_dry` true, false and null
   - unmapped Overture categories
   - ambiguous road cameras
   - anything that failed or that you had to decide yourself
