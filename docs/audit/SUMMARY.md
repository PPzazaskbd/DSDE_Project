# Audit summary (3 Gemini 4 Neon auditors, 2 Dec 2026)

Reports: `neon_data.md` (images), `neon_code.md` (code), `neon_design.md` (design and course). Detection itself is sound. Every fix below is in steps after YOLO, so the 61k-frame run continues unchanged.

## Confirmed by two or more auditors
| Finding | Evidence | Fix |
|---|---|---|
| Same vehicle boxed as car and bus or truck | 5 to 11% of eligible cars are double-counted. 12 of 12 inspected pairs have IoU 0.97 to 1.00. | Merge boxes across classes in silver at IoU 0.7 or above. Keep every class the merged box was given. |
| Buses and trucks inside the car denominator | 20% of eligible boxes. 19 of 24 inspected are real buses or trucks. | Denominator follows the THESIS.md definition. See decision D2. |
| The 4x median-area "big" filter drops normal cars | 9 to 16% of foreground cars, including taxis. It ignores perspective. | Remove the filter. Class plus merge handles buses. |
| Colour rule misses two-tone yellow and green taxis | 4 to 14% of taxis per camera are missed. | Score yellow plus green together. |
| The static flag uses an 8 px grid | It splits a parked car across two cells, and the threshold depends on box size. It flags 0 of 957 boxes in camera 177's taxi rank. | Static means an IoU of 0.5 or more with boxes in at least 25% of the camera-day's valid frames. |

## Single-auditor findings, verified or plausible
- **Camera 177 is a real taxi rank.** It sits 116 m from Mo Chit, and 72 of 72 inspected yellow and green boxes were taxis. That makes it a confounder to report, not a bug.
- **The colour rule has bigger failures.** Pink taxis often fall in the red range: 15 of 24 red-car boxes were pink taxis. Blue taxis are not counted. Orange matches were 7 of 7 false positives (a BMTA bus and a road barrier). On one desaturated camera (camera 18) the rule finds almost nothing. This is decision D1.
- **The `stale_night` rule never fires.** The threshold is 40, but the mean brightness of night frames is 96.7. Make the rule camera-relative.
- **Some corrupt frames pass as valid.** There are 33 test cards at 246×205 and 7 neon-green frames, plus 11 grey-wash frames that are low-contrast H.264 artefacts. Add rules for each.
- **Twilight frames count as daylight.** With the sun at 0° to 3°, 1,710 frames are dark with headlights on. Use a sun elevation of 6° or more for daylight.
- **Missing rain makes `in_thesis` null.** Set it to explicit False.
- **The skip logic leaves stale outputs.** `silver_boxes_enriched` skips itself even when new detection shards exist. Rerun cheap steps every time.
- **The median area includes night and static boxes.** This becomes moot once the big filter is removed.
- **Boxes under 6 px get no colour reading.** Flag them as `too_small` and leave them out of both the numerator and the denominator.
- **OSM nearest-road matching picks non-roads.** It picked `bus_stop`, `pedestrian` and `busway` for 3 cameras. Exclude those tags.
- **Two pieces are not implemented yet.** Q16 station entrances and the Q20 `--force` flag.

## Analysis-stage risks (not data engineering, but they shape the dashboard)
- **Confounding.** Near cameras have about twice the place density within 500 m, with a median of 486 places near versus 229 far. 53% of near cameras face primary roads, against 15% of far cameras.
- **Site clustering.** The 36 near cameras sit at 25 sites and the 40 far cameras at 32 sites. Use a site-cluster bootstrap.
- **Weak time coverage.** The 27 Aug outage runs past 08:40, and both weekend days had storms.
- **Missing course deliverables.** Data science, dashboard, insights, video and slides are all still to do.
