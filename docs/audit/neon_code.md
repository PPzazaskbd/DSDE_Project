# Code Correctness Audit (`neon_code`)

Audited `src/cctv/*.py`, `src/cctv/sources/*.py`, `flows/pipeline.py`, `tests/`, `data_slice/`, and available `data/` outputs (read-only).

## Findings

### 1. Cross-class duplicate YOLO boxes double-count vehicles
- **Severity**: blocker
- **Evidence**: `src/cctv/silver_detections.py:64-65` calls `model.predict()` with default `agnostic_nms=False`, so YOLO emits overlapping `car`+`truck` or `truck`+`bus` boxes on the same vehicle, and `src/cctv/silver_boxes_enriched.py:44-48` merges all `FOUR_WHEEL = {"car", "bus", "truck"}` into `eligible_car` without cross-class NMS. In `data_slice/silver/boxes.parquet` (valid daylight non-static `eligible_car`, N=4,613), **469 pairs** have IoU ≥ 0.7 (up to 0.993; 94 both-taxi), inflating counts by 7.5% on cam 176 (1,619→1,498) and 11.7% on cam 177 (2,994→2,645; `taxi_share_all_daylight` shifts 0.3196→0.3301). Across the first 7 full-run shards (cams 11–70), duplicates inflate `eligible_car` by **4.8%–11.1%** per camera.
- **Suggested fix**: Add greedy class-agnostic NMS (IoU ≥ 0.5, keeping highest `conf`) per `(camera_id, ts)` over `is_four_wheel & is_counted` in `silver_boxes_enriched.enrich()` (no GPU rerun needed), and pass `agnostic_nms=True` in `silver_detections.py`.

### 2. Two-tone yellow-green Bangkok taxis missed by single-hue max rule
- **Severity**: blocker
- **Evidence**: `src/cctv/silver_boxes_enriched.py:50-54` checks `fr.max(axis=1) >= 0.22`, requiring one hue to exceed 22%. Private yellow-green taxis split pixels across `f_yellow` and `f_green` (e.g., cam 177 boxes with `f_yellow=0.189, f_green=0.200` and `0.150, 0.213` are marked `is_taxi=False`). In `data_slice`, **80** non-static `eligible_car` boxes have `f_yellow + f_green >= 0.22` (each ≥ 0.05) yet `is_taxi=False`, shifting cam 177's NMS-cleaned share from 0.3301 to 0.3505 (+2.0 pp); across the first 7 full-run shards, 4%–14% of taxis per camera are missed (e.g., cam 11: +16 on 117; cam 36: +11 on 74; cam 68: +10 on 73).
- **Suggested fix**: Add a two-tone condition `(f_yellow + f_green >= TAXI_FRAC) & (f_yellow >= 0.05) & (f_green >= 0.05)` labelled `"yellow_green"`, and verify threshold against cropped vehicles.

### 3. `in_thesis` becomes nullable `<NA>` (SQL `NULL`) when rain is missing
- **Severity**: blocker
- **Evidence**: `silver_context.attach_rain()` outputs `is_dry` as nullable `BooleanDtype` (`True`/`False`/`<NA>`), preserved across Parquet round-trip. In `src/cctv/gold.py:57`, `out.is_valid & out.is_daylight & out.is_dry.eq(True)` produces `<NA>` (not `False`) on valid daylight frames with missing rain (verified via Parquet round-trip test). In `frame_counts.parquet` and `cctv.duckdb`, `WHERE NOT in_thesis` or `~fc.in_thesis` silently drops missing-rain frames instead of treating them as non-thesis.
- **Suggested fix**: Change `gold.py:57` to `out["in_thesis"] = out.is_valid & out.is_daylight & out.is_dry.fillna(False).astype(bool)`.

### 4. Static-box 8 px grid hash misses parked vehicles due to boundary jitter
- **Severity**: major
- **Evidence**: `src/cctv/silver_boxes_enriched.py:63-71` bins all 4 corners via `// 8`, so a 1–2 px jitter across an 8 px line splits one stationary car across multiple cells below `STATIC_SHARE = 0.25`. On cam 176 (2026-08-25), a stationary spot near `(175, 45)` appears in **48/89 (54%)** valid frames but splits across `21_5_23_7` (16), `21_6_23_7` (16), and `22_5_23_7` (6), giving `is_static=False` for all 51 boxes. Across `data_slice` (6,618 usable boxes), the 8 px hash flags **76** boxes vs **314** at strict per-day `IoU >= 0.7` (272 missed; 2,219 missed at `IoU >= 0.5`).
- **Suggested fix**: Compute `is_static` per camera-day by counting distinct valid timestamps with an `IoU >= 0.6`–`0.7` match (fast via vectorized per-day IoU matrix), rather than a hard-boundary 4-corner hash.

