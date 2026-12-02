# Audit Report: `neon_data` (Data & Real Pixels)

Reviewed `data_slice/` (cams 176–177), all 61,319 frames in `data/silver/frames.parquet`, and the first 10–14 landed shards in `data/silver/detections/`, inspecting raw full frames and crop contact sheets under `docs/audit/scratch_neon_data/`.

## Findings

### 1. [BLOCKER] Duplicate cross-class boxes and buses/trucks pollute `eligible_car`
- **Evidence**: `src/cctv/silver_detections.py:64-65` runs Ultralytics with default class-specific NMS (`agnostic_nms=False`), and `src/cctv/silver_boxes_enriched.py:29,44-48` merges `{"car", "bus", "truck"}` into `eligible_car`. Across 10 landed shards (38,597 daylight non-static `eligible_car`), there are **2,151 overlapping pairs at IoU ≥ 0.5** (**5.6%** of the denominator vs 2.9% of taxis); all 12/12 inspected in `shards_overlaps.png` have IoU 0.97–1.00 on the exact same vehicle (`car+truck` or `bus+truck`). Separately, `bus`+`truck` make up **20.3%** (7,854/38,597) of `eligible_car` vs 8.0% of taxis; visually, **19/24** in `shards_bus_truck_in_eligible.png` are actual box trucks, pickups, songthaews, or BMTA city buses—violating `THESIS.md:11` ("Buses, trucks and motorcycles are excluded").
- **Suggested fix**: Apply class-agnostic NMS (IoU ≥ 0.5, keep highest `conf`) across `FOUR_WHEEL` in `silver_boxes_enriched.py` (no GPU rerun needed). Exclude `bus`/`truck` from `eligible_car` (or separate vans/uncertain cases explicitly rather than folding freight trucks and buses into the denominator).

### 2. [BLOCKER] Flat `is_big` area filter drops 9–15% of normal foreground cars (incl. taxis)
- **Evidence**: `src/cctv/silver_boxes_enriched.py:25,45-47` flags `area > 4.0 * cam_median_area` ignoring `y` perspective. On cameras looking down a road, distant cars pull down `cam_median_area` so every foreground car is rejected: across 10 shards, **2,938 `cls=='car'` boxes** are dropped as `is_big` (cam 176: 268/1,779 = 15%; cam 18: 476/3,176 = 15%; cam 68: 536/4,052 = 13%), with median `y_center = 219 px` vs `105 px` for kept cars. In `cam176_big.png`, **15/24** dropped boxes are ordinary sedans/SUVs (including a pink taxi), and `shards_sample_frames.png` shows foreground sedans and a green-yellow taxi (cam 36) dropped. Dropped foreground cars have a **3.44%** colour-rule taxi share vs **2.67%** for kept cars, biasing measured taxi share downward.
- **Suggested fix**: Model expected car area as a function of `y_center` per camera (e.g., linear/quantile fit on `cls=='car'`) and flag `is_big` only on large positive residuals, or restrict `is_big` to `bus`/`truck`.

### 3. [BLOCKER] HSV colour rule misses ~half of real taxis and collapses on hazy/desaturated cameras
- **Evidence**: `src/cctv/silver_detections.py:24-31` & `src/cctv/silver_boxes_enriched.py:23-24,50-55`:
  - **Pink→red spillover**: `pink` stops at `H=168`; in `shards_red_cars.png`, **15/24 (63%)** of `is_red_car` boxes are bright pink taxis. Across 14 shards, `is_red_car` (+332) is 30% of all detected taxis (1,121); cam 177 has 324 `is_red_car` vs only 16 `pink` taxis.
  - **Split green-yellow**: checking `max(f_h) >= 0.22` instead of `f_yellow + f_green >= 0.22` misses +86 boxes across 14 shards (+88 on cam 177).
  - **Blue taxis & diagonal crops**: in `cam177_nontaxi_cars.png`, **11/24 (46%)** of "non-taxi" cars are real taxis (3 blue, 4 pink/red, 3 yellow-green, 1 orange-red); `f_blue` is computed but unused.
  - **Desaturated lenses**: cams 18, 118–120, 126, 370–371 have median daylight `saturation` 11.7–16.3 (`audit_low_sat_cams.png`), so fixed `S >= 90` kills recall (cam 18 gets 4/2,924 = **0.1%** taxis).
  - **Orange & green FPs**: `shards_orange_taxis.png` is **7/7 false positives** (orange BMTA bus double-counted on cam 11 + static plastic barrier on cam 36); `shards_green_taxis.png` has 4/24 FPs (green trucks/awning).
- **Suggested fix**: Use the planned fine-tuned crop classifier (Q9) for the primary thesis metric so blue/pink/green-yellow/desaturated taxis are recovered and green trucks/orange barriers rejected. For the HSV baseline, drop `orange`, sum `f_yellow + f_green`, and report `taxi_share_incl_red` and saturation-stratified sensitivity.

