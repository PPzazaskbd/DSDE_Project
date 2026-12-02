# Thesis

**Do Bangkok CCTV locations near a rail station show a different taxi share than locations far from one?**

The direction of the difference is not assumed. The user confirmed this objective on 28 Nov 2026 and kept it for the 2 Dec 2026 restart. Every decision referred to below is logged in `DE_DECISIONS.md`.

## Definitions

| Term | Meaning |
|---|---|
| Taxi | A box the crop classifier scores at 0.63 or higher (D1, D4). The classifier was trained on 1,552 crops labelled by Gemini 4 Neon plus 192 labelled by the user, with the user's labels overriding. Its F1 on held-out sites is 0.86. |
| Passenger car | A YOLO "car" after duplicate boxes are merged, plus any bus or truck box the classifier calls a taxi (D2). Buses, trucks and motorcycles are otherwise excluded. |
| Taxi share (per camera) | taxis ÷ passenger cars, summed over the camera's thesis frames. Only cars at least 14 px on each side count (D4). Static boxes, meaning taxi ranks and parked cars, are included (D3). |
| Thesis frame | A valid frame with the sun at least 6° up, and 0 mm of rain in the trailing hour at the nearest BMA rain gauge (Q13, Q17). |
| Distance | Straight-line distance from the camera to the nearest GTFS rail stop, unrounded (Q16). |
| Rail station | A stop on any of the 10 city rail lines: BTS Sukhumvit, Silom and Gold, MRT Blue, Purple, Yellow and Pink, the Airport Rail Link, and SRT Dark Red and Light Red (Q22). |
| Near / middle / far | Near is 0 to 500 m. Middle is over 500 m up to 1,000 m and is descriptive only. Far is over 1,000 m. That gives 36 near, 24 middle and 40 far cameras. |
| Primary comparison | Mean camera-level taxi share, near minus far, with equal weight per camera. |
| Uncertainty | Cameras closer than 200 m to each other form one site, giving 79 sites. The interval comes from a site-cluster bootstrap. |
| Sensitivity checks | Static boxes excluded; BTS/MRT lines only (35 near); without the ARL and the Gold Line (33 near); colour-rule taxis; all daylight frames including wet ones. |

## Current result (2 Dec 2026, `docs/results/near_far_first_look.md`)

| | Near | Far | Near − far | 95% CI |
|---|---|---|---|---|
| Primary (static included) | 12.9% | 10.7% | +2.2 pt | −1.3 to +6.8 |
| Static excluded | 11.7% | 11.2% | +0.5 pt | −2.1 to +3.1 |

No confounder adjustment has been made yet. Near cameras have about twice the place density and more primary roads, so the data science stage adjusts for these using `data/silver/camera_context.parquet`.

## Data
- Course dataset: 100 BMA cameras, 61,319 images, Tue 25 to Mon 31 Aug 2026, about every 10 minutes from 06:00 to 21:00.
  - Images are in `E:\CEDT\4_Y2T1\cctv_images(1)\cctv_images\<camera_id>\`.
- Camera metadata: `reference/cctv_info.csv`.
- Extra sources:
  - Namtang GTFS (rail and other transit)
  - BMA rain gauges (the scraped source)
  - Overture places
  - OSM roads
  Details are in `docs/tasks/sources_report.md`.

## Known data traps (handled in the pipeline)
- Every JPEG has an HTML page appended after the image data. The pipeline hashes decoded pixels instead of file bytes.
- 504 blank white PNGs are saved with a `.jpg` name.
- 553 frozen frames, including camera 395's "noon" file that is really a midnight scene.
- 33 test cards and 23 corrupt frames: neon-green or grey-wash.
- Rain fell in daylight on 28 to 31 Aug.
- 4 cameras have the placeholder name "connect BMAcctv".

## Earlier evidence (v1, archived)
v1 used an unvalidated colour rule and found 2.9% near against 1.4% far. On held-out sites the colour rule reaches only F1 0.27, and it undercounts taxis by about 2.5×. That is why the restart moved to a classifier.