### 5. Skip-if-exists logic serves stale `boxes.parquet` and ignores `force=True`
- **Severity**: major
- **Evidence**: `src/cctv/steps.py:42-45` skips `silver_boxes_enriched` whenever `boxes.parquet` exists, even if new shards were added to `detections/` or `frames.parquet` was rebuilt. Meanwhile `bronze_sources` (`steps.py:26-28`) and `silver_detections` (`steps.py:37-39`) ignore `force=True`, and `silver_context`/`gold` (`steps.py:48-58`) never skip (contradicting Q20 and module docstring).
- **Suggested fix**: Skip a step only when its output is newer than all upstream inputs (including every `detections/camera_*.parquet` and `frames.parquet` for `silver_boxes_enriched`), and honour or explicitly document `force` per step.

### 6. `cam_median_area` includes invalid, frozen, night, and static boxes
- **Severity**: major
- **Evidence**: `src/cctv/silver_boxes_enriched.py:45-47` computes `cam_median_area` before merging `frames` or flagging `is_static`. Across the first 10 full-run shards, `med_all` diverges from `med_valid_daylight_nostatic` by **+14.8%** on cam 82 (`793.5` vs `691.2`, changing `is_big` 472→568) and **+15.4%** on cam 88 (`281.2` vs `243.7`, `is_big` 452→515); on cam 18, static boxes pull `med_all` down from `515.5` to `428.2`, flipping 102 non-static four-wheelers into `is_big`.
- **Suggested fix**: Merge `frames`, run cross-class NMS, and compute `is_static` first, then compute `cam_median_area` on `is_valid & is_daylight & is_counted & is_four_wheel & ~is_static`.

### 7. Tiny unmeasurable boxes (`< 6 px`, `NaN` hue) silently treated as "not taxi"
- **Severity**: major
- **Evidence**: `src/cctv/silver_detections.py:37-38` returns `NaN` hue fractions for boxes with `w < 6` or `h < 6`, but `src/cctv/silver_boxes_enriched.py:48-52` keeps them in `eligible_car` and calls `fr.fillna(0.0)`, silently counting them in the denominator as non-taxis (`THESIS.md` says never silently treat uncertain cases as "not taxi"). Verified: 10/5,599 `eligible_car` boxes in `data_slice` and **182/18,938 (0.96%)** in the first 4 full-run shards have `f_pink.isna()`.
- **Suggested fix**: Exclude `f_pink.isna()` (boxes `< 6 px`) from `eligible_car` and report `n_tiny_cars` separately in `boxes.parquet` and gold.

### 8. OSM road matching includes `bus_stop`, `pedestrian`, and `busway` ways
- **Severity**: major
- **Evidence**: `src/cctv/sources/osm.py:12` omits `bus_stop`, `pedestrian`, and `busway` from `IGNORE`. In `data/silver/camera_roads.parquet`, cam 1060 matched `highway=bus_stop` (`Saipanya School`, `road_rank=5`), cam 277 matched `highway=pedestrian` (`Phayathai Island`, `road_rank=5`), and cam 196 matched `highway=busway` (`BRT Lane`, `road_rank=5`), despite real `secondary`/`primary` roads 0.3–1.4 m away for cams 1060 and 196.
- **Suggested fix**: Add `"bus_stop", "pedestrian", "busway", "track", "bridleway", "corridor"` to `IGNORE` in `src/cctv/sources/osm.py` and rebuild `camera_roads` + `camera_context`.

### 9. Shared 246×205 offline-placeholder JPEGs pass `is_valid` on first frame
- **Severity**: minor
- **Evidence**: In `data/silver/frames.parquet`, cams 432 and 1804 share an identical 246×205 JPEG (`pixel_hash=d076147e3a2683d9bcc11139`, 17 and 16 repeats during the 27 Aug morning outage). `silver_frames.py:57-60` only checks `format == "png"` or `white_frac >= 0.90`, so the first frame per camera is `is_valid=True` (both `sun_elev < 0`, so `is_daylight=False` and zero thesis impact, but `valid_frames` is off by 1 each).
- **Suggested fix**: Flag any non-blank `pixel_hash` appearing on >1 camera as `blank` (placeholder) in `silver_frames.py`.