### 4. [MAJOR] Cam 177's 32% taxi share is a real BTS Mo Chit taxi rank, exposing scale-broken `is_static`
- **Evidence**: All **72/72** inspected cam 177 boxes in `cam177_yellow_cluster.png` (24), `cam177_yellow_other.png` (24), and `cam177_green_taxis.png` (24) are **genuine Bangkok taxis**—not a yellow sign, road marking, or lighting artefact. Cam 177 (`TF2-JJ-VP48-02`, 116 m from BTS Mo Chit) faces an active curb-side taxi queue (`x 230–352, y 0–180`), and 11/24 of its "non-taxi" cars are also missed taxis. However, `src/cctv/silver_boxes_enriched.py:26-28,62-71` uses fixed 8-px `(x1,y1,x2,y2)` grid cells: on cam 177 (`45×60 px` boxes), jitter splits detections across cells so **`is_static` = 0** (max `cell_frames=18` < 25% of ~89), while on cam 176 (same footbridge, zoomed out, `12×15 px` boxes) `is_static` flags **76 boxes** (10 taxis) at a distant queue spot occupied by *different* taxis (`cam176_static.png`: yellow, pink, blue). Cam 36's static orange barrier also evades `is_static`.
- **Suggested fix**: Replace 8-px corner-grid hashing with IoU clustering (IoU ≥ 0.6) plus pixel-similarity checks (to separate truly parked objects/signs from rotating taxi queues). Keep cam 177 (real near-station taxi rank) and report median / trimmed-mean sensitivity alongside the unweighted mean.

### 5. [MAJOR] `stale_night` is dead code (0/61,319) and corrupt/test-card frames pass `is_valid=True`
- **Evidence**: `src/cctv/config.py:35` & `src/cctv/silver_frames.py:27-28,57-71`:
  - `DARK_DAY_BRIGHTNESS = 40.0` fires **0 times** across 61,319 frames because auto-gain + streetlamps keep true night frames (`sun_elev < -6`) at mean brightness **96.7** (10th pct **80.3**); cam 395's frozen `00:12` midnight scene has brightness **90.4** (`audit_cam395.png`).
  - **33** `gst-launch-0.10` SMPTE colour-bar test cards (`246×205`, cams 432 & 1804, `audit_246x205.png`): 31 caught only as `frozen`, **2 marked `is_valid=True`**.
  - **7** neon-green corrupted frames (`g - max(r,b) > 40` on >30% of pixels; 6 daylight on cams 32, 500, 913; `audit_high_sat_valid.png`) and **11** H.264 grey-wash smudge frames (`contrast < 16, brightness 124–135`; 10 daylight on cams 169, 206; `audit_low_contrast_valid.png`) pass `is_valid=True`.
- **Suggested fix**: Flag non-camera dimensions (`width < 300`), green-channel corruption (`(G - max(R,B) > 40).mean() > 0.30`), and grey wash (`contrast < 16`) as invalid in `silver_frames.py`. Replace or remove the unreachable `brightness < 40` rule (e.g., use relative per-camera night drop or drop the first frame too when a frozen run originates at night).

### 6. [MINOR] `DAYLIGHT_SUN_ELEV = 0.0` admits dark twilight/headlight frames (0–3°)
- **Evidence**: `src/cctv/config.py:34` & `src/cctv/silver_frames.py:77` admit **1,710** valid frames (3.5% of daylight) with `0° < sun_elev ≤ 3°`. In `audit_twilight_0_to_6deg.png`, frames at `0.8°–2.1°` (cams 18, 124, 136, 1078) are dark evening/dawn scenes with headlights and sodium glare; measured taxi share dips slightly in `(0, 3]` (2.10% vs 2.33% for `> 20°`).
- **Suggested fix**: Raise `DAYLIGHT_SUN_ELEV` to `3.0°` or `6.0°`, or add a `sun_elev > 6°` sensitivity check.

## Checked and Found Fine
- **Blank white PNGs**: all 504 `400×266` PNG placeholders are flagged `blank`; max valid `white_frac` is 0.30 (bright sky, cam 546).
- **Exact frozen runs**: 584 exact repeats across 21 cameras (incl. cam 395's 00:12 freeze) are caught by `pixel_hash`; only 1 near-duplicate consecutive pair exists among 60,231 valid frames (cam 414 at night).
- **Filename timestamps**: all 61,319 files parse cleanly (0 `bad_name`/`out_of_range`/`duplicate_ts`), avoiding broken burned-in clocks (e.g., cam 212 shows `31 Jan 1970`).
- **Yellow & pink precision**: 23/24 yellow and 24/24 pink sampled daylight detections across 7 shards (plus 72/72 yellow/green on cam 177) are genuine Bangkok taxis.
- **Motorcycles & confidence threshold**: motorcycles are cleanly separated as `motorcycle` in `shards_sample_frames.png` and `shards_nontaxi.png` (0 obvious motorcycles-as-cars); `conf >= 0.25` keeps distant cars down to ~11×13 px while filtering noisy `< 0.25` boxes (median 279 vs 926 px²).
