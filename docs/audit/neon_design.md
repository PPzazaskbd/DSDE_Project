# Audit Report: Design, Thesis Validity & Course Requirements (`neon_design`)

Scope: Course brief (11 slides, due Sun 6 Dec 2026), `THESIS.md`, `DE_DECISIONS.md` (Q1–Q23), `src/cctv/*.py`, `flows/pipeline.py`, `data/silver/` (100 cameras), `data_slice/` (Cams 176–177), and 6 completed full-run detection shards (Cams 11, 18, 26, 32, 36, 68).

---

## Blockers

### B1. Unvalidated HSV taxi rule misses two-tone taxis and contradicts `THESIS.md` definitions
- **Severity:** blocker
- **Evidence:** `src/cctv/silver_boxes_enriched.py:44-55` sets `FOUR_WHEEL = {"car","bus","truck"}` and flags `is_taxi` only when a **single** hue (`pink|orange|yellow|green`) fills `>= 0.22` of the inner 70% box. Inspecting `data_slice` crops (`docs/audit/scratch_neon_design/cam177_missed_yg.png`) shows **18/18 missed boxes** with `f_yellow + f_green >= 0.22` are real yellow-green Bangkok taxis (88 missed on Cam 177; +9–16% relative undercount on Cams 11, 36, 68). Meanwhile `eligible_car` retains **15.5–24.5% YOLO `bus`/`truck`** detections (contradicting `THESIS.md:11`, *"Buses, trucks and motorcycles are excluded"*), `vans` and `uncertain` are never tracked (`is_red_car` is silently counted as non-taxi in `taxi_share`), `f_blue` is computed (`silver_detections.py:30`) then ignored, and zero human-labelled precision/recall benchmark exists.
- **Suggested fix:** Add a combined two-tone rule (`f_yellow + f_green >= 0.22` with both `>= 0.05`) and hand-label a stratified ~300–500 crop validation set (across near/far, box sizes, and colours) to report precision/recall by band and decide whether a crop classifier is needed; reconcile `THESIS.md` with actual `bus`/`truck`/`red`/van handling.

### B2. Perspective-blind `is_big` drops foreground cars/taxis; `is_static` completely misses taxi ranks
- **Severity:** blocker
- **Evidence:** `src/cctv/silver_boxes_enriched.py:45-47` flags `is_big = area > 4.0 * cam_median_area`. On deep-perspective cameras this chops off foreground passenger cars: **13.8% of YOLO `car` boxes dropped on Cam 176** (200 cars; `cam176_big_cars.png` confirms **17/18 are normal sedans, including 2 taxis**) and **9.4–16.2%** on Cams 11, 18, 36, 68—deleting the largest, cleanest-colour cars. Conversely, `is_static` (`silver_boxes_enriched.py:63-71`, exact 8-px quantized 4-corner cell in `>= 25%` of day's valid frames) flags **0/957 taxis on Cam 177** (`cam177_taxi_dots.png`), which points directly at the Chatuchak/Mo Chit curbside taxi queue! Consequently, Cam 177 yields **32.0% taxi share** vs **5.7% on Cam 176** on the *same footbridge* 20 m away—one taxi-rank camera alone inflates the 36-camera near mean by ~+0.8 pp (half of v1's entire 1.5 pp gap).
- **Suggested fix:** Restrict `is_big` to `cls in {"bus","truck"}` (or scale the threshold by vertical `y2` position) so foreground cars stay eligible; replace exact-cell `is_static` with coarse zone/IoU occupancy (or curb-bay flagging + leave-one-camera-out sensitivity) and report median / trimmed mean alongside mean.

