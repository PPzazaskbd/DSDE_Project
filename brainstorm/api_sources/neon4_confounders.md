# Confounders & Conditions — Extra Data Sources Brainstorm

Angle: per-camera and per-hour control variables for 100 BMA CCTV cameras (`lat 13.70–13.82`, `lon 100.39–100.63`, **25–31 Aug 2026, 06:00–21:00 Asia/Bangkok**). All claims tagged **VERIFIED** (tested live 2 Dec 2026) or **UNVERIFIED**.

## Top 3 Picks

### 1. BMA Drainage & Sewerage Dept (DDS) Rain-Gauge Historical Portal
- **URL / endpoint:** `https://weather.bangkok.go.th/rain/RainHistory` (POST per station/day) and `https://weather.bangkok.go.th/rain/RainHistory/IndexAllStation` (POST per timestamp); station catalog JSON (`127` gauges with lat/lon) embedded in page HTML (**VERIFIED**).
- **Type:** Simple HTTP (`GET` station list + `POST` HTML form; no JS browser needed) (**VERIFIED**).
- **Auth:** None (**VERIFIED**).
- **Coverage:** **VERIFIED** live for **25–31 Aug 2026** at **5-minute resolution** across 127 Bangkok rain gauges. Spatial check against `cctv_info.csv`: all 100 cameras map to just **35 unique nearest gauges** at median **858 m** (min 40 m, p90 1,665 m, max 2,865 m) (**VERIFIED**). Beats Open-Meteo ERA5 (~9 km grid, drizzle bias) and IEM airports (15–25 km away, no mm depth).
- **Join key:** Both — nearest gauge by haversine distance (`camera_id` → `rain_id`) + 5-min/hourly timestamp (`Asia/Bangkok`, note table renders Buddhist Era `DD/MM/2569`).
- **Thesis value:** Gives ground-truth sub-kilometer rain intensity (`rf5min`, `rf15min`, `rf1hr`) to strictly filter dry frames for the primary comparison and test whether local downpours shift taxi share differently near vs. far from rail stations.
- **Difficulty:** **M** — 1-day POSTs work (`181` 5-min rows for `06:00–21:00`), whereas a 7-day POST returns 0 rows (**VERIFIED**); collecting 35 gauges × 7 days = 245 polite POSTs (~3–5 min at 1 req/s).
- **Risks:** Undocumented ASP.NET HTML form (parse `<tbody>` + convert BE year `2569` → `2026`); occasional gauge dropouts; keep concurrency = 1 so BMA server isn't hammered.
- **Response sample (VERIFIED, POST `rain_station=95`, `29/08/2026 06:00–21:00`):**
  ```text
  Station JSON: {"rain_id":95,"rain_code":"RF.KTY.05","rain_shortname_en":"Benjasiri Park Measurement Station","latitude":13.73159,"longitude":100.56745}
  HTML <tr>:    ["RF.KTY.05", "คลองเตย", "จุดวัดสวนเบญจสิริ", "29/08/2569 15:15", "1.5", "1.5", "2.0", "2.0"]  # 5m, 15m, 30m, 1h mm
  ```

### 2. OpenStreetMap Road Attributes (via OSM API v0.6 or Geofabrik Thailand PBF)
- **URL / endpoint:** `https://api.openstreetmap.org/api/0.6/map?bbox={minlon},{minlat},{maxlon},{maxlat}` (tiny per-camera bbox) OR bulk `https://download.geofabrik.de/asia/thailand-latest.osm.pbf` (`331.1 MB`, updated `2 Dec 2026`) (**VERIFIED**).
- **Type:** Simple HTTP (XML via API v0.6, or single PBF download parsed locally in DuckDB `ST_ReadOSM`) (**VERIFIED**).
- **Auth:** None (OSM API v0.6 requires a descriptive `User-Agent`) (**VERIFIED**).
- **Coverage:** Static/current; **VERIFIED** on 3 sample cameras (`542` Chit Lom, `137` Lat Phrao, `26` Mahai Sawan): `highway`, `lanes`, `oneway`, `maxspeed`, `surface` are well-tagged on Bangkok arterials.
- **Join key:** Spatial — nearest road `way` (and intersection/link count within 50 m) per `camera_id`.
- **Thesis value:** Controls the #1 structural confounder—BTS/MRT lines follow multi-lane `primary`/`trunk` arterials, so without road class, lane count, and one-way controls a near-vs-far gap could simply be arterial-vs-secondary road mix.
- **Difficulty:** **S** — 100 tiny bbox GETs (1 req/s, <2 min) or one Geofabrik PBF download.
- **Risks:** Public Overpass mirrors (`overpass-api.de`, `kumi.systems`, `maps.mail.ru`, `private.coffee`) all timed out or returned `502`/`504` live, and `overpass.openstreetmap.fr` returned `403` (**VERIFIED**)—avoid relying on Overpass; `lanes`/`maxspeed` missing on some secondary roads (e.g. Mahaisawan Rd lacked `lanes`).
- **Response sample (VERIFIED, OSM API v0.6 around cam `137` & `542`):**
  ```json
  {"way_id": 25655919, "name:en": "Lang Suan Road", "highway": "tertiary", "lanes": "4", "oneway": "yes", "maxspeed": "50"}
  {"cam": 137, "name:en": "Lat Phrao Road", "highway": "primary", "lanes": "3", "oneway": "yes", "maxspeed": "60"}
  ```

