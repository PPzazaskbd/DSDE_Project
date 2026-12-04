# Course CCTV source-image EDA

This source-only pass uses the supplied camera folders and `reference/cctv_info.csv`. All filename timestamps are naive **Asia/Bangkok local time**; no rail, weather, OSM, Overture, or vehicle-classification data is used.

## Reproduce

From the repository root, with the project dependencies installed:

```powershell
$env:PYTHONPATH = "$PWD\src"
python analysis\eda_course_images.py --dataset data\cctv_images --camera-info reference\cctv_info.csv --output docs\eda\source_images --workers 8
```

The script inspects every file in every numeric camera-ID folder, decodes image bytes by content (not extension), calculates image measurements, and applies the existing first-match validity rules from `src/cctv/silver_frames.py`. It rewrites the summary CSVs and figures in `docs/eda/source_images/`. Frozen-frame hashes are computed from decoded pixels, so appended HTML trailers do not affect them.

## Findings

- The source contains **61,319 files from 100 cameras**, covering 25–31 August 2026. Per-camera raw counts range from 604 to 631; counts match the `image_count` values in the camera catalog exactly. Every file has a parseable in-range timestamp and decoded successfully.
- **60,206 frames (98.18%) are valid** under the existing pipeline rules; 1,113 are marked invalid: 553 frozen repeats, 504 blank frames, 33 test cards, and 23 corrupt frames. The first matching rule is the assigned reason. There are no unreadable files, malformed timestamps, out-of-range timestamps, or duplicate camera/timestamp pairs.
- All 61,319 files use the `.jpg` extension, but content sniffing finds **60,815 JPEGs and 504 PNGs**. Decoded dimensions are 352×288 (60,174), 348×261 (608), 400×266 (504 blank PNGs), and 246×205 (33 test cards).
- Daily raw and valid coverage is:

  | Bangkok-local date | Raw files | Valid frames |
  | --- | ---: | ---: |
  | 2026-08-25 | 8,937 | 8,824 |
  | 2026-08-26 | 8,953 | 8,720 |
  | 2026-08-27 | 7,438 | 7,229 |
  | 2026-08-28 | 9,015 | 8,806 |
  | 2026-08-29 | 8,964 | 8,830 |
  | 2026-08-30 | 9,002 | 8,884 |
  | 2026-08-31 | 9,010 | 8,913 |

  The conspicuous fleet-wide shortfall is on 27 August. Same-date consecutive gaps longer than 15 minutes number 332, with the longest about 95 minutes that morning. This count excludes routine overnight gaps; those remain listed in `gap_events.csv` but are not treated as outages.
- For interval checks, a nominal 10-minute grid is used. Across camera-days there are 966 missing 10-minute slots **between the first and last observed slot of each day**; the total excludes time before the first and after the last observation. `gap_events.csv` records each consecutive same-camera gap over 15 minutes, including the two adjacent filenames.
- Mean grayscale brightness among valid frames is 114.5/255 (median 111.6; 5th–95th percentiles 88.1–146.0). These are descriptive image measurements, not calibrated illumination readings.

## Outputs

- `source_images/camera_coverage.csv`: camera catalog and raw/valid counts, time span, and dates observed.
- `source_images/daily_coverage.csv`: raw and valid camera-day counts and within-span 10-minute slot coverage.
- `source_images/gap_events.csv`: consecutive same-camera gaps over 15 minutes.
- `source_images/image_formats.csv`, `image_dimensions.csv`, `quality_summary.csv`, `brightness_summary.csv`: source format, size, quality, and brightness summaries.
- `source_images/representative_examples.csv`: selected source file for each observed quality status.

Figures show raw camera/date coverage, first-match quality statuses, valid-frame brightness, and representative valid/invalid source images:

![Raw file coverage by camera and Bangkok-local date](source_images/01_camera_date_coverage.png)

![Frame quality status counts](source_images/02_frame_quality.png)

![Brightness distribution for valid frames](source_images/03_valid_brightness.png)

![Representative source frames](source_images/04_representative_frames.png)

This work does not infer taxi counts or unique vehicles from periodic snapshots.