### B3. Severe commercial-density and road-class confounding invalidates an unadjusted near-minus-far claim
- **Severity:** blocker
- **Evidence:** Across all 100 cameras in `data/silver/camera_context.parquet`, `dist_rail_m` is heavily confounded with Overture 500 m POI density (**Spearman ρ = −0.584**): near vs far medians are **486 vs 229 total POIs**, **70 vs 21.5 mall/retail** (ρ = −0.529), **8.0 vs 1.5 nightlife** (ρ = −0.504), **136.5 vs 60.5 food/drink** (ρ = −0.486), and **21 vs 16 bus routes** within 300 m (ρ = −0.413). Road class is equally imbalanced: **53% (19/36) of near** cameras sit on `primary` roads vs **15% (6/40) of far** (63% of far are `secondary`). `THESIS.md:15` specifies only an unadjusted near-minus-far mean, and zero confounder-adjustment code exists.
- **Suggested fix:** Present the raw near-minus-far gap strictly as descriptive, and add a Component 2 multivariable model across all 100 cameras (79 sites) regressing taxi share on `log(dist_rail_m)` controlling for log POI density, `road_rank`, bus routes, and camera zoom (`cam_median_area`), plus within-corridor/same-road-class checks.

### B4. Missing DS analysis, BI dashboard, insights, and Part 2 submission package with 4 days left
- **Severity:** blocker
- **Evidence:** Course brief slides 6–10 require 4 components (DE, DS, BI Dashboard, Insights) + ≥3 external sources (separate from DE) + Part 2 (5% of grade: 15-min YouTube video shared in Discord `#project-showroom`, component interconnection diagram, live demo, slides PDF, public-viewer Google Drive link; broken link = 0). As of Wed 2 Dec, the repo contains **no** Component 2 analysis code (`scipy`/`statsmodels`/`sklearn` not in `.venv`), **no** Component 3 BI dashboard or tool decision (`streamlit`/`plotly`/`altair` absent), **no** crop-validation workflow, and **no** slides/diagram/video assets.
- **Suggested fix:** Freeze DE once full YOLO+rain finishes; lock in a lightweight BI dashboard today (e.g., Streamlit + Plotly over `data/gold/cctv.duckdb`), dedicate Thu–Fri to DS analysis + crop validation + dashboard, and reserve Sat 5 Dec for slides, architecture diagram, 15-min video, and verifying public Drive/YouTube/Discord links.

---

## Major

### M1. Equal-camera weighting over-weights clustered sites and drops 24 middle cameras
- **Severity:** major
- **Evidence:** `<200 m` clustering collapses 100 cameras into **79 sites**: **36 near = 25 sites** (7 pairs, 2 triples; 56% of near cams in multi-camera sites), **24 middle = 22 sites** (discarded from primary test), **40 far = 32 sites** (5 pairs, 1 quadruple at Thewet/BOT `[70,370,371,1361]`). Equal-camera weighting gives 3–4× weight to multi-camera intersections and makes naive site-cluster bootstrap denominators vary per draw; `site_id` is absent from `camera_context.parquet` and `camera_summary.parquet`.
- **Suggested fix:** Add `site_id` to `camera_context.parquet`; report **equal-site mean** and **site-level median** alongside equal-camera mean (using ratio estimator `sum(share)/n_cams_in_draw` in site bootstrap) and use continuous `dist_rail_m` over all 79 sites.

### M2. One-week window (2 storm-hit weekend days), Thu 27 Aug outage, and daylight/dry filtering skew hour-of-day mix
- **Severity:** major
- **Evidence:** In `data/silver/frames.parquet` (61,319 frames), **Thu 27 Aug** lost its entire morning peak through 08:40+ (hour 6: 2 valid frames, hour 7: **0**, hour 8: **98** vs 588 normal), not just "before 07:00" (`THESIS.md:35`). Both weekend days (Sat 29 & Sun 30 Aug) had afternoon storms (`VERDICT.md:53-59`), and BMA `gauge1` is up to 2.9 km away (`gauge2` up to 4.7 km), missing localized convective rain. Because `gold.py:86-88` sums `taxis / cars` over surviving dry frames, localized rain shifts each camera's hour-of-day composition. Also, `is_daylight` (`sun_elev > 0°`) keeps **3,305 twilight frames (6.7%)** at `0°–6°`, while `stale_night` (`brightness < 40`, `sun_elev > 10°`) catches **0/61,319 frames** because lit Bangkok night scenes sit at brightness 60–90 (e.g., Cam 395 = 90.4).
- **Suggested fix:** Add hour-of-day-balanced (equal-weight per hour) and weekday-only taxi-share sensitivity checks, explicitly caveating `n = 2` storm-affected weekend days; test `sun_elev >= 6°` as a daylight sensitivity check.