### 3. Copernicus GHSL E2025 100m Built-Up Surface & Population (via HDX CKAN)
- **URL / endpoint:** `https://data.humdata.org/api/3/action/package_show?id=tha-ghsl` → direct GeoTIFFs `ghs_built_s_e2025_r2023a_54009_100_v1_0_tha.tif` (`24.3 MB`, built-up m² per 100×100 m cell) and `ghs_pop_e2025_r2023a_54009_100_v1_0_tha.tif` (`78.6 MB`, residents per cell) (**VERIFIED**).
- **Type:** Simple HTTP (CKAN JSON metadata + direct GeoTIFF download) (**VERIFIED**).
- **Auth:** None (**VERIFIED**).
- **Coverage:** Static 2025 epoch, 100 m resolution across all of Thailand/Bangkok (**VERIFIED**).
- **Join key:** Spatial — zonal sum/mean within 500 m buffer around each `camera_id` (reprojecting lat/lon to Mollweide `EPSG:54009`).
- **Thesis value:** Separates "near BTS/MRT" from general "CBD / high urban density" by giving every camera its own 500 m built-up intensity (commercial/office core) and residential population density.
- **Difficulty:** **S** — two direct HTTP downloads (~103 MB total) + small raster window read (`rasterio`/`gdal`).
- **Risks:** Raster is in Mollweide projection (`EPSG:54009`), not WGS84; 2025 modeled epoch (1-year lag, negligible for urban form).
- **Response sample (VERIFIED, HDX `package_show?id=tha-ghsl`):**
  ```json
  {"name": "GHS Built-up Surface GeoTIFF", "format": "GeoTIFF", "size": 24259966, "url": ".../ghs_built_s_e2025_r2023a_54009_100_v1_0_tha.tif"}
  {"name": "GHS Population Grid GeoTIFF", "format": "GeoTIFF", "size": 78586485, "url": ".../ghs_pop_e2025_r2023a_54009_100_v1_0_tha.tif"}
  ```

## Other Candidates
- **Open-Meteo Historical Weather Archive** (`archive-api.open-meteo.com/v1/archive`) — **VERIFIED** (`200 OK`, no auth, 168 hourly rows for 25–31 Aug 2026); useful secondary source for `temperature_2m`, `cloud_cover`, and `shortwave_radiation` (daylight/glare control), but 100 cameras collapse onto ~6–9 coarse ~9 km ERA5 cells with heavy drizzle bias (82–91/168 wet hours).
- **IEM ASOS/METAR Archive (VTBD & VTBS)** (`mesonet.agron.iastate.edu/cgi-bin/request/asos.py`) — **VERIFIED** (`200 OK` via curl, no auth, 672 30-min rows for 25–31 Aug 2026); great cross-check of observed `wxcodes` (`-RA`/`TSRA`, confirming daylight rain 28–31 Aug) and visibility `vsby`, but `p01m` is always `0.00`, only 2 distant airports, and IEM lists wrong `VTBS` coords (`13.3553, 100.9819`).
- **WorldPop 2026 Constrained 100m Population** (`data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2026/THA/v1/100m/constrained/tha_pop_2026_CN_100m_R2025A_v1.tif`) — **VERIFIED** (`HEAD 200`, `121.8 MB`, WGS84, no auth); newer 2026 residential population alternative to GHSL, but lacks a built-up/commercial density layer.
- **Open-Meteo Air Quality Archive** (`air-quality-api.open-meteo.com/v1/air-quality`) — **VERIFIED** (`200 OK`, no auth, 168 non-null hourly PM2.5/PM10/NO2 rows for 25–31 Aug 2026 on 0.1° CAMS grid), but monsoon PM2.5 was very low (2–45 µg/m³), making air quality a weak confounder.
- **iTIC Open Data GPS Probe Archive** (`itic.longdo.com/opendata/probe-data/`) — **VERIFIED** (`200 OK`, CC-BY-4.0, no auth), but stops at `PROBE-202512.tar.bz2` (no 2026 files; `traffic-status-feeds/` and `events/` stopped in 2023); `PROBE-202508.tar.bz2` could only give a prior-year baseline congestion profile at multi-GB cost.
- **BMA Open Data District Population CSV** (`data.bangkok.go.th/api/3/action/package_show?id=bkkpopulationdistric`) — **VERIFIED** (`200 OK` CKAN CSV, no auth); only 50 coarse districts (needs district polygons to join; strictly dominated by 100 m GHSL/WorldPop rasters; BMA CKAN `rainfall` dataset is monthly 2023 only).

## Rejected
- **Air4Thai PM2.5 History** (`air4thai.pcd.go.th/forweb/getHistoryData.php`) — **VERIFIED** no Aug 2026 history: 79 Bangkok stations are live, but retention cuts off around late Sept 2026 (`2026-10-01` returned 24 rows; `2026-09-15` and `2026-08-25..31` returned empty `data: []`).
- **TMD Weather API** (`data.tmd.go.th/api/Weather3Hours/V2/`) — **VERIFIED** no hourly history: only returns current 3-hour snapshot (`2026-12-02`) plus monthly/climate normals.
- **OpenAQ v3 API** (`api.openaq.org/v3/`) — **VERIFIED** `401 Unauthorized` (requires API key) and redundant for low-PM2.5 monsoon week.
- **Longdo Traffic Live Feed** (`event.longdo.com/feed/json`) — **VERIFIED** live incidents only, no historical Aug 2026 speed/congestion query.
- **Google Maps / TomTom / HERE Historical Traffic** — **UNVERIFIED** (docs): paywalled/enterprise APIs with no free historical hourly speed archive for 25–31 Aug 2026.

## One Analysis Idea
**Rain × Rail-Proximity Interaction (powered by BMA 5-min gauges):** *During localized heavy rain (`rf1hr ≥ 5 mm` at the camera's nearest BMA gauge), does taxi share jump more sharply at near-station cameras (`≤500 m`—stranded rail commuters switching to last-mile taxis) than at far cameras (`>1,000 m`), even after stratifying by OSM road class and 500 m GHSL built-up density?*
