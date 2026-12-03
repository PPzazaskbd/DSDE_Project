# Team work briefs

Use one shared artifact snapshot. `artifacts.json` identifies the supplied files and hashes. Keep raw images, model weights, and large generated tables out of Git; commit code, findings, small summary tables, and figures. Treat existing EDA conclusions as earlier work to inspect, not findings you have independently reproduced.

## กร: EDA of the course-provided dataset only

Inputs: original course images and `reference/cctv_info.csv`. Derived image quality measurements are in scope. External rail, rain, OSM, and Overture data are outside this task.

Check camera and date coverage, missing time intervals, image formats and dimensions, decoding failures, duplicates/frozen frames, blank/test-card frames, brightness, and representative examples. Distinguish raw coverage from valid-frame coverage. Keep the timestamp convention explicit: Asia/Bangkok local time.

Return a reproducible script or notebook, a short findings document, small summary tables, and figures. Existing helpers in `src/cctv/images.py` and `src/cctv/silver_frames.py` are available, but the existing gold EDA includes external enrichment and does not itself satisfy this source-only scope. Do not claim unique-vehicle counts from periodic snapshots.

## ภีม: inspect and validate the Parquet tables

Extract `parquet_analysis.zip` into the repo root. Start by documenting each table's row meaning, types, candidate keys, and filters. Determine join cardinality before joining tables.

| Table | Expected row meaning / starting key |
| --- | --- |
| `data/silver/frames.parquet` | Frame; `camera_id`, `ts` |
| `data/silver/detections/camera_*.parquet` | Raw detection box; many rows per frame |
| `data/silver/boxes.parquet` | Merged vehicle box; check uniqueness of `box_id` |
| `data/silver/taxi_scores.parquet` | Classifier score; check uniqueness of `box_id` |
| `data/silver/camera_context.parquet` | Camera context; `camera_id` |
| `data/gold/frame_counts.parquet` | Frame counts; `camera_id`, `ts` |
| `data/gold/camera_hour.parquet` | Inspect actual columns to establish its camera/time grain |
| `data/gold/camera_summary.parquet` | Camera summary; `camera_id` |
| `data/gold/data_quality.parquet` | Inspect actual columns to establish its summary grain |

Check missingness, duplicates, unmatched keys, timestamp coverage, count bounds, zero denominators, probability bounds, model-versus-rule score coverage, and consistency between box counts and gold aggregates. Avoid multiplying frame counts when joining frames to multiple boxes. Distinguish zero detections from missing or invalid frames.

Return a data dictionary, executable validation code/queries, an issue list with examples, and small approved summary tables for ม่อน. Document which snapshot/model/threshold produced them. The source images are unnecessary for ordinary table checks. Any image-path fields may still point to the sender's machine and need rebuilding before opening images or rescoring.

## ม่อน: visualize validated summaries

Coordinate with ภีม on table meaning and approved summaries. Start coverage and quality figures alongside กร's EDA; wait for validated taxi definitions and counts before plotting taxi findings.

Suggested figures: camera/time coverage, invalid-frame reasons, vehicle volume by time, camera-level taxi-share distribution, and near/far comparisons after confirming the study filters. External-enrichment figures belong to the thesis analysis, outside กร's source-only task. Every figure should state its units, time/filter scope, denominator, and whether it pools vehicles or weights cameras equally.

Return plotting code, figures, backing summary tables, and a short caption per figure. Use `analysis/eda_gold.py` and `docs/eda/EDA.md` as existing work to review and extend. Do not interpret an observational near/far association as a causal rail effect.

## บูม: define the embedding task before implementation

The chat mentions “embed,” but its intended output is not specified. If this means image embeddings, agree whether the purpose is crop similarity search, clustering/error inspection, or another requirement, and whether inputs are full frames or individual vehicle crops. If it means embedding a chart/app into the presentation or site, agree on that deliverable instead.

For image embeddings, return extraction code, the model/version and preprocessing, an ID-to-vector mapping keyed by `crop_id` or `box_id`, vector dimensions/dtype, storage link, and an example demonstrating the agreed use. Keep evaluation sites separate if embeddings are used to train or select a predictive model. Do not treat unsupervised cluster labels as verified taxi labels.

## Integration

กร and ภีม can start in parallel. ม่อน can begin with coverage figures and add model-dependent plots after validation. Fine-tuning can proceed independently using the frozen split, but a replacement model changes downstream taxi counts: regenerate scores and aggregates and rerun the relevant validation before replacing shared results.