### M3. OSM road attribution is ambiguous on 68/100 cameras and assigns non-road tags on 3 cameras
- **Severity:** major
- **Evidence:** In `data/silver/camera_roads.parquet`, **68/100 cameras have `ambiguous=True`** (67% near, 78% far), `lanes` is null on 34, `maxspeed` on 24. `src/cctv/sources/osm.py:12` `IGNORE` omits `bus_stop`, `pedestrian`, and `busway`, assigning Cam 1060 to `bus_stop`, Cam 277 to `pedestrian` (Phayathai Island), and Cam 196 to `busway`—demoting all three to `road_rank=5` instead of `primary`/`secondary`.
- **Suggested fix:** Add `bus_stop`, `pedestrian`, `busway`, `crossing`, `living_street` to `osm.py:12` `IGNORE`, and for ambiguous intersection cameras record `min(road_rank, second_road_rank)` as the dominant arterial class.

### M4. Decisions-vs-code drift (Q16, Q20) and under-used extra sources risk rubric deductions
- **Severity:** major
- **Evidence:** (1) **Q16** specifies *"Distance to OSM station entrances is a sensitivity check"*, yet `osm.py` only fetches `±0.0008°` (~88 m) boxes around cameras and extracts no station entrances—despite **13 cameras sitting within ±75 m of the 500 m boundary** (Cam 170 at 503 m), where a 100–250 m station entrance offset flips bands. (2) **Q20** says steps skip when output exists and `--force` rebuilds, but `src/cctv/steps.py:26-58` ignores `force=True` in `bronze_sources`/`silver_detections` and never skips `silver_context`/`gold`. (3) `rail_frequency.parquet` (`gtfs.py:125`) is unused in gold; per Course PDF slides 6–8, scraping does not count as DE and earns marks only when clearly separated from DE and integrated into analysis/dashboard.
- **Suggested fix:** Either add an OSM station-entrance check or replace Q16 explicitly with `400/500/600 m` cutoff + continuous-distance sensitivity; fix `force`/skip flags in `steps.py`; integrate all 4 external sources visibly into Component 2/3 and present DE separately from scraping in slides.

---

## Minor

### m1. Minor doc drift and missing per-class counts in Gold
- **Severity:** minor
- **Evidence:** `THESIS.md:24` cites `data/bronze/cctv_info.csv` while `config.py:15` reads `reference/cctv_info.csv`; `THESIS.md:35` understates the 27 Aug outage; `gold.py:27-34` omits separate `n_buses`/`n_trucks` counts stated in Q2 (*"vehicle counts by type"*).
- **Suggested fix:** Sync `THESIS.md` facts with `frames.parquet`/`config.py` and expose raw `n_buses`/`n_trucks` in `frame_counts.parquet`.

---

## Checked and Found Fine
- **Scraping requirement count (PDF slide 7):** 4 external sources (Namtang GTFS, BMA rain POST scrape, Overture S3 Places, OSM API v0.6) meet the ≥3 simple scraping/API minimum.
- **GTFS rail filtering & interchanges (Q22, Q23):** `gtfs.py` correctly selects the 10 city rail lines by `(agency_id, route_short_name)` bypassing the BTS `route_type=0` trap, merges all 15 interchange pairs (30 valid stop IDs), and reproduces 36/24/40 (35 BTS/MRT, 33 no ARL/Gold) bands.
- **Site-cluster band integrity:** All 79 `<200 m` clusters fall cleanly inside a single rail band (0 cross-band clusters; max cluster diameter 168.6 m, no chaining).
- **Raw image traps (Q5):** Pixel-hash dedup (`images.py:62`) neutralizes the ASP.NET HTML trailer and flags all 504 blank PNGs and 584 frozen frames (incl. Cam 395), leaving 412–500 valid daylight frames per camera across all 100 cameras.
- **Rain ASOF join & missing values (Q17):** `silver_context.py:59-81` aligns naive Bangkok timestamps within 10 min, falls back cleanly to gauge 2, and preserves missing as null (never 0) with passing unit tests.
- **Medallion & Prefect structure (Q3, Q4, Q8, Q19):** Clean Bronze→Silver→Gold Parquet + DuckDB layout with atomic writes, resumable per-camera YOLO shards, and thin Prefect DAG (`flows/pipeline.py`).
