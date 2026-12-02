# Thesis

**Do Bangkok CCTV locations near a BTS/MRT station show a different taxi share than locations far from one?**

The direction of the difference is not assumed. The user confirmed this objective on 28 Nov 2026 and kept it for the 2 Dec 2026 restart.

## Definitions (carried over from the 28 Nov design interview)

| Term | Meaning |
|---|---|
| Taxi share (per camera) | taxis ÷ (taxis + other passenger cars), summed over the camera's eligible frames. Buses, trucks and motorcycles are excluded. Vans and uncertain cases are counted and reported, never silently treated as "not taxi". |
| Distance | Straight-line (haversine) distance from the camera to the nearest rail station. Keep the unrounded value. |
| Rail station | A stop on any of the 10 city rail lines: BTS Sukhumvit, Silom and Gold, MRT Blue, Purple, Yellow and Pink, the Airport Rail Link, and SRT Dark Red and Light Red. The user decided on 2 Dec 2026 to include the Airport Rail Link. This gives 36 near, 24 middle and 40 far cameras. |
| Near / middle / far | Near is 0–500 m. Middle is over 500 m up to 1,000 m and is descriptive only. Far is over 1,000 m. |
| Primary comparison | Mean camera-level taxi share, near minus far, with **equal weight per camera**. There is no pooled-detection secondary comparison. |
| Uncertainty | Cameras closer than 200 m form one site. Use a site-cluster bootstrap. |
| Comparable conditions | The primary comparison uses daylight and dry frames. All-condition data is kept, flagged, for sensitivity checks. |

## Data

- Course dataset: 100 BMA cameras, about 61k images, Tue 25 to Mon 31 Aug 2026, one image every ~10 minutes from about 06:00 to 21:00.
  - Images are in `E:\CEDT\4_Y2T1\cctv_images(1)\cctv_images\<camera_id>\`.
  - Filenames follow `<camera_id>_<name>_<name>_<YYYYMMDD>_<HHMMSS>.jpg`.
- Camera metadata: `data/bronze/cctv_info.csv` (ID, Thai and English names, latitude/longitude, image count).

## Prior evidence (v1, archived; preliminary, not a result)

This comes from a stratified sample of 4,000 daylight, dry frames using HSV colour rules for taxis (`archive/reports/thesis_results_sample4000.md`). Near cameras had about 2.9% taxi share and far cameras about 1.4%. The camera-level Spearman correlation between distance and share was −0.28. The HSV taxi rule was never validated against human labels.

## Known data traps (verified in v1, see `archive/brainstorm/VERDICT.md`)

- Every JPEG has an HTML page appended after the end-of-image marker, so file-hash de-duplication fails. Hash the decoded pixels instead.
- 504 `.jpg` files are really 400×266 blank white PNGs, all between 07:00 and 08:59.
- 21 cameras have frozen runs of identical frames. For example, the camera 395 file labelled 12:01 is really a midnight scene.
- 27 Aug has a fleet-wide morning outage before 07:00.
- 24 of the 100 cameras have no overlay clock, and some burned-in clocks are offset from the filename by up to about 8 minutes.
- Rain fell in daylight on 28, 29, 30 and 31 Aug.

## Open for the restart

- How taxis are identified (HSV colour rule, a fine-tuned crop classifier, or both) and how that is validated.
- Which extra API or scraped sources best support or test the thesis (brainstorm in `brainstorm/api_sources/`).
