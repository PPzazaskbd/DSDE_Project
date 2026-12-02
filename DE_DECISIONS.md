# Data engineering decisions (restart, 2 Dec 2026)

Each row is a decision the user made in the design interview. Open questions are listed at the end.

| # | Decision |
|---|---|
| Q1 | Use the course dataset only: 100 cameras, about 61k images, 25 to 31 Aug 2026. The old scraped images stay in the archive. |
| Q2 | One row per image holds vehicle counts by type from pretrained YOLO, plus brightness, sharpness and a dead-frame flag. |
| Q3 | Medallion layout as plain Parquet files queried with DuckDB, in `data/bronze`, `data/silver` and `data/gold`. No DuckLake, no receipts, no gates. |
| Q4 | Plain functions wrapped in a thin Prefect flow. |
| Q5 | Flag bad images with `is_valid` and a reason. Never delete them. |
| Q6, Q15 | Collect 4 extra sources: Namtang GTFS, BMA rain gauges (the one real scrape), Overture Places, OSM road attributes. |
| Q7 | Rewrite all code. The archive is read only for endpoints and known data traps. |
| Q8 | DuckDB, no Spark. |
| Q9 | Silver stores every car box with colour fractions and a colour-rule taxi flag. A fine-tuned classifier can relabel boxes later without rerunning YOLO. |
| Q10 | Silver has one row per detected box. Gold aggregates to frame, hour and camera. |
| Q11 | Medium Ultralytics YOLO model, keeping boxes down to confidence 0.10. |
| Q12 | Silver flags static boxes (the same position across many consecutive frames) with `is_static`. |
| Q13 | Time comes from the filename. Daylight comes from computed sun elevation plus a brightness check. |
| Q14 | Reuse `.venv` and add torch with CUDA, ultralytics, prefect, opencv and astral. `data/` is git-ignored. Commit to `main` after each working stage. |
| Q22 | A rail station is a stop on any of the 10 city rail lines, including the Airport Rail Link. This gives 36 near, 24 middle and 40 far cameras. |

| Q16 | Distance uses GTFS stop coordinates. Distance to OSM station entrances is a sensitivity check. |
| Q17 | A frame is dry when its nearest gauge recorded 0 mm in the trailing hour. If that gauge has no data, use the second-nearest gauge. If both are missing, the frame is `unknown` and is left out of the main comparison. Keep the gauge distance as a column. |
| Q18 | YOLO runs locally on the RTX 3050. Colab is a fallback, or for classifier training. |
| Q19 | Detection runs on all frames, including night and invalid frames. Filtering happens in silver and gold. |
| Q20 | The Prefect flow has 7 steps, each skipped when its output exists: `bronze_images`, `bronze_sources`, `silver_frames`, `silver_detections`, `silver_boxes_enriched`, `silver_context`, `gold`. |
| Q21 | Code layout: `src/cctv/` for step modules, `flows/pipeline.py`, `config.py`, `data/{bronze,silver,gold}` (git-ignored), and `tests/`. |
| Q23 | Interchanges come from a hand-written CSV of about 17 entries (14 cross-line pairs plus Hua Mak), naming the GTFS stop IDs each one joins. |

| D1 | After the audit, taxis are identified by a crop classifier trained now on about 1,500 crops the user labels by hand as taxi, other car, other vehicle, not a vehicle, or unsure. Train, validation and test crops come from different sites. The patched colour rule (yellow and green combined, pink widened, orange dropped) stays as a baseline. This brings forward the classifier upgrade planned in Q9. |
| D1b | The user changed D1 on 2 Dec: AI agents pre-label the crops from numbered contact sheets, and the user checks a random sample. GPT-6 Luna was tried first and failed: all 4 agents marked every tile unsure or wrote nothing. The user then chose Gemini 4 Neon. Agreement between the AI labels and the user is reported as label quality. The 48 crops the user labelled by hand are part of that check. |
| D2 | A passenger car is a box YOLO labels car after merging cross-class duplicates, plus any bus or truck box the classifier calls a taxi. Buses and trucks are otherwise out of the denominator. |

| D3 | The primary taxi share includes static boxes (taxi ranks and parked cars). Excluding them is a sensitivity check. The user decided this on 2 Dec after seeing both results: +2.2 pt including static, +0.5 pt excluding. |
| D4 | Technical. The taxi share counts only cars at least 14 px on each side, the size range of the classifier's training crops. Smaller cars got few taxi calls (4.6% against 11%), and they are more common at far cameras. The classifier threshold is 0.63, chosen on the validation sites. |

All interview questions were answered on 2 Dec 2026. The audit findings and fixes are in `docs/audit/SUMMARY.md`.

## Facts checked during the interview
- **BTS is mislabelled in GTFS.** The feed codes all BTS lines as route type 0, tram. Select lines by operator and line name instead.
- **Interchanges appear as separate stops.** There are 14 cross-line stop pairs within 400 m of each other. Hua Mak, ARL and Yellow, is 484 m apart. Distance is unaffected; counts of lines need merged station complexes.
- **Camera coordinates match the course map.** Coordinates in `cctv_info.csv` match the slide 3 map within 3.7 px, about 50 m. The map shows 81 dots because some cameras share a spot.
- **Some cameras sit close to the 500 m line.** Thirteen cameras are within 75 m of it. Camera 170 is at 503 m.
- **Cameras 1078 and 1132 are near only because of the Gold Line.** They sit 280 m from Charoen Nakhon, beside ICONSIAM.
- **Four cameras have a placeholder English name.** Cameras 913, 915, 938 and 939 are named "connect BMAcctv".
- **The rain-gauge POST format works.** It takes one gauge and one day per request. Years are in the Buddhist calendar (2569). Each response is about 700 KB and lists trailing 5-minute to 24-hour totals.
