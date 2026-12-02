# Extra-source shortlist (merged from 7 agents, 2 Dec 2026)

Every source below was live-verified by at least one agent, and none needs a key.

| # | Source | Role in thesis | Join | Agent file |
|---|---|---|---|---|
| 1 | **OTP Namtang GTFS** (`namtang-api.otp.go.th/download/namtang-gtfs.zip`, mirror `files.mobilitydatabase.org/mdb-1831/latest.zip`) | Official rail stations on 10 open lines (191 stops), the **core distance variable**. Train frequency by hour. Also 4,346 bus, van, songthaew and boat stops: competing modes. | spatial + hour | neon1, neon3 |
| 2 | **BMA DDS rain gauges** (`weather.bangkok.go.th/rain/RainHistory`, POST) | 5-min rainfall for 25–31 Aug at 127 gauges, a median of 858 m from cameras. **Defines "dry frame" per camera.** Quirk: send one-day POSTs (35 gauges × 7 days = 245 requests). | nearest gauge + 5 min | neon4 |
| 3 | **Overture Maps Places** (DuckDB `httpfs` from S3, release 2026-11-18.0) | POI density by category within 500 m (hotels, malls, hospitals, offices): the **"busy commercial area" confounder**. | 500 m buffer | neon2, astra2 |
| 4 | **OSM road attributes** (API v0.6 or Geofabrik PBF; Overpass mirrors were down) | Road class and lanes at each camera: the **road-hierarchy confounder**. | nearest way | neon4, astra3 |
| 5 | **DRT daily ridership** (`drt.gdcatalog.go.th`, `daily_passenger.csv`) | Exact 25–31 Aug daily ridership per rail line: context for the dashboard. | line + day | neon1 |
| 6 | **BMA motorcycle-taxi stands** (BMA GIS FeatureServer) | 5,341 stands with rider counts: a feeder that competes with taxis. | 500 m buffer | neon3 |
| 7 | **BMA district polygons** (ArcGIS FeatureServer, 2018 geometry) | Within-district near-vs-far check (19 districts). | point-in-polygon | astra1 |
| 8 | **OSM station entrances** (QLever SPARQL) | Distance to nearest exit; moves 6 of 100 cameras across the 500 m line. Sensitivity check. | spatial | neon1 |
| 9 | BMA hotels / hospitals / universities (data.bangkok.go.th CSV) | Capacity weights (rooms, beds, students) on top of Overture. | buffer | neon2, astra3 |
| 10 | GHSL 100 m built-up and population (HDX GeoTIFF) | Urban-density control. | raster sample | neon4 |

## Rejected (verified dead or useless for 25–31 Aug)
- Air4Thai history (keeps only about 2 months).
- iTIC speeds (end in 2025).
- TMD (live data only).
- OpenAQ (needs a key).
- Grab, Bolt and LINE MAN (no history; anti-bot).
- Google Places and TripAdvisor (403).
- Foursquare on Hugging Face (gated).
- Public Overpass (502/504 during testing).
- Air4Thai again: it was the original Q6 pick, now dropped.

## Interactive-source route
No strong candidate. Overture Explorer duplicates a direct download, so it probably wouldn't count. Use the "3+ simple sources" route.