### 10. Fragile `(camera_id, ts)` joins if `duplicate_ts` or `bad_name` ever occur
- **Severity**: minor
- **Evidence**: `silver_detections.py:71`, `silver_boxes_enriched.py:59`, `silver_context.py:86`, and `gold.py:46,53` join solely on `["camera_id", "ts"]`. Safe on the current 61,319 files (verified: 0 `bad_name`, 0 `duplicate_ts`), but a synthetic test confirms 1 `duplicate_ts` pair + 2 `NaT` rows multiply 4 rows into 8 in `gold.py:53`. Also `silver_context.py:94` crashes on filenames without `_YYYYMMDD_HHMMSS` when `frames.parquet` is absent.
- **Suggested fix**: Deduplicate `frame_context` on `["camera_id", "ts"]` (dropping `NaT`), pass `validate="many_to_one"` to merges in `gold.py` and `silver_boxes_enriched.py`, and use `images.parse_filename()` in `silver_context.py:94`.

### 11. Import-time path constants & Windows `cmd` trailing-space example
- **Severity**: minor
- **Evidence**: `bronze_images.py:14`, `silver_frames.py:23-24`, `silver_detections.py:19-20`, `silver_boxes_enriched.py:18-20`, and `gold.py:16-20` bind `config.*` paths at import time (breaking `monkeypatch.setattr(config, "SILVER", ...)` in tests). Also `flows/pipeline.py:7` `set CCTV_DATA=data_slice & ...` sets a trailing space in `CCTV_DATA` under Windows `cmd.exe`.
- **Suggested fix**: Resolve `config.*` paths inside functions (like `silver_context.py`), and write `set "CCTV_DATA=data_slice"&` in `flows/pipeline.py:7`.

### 12. `rail_frequency.parquet` overcounts overlapping GTFS trip variants
- **Severity**: minor
- **Evidence**: `src/cctv/sources/gtfs.py:82-115` sums `frequencies.txt` across all trips on a line; Namtang GTFS assigns identical full headways to 8 overlapping MRT Blue trip variants (full + short-turn), producing **91 trains/hr** at Tao Poon/Tha Phra and **70/hr** on BTS Sukhumvit. Optional table, so no thesis impact unless used as a control.
- **Suggested fix**: Document or deduplicate overlapping trip patterns per `(stop_id, line, direction_id)` before summing.

## Checked and Found Fine
- **Timestamps & timezones**: Naive `datetime64[ns]` Asia/Bangkok across all tables; `silver_frames.py:40` applies `ZoneInfo("Asia/Bangkok")` properly for `astral` sun elevation.
- **Join key dtypes & CSV encoding**: `camera_id` (`int64`), `gauge_id` (`int64` in both `camera_gauge` and `rain_5min`), and `ts` (`datetime64[ns]`) align cleanly; `reference/cctv_info.csv` has no BOM.
- **Image decoding & Windows paths**: `images.py` decodes raw bytes via `cv2.imdecode` (safe on Thai paths/`cctv_images(1)`), ignores HTML trailers via `pixel_hash`, and flags all 504 mislabelled 400×266 PNGs.
- **Full-dataset filenames (61,319 files)**: 0 non-`.jpg`, 0 `bad_name`, 0 `duplicate_ts`, 0 `out_of_range`; all 584 `frozen` frames in `data/silver/frames.parquet` are consecutive duplicates (cam 395's 12:01 midnight scene is caught).
- **Gold camera aggregation & DuckDB**: `camera_summary()` sums `n_taxis`/`n_cars` per camera over `in_thesis` frames with static excluded, returns `NaN` when `cars == 0`, preserves equal camera weight (1 row/camera), and `data_slice/gold/cctv.duckdb` matches all 4 Parquets.
- **Prefect flow DAG (`flows/pipeline.py`)**: Task dependencies are acyclic and complete (`gold` waits on `boxes` and `context`; `context` waits on `sources` and `frames`).
- **Sources & tests**: 191 rail stops / 176 complexes / 36-24-40 bands (35 BTS/MRT, 33 no ARL/Gold) verified; `osm.distance()` point-to-segment projection math is exact; `attach_rain()` DuckDB `ASOF LEFT JOIN` with 10-min window and gauge-2 fallback behaves as specified; 90 downloaded rain HTMLs parsed cleanly (25,920 rows, 0 errors); `overture` places (170,286 rows, 0 nulls in `camera_places`) and all 14 pytest tests pass.
