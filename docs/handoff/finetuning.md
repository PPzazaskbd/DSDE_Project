# Taxi model fine-tuning handoff

This guide explains how to restore the taxi crop classifier workspace, reproduce or build on the saved baseline, and return your results to the team.

## 1. Task and current pipeline

Your goal is to improve the current vehicle crop classifier and evaluate any changes against the fixed baseline split.

The pipeline runs in two stages:

`CCTV frame -> YOLO vehicle detection -> vehicle crop -> binary taxi classifier`

It does **not** directly detect taxi bounding boxes; switching to a direct taxi detector would require a separate bounding-box annotation task.

- **Code:** Training and scoring live in `src/cctv/taxi_classifier.py`.
- **GPU requirement:** Prediction uses CUDA device `0`, including the evaluation at the end of training. These commands currently require a working CUDA GPU and matching PyTorch build; there is no CPU-device option in the CLI.
- **Models:** Vehicle detector `yolo26m.pt` and base classifier `yolo26s-cls.pt`.
- **Input preprocessing:** Crops come from `model_crop()` with a 15% bounding-box margin and classifier image size `128`.
  - **Do not train on labeling sheets or outlined display crops**—they use different preprocessing.
- **Labels and classes:** Human labels in `reference/taxi_labels.csv` override AI labels in `reference/taxi_labels_ai.csv`.
  - Positive class (`taxi`): `taxi`
  - Negative class (`not_taxi`): `car`, `other`, `bad`
  - Excluded: `unsure`
- **Data caveats:**
  - AI labels are pre-labels, not independently verified ground truth.
  - Candidate selection oversamples colourful vehicles, so held-out crop metrics do not directly measure population taxi prevalence or full-frame detector recall.

## 2. Saved baseline

Out of **1,600** candidates, **1,514** labeled rows are usable for training and evaluation after the current label merge and exclusion rules.

| Split | Crops | `taxi` | `not_taxi` | Recorded metrics (threshold `0.5`) |
| --- | ---: | ---: | ---: | --- |
| Train | 929 | 354 | 575 | — |
| Validation | 270 | 121 | 149 | F1: `0.9134` |
| Test | 315 | 121 | 194 | Precision: `0.8413`, Recall: `0.8760`, F1: `0.8583` |

**Baseline caveats to keep in mind:**
- **Threshold difference (`0.5` vs `0.63`):** The metrics above use the evaluator's default probability threshold of `0.5`, whereas the downstream pipeline uses a separately saved threshold of `0.63`. Do not present the report metrics as evaluation at `0.63`.
- **Unlocated `0.94` F1 run:** The team chat supplied for this handoff mentions F1 `0.94`, but its run artifacts have not been located. It is **not** the recorded baseline for this handoff.

**Reference files in the repo:**
- `docs/results/classifier_report.json` — saved validation and test metrics
- `docs/results/classifier_threshold.json` — saved downstream probability threshold (`0.63`)
- `docs/handoff/baseline_args.yaml` — observed training arguments with portable paths (reference only; the Python trainer is the executable entry point and does not automatically load this YAML)
- `docs/handoff/baseline_results.csv` — per-epoch baseline training results

### Site-based split and leakage prevention

Cameras linked by distances under `200 m` are grouped into sites. `reference/taxi_split.csv` freezes the actual crop/site assignments and was verified against all 1,514 existing classifier crop-folder images.

- The trainer currently regenerates split assignments deterministically from the input files, and the handoff helper checks that they match the frozen manifest.
- **Comparable baseline runs:** Do not modify the candidate or label files.
- **Adding new labels later:** Explicitly preserve the existing test sites and update the split handling before training.

## 3. Files to obtain outside Git

Three sets of files live outside Git and must be obtained separately:

1. **Original course CCTV images** (required)
   - Keep camera-ID folders and original filenames intact, then point `CCTV_DATASET` to their parent folder.
   - No source images are included in the ZIP archives.
2. **`finetuning.zip`** (required for training and baseline validation)
   - Contains the base detector and classifier (`models/`), trained `best.pt` and `last.pt`, runtime report, and threshold (`data/`).
   - Extract into the repository root.
3. **`parquet_analysis.zip`** (optional for classifier training; required for full scoring and downstream analysis)
   - Contains detection shards, silver tables, gold tables, and the gold DuckDB database.
   - Extract into the repository root.

**Transfer status and hash verification:**
- The sender has prepared both ZIPs under the ignored `handoff_artifacts/` directory and still needs to upload them and provide access.
- `docs/handoff/artifacts.json` records archive and member SHA-256 hashes and sizes; its download URLs are intentionally unset until real shared links exist.
- Before extracting a received archive into your intended checkout, verify its hash against `docs/handoff/artifacts.json`:
  ```powershell
  Get-FileHash ./finetuning.zip -Algorithm SHA256
  ```
  (Run the same check for `parquet_analysis.zip` if you use it.)

## 4. Restore and validate

Complete the root README setup and extract `finetuning.zip` first. Then run these commands in PowerShell from the repository root (update `CCTV_DATASET` to your local image directory):

```powershell
$env:PYTHONPATH = "$PWD/src"
$env:CCTV_DATASET = 'D:/datasets/cctv_images'
# Leave CCTV_DATA unset to use this checkout's data/ directory.
.venv\Scripts\python.exe tools/prepare_finetuning.py
.venv\Scripts\python.exe tools/prepare_finetuning.py --check
```

- `tools/prepare_finetuning.py` rebuilds `data/labels/candidates.csv` from the portable reference metadata using your dataset location, restores the saved threshold to `data/classifier/threshold.json`, and checks source-image existence, regenerated split assignments, and the baseline checkpoint hash.
- `--check` validates the same state without writing any files.
- Neither command trains a model.
- Keep `CCTV_DATA` unset for these default instructions; if you use a custom data root, it must contain the corresponding extracted artifacts.

## 5. Train and score

### Train the classifier

The existing trainer starts from the base classifier (`models/yolo26s-cls.pt`), trains for up to `40` epochs (`batch=64`, `seed=13`, `patience=10`), and evaluates validation and test crops at threshold `0.5`:

```powershell
.venv\Scripts\python.exe -m cctv.taxi_classifier train
```

Before running or modifying training:

- **Back up the received baseline first:** Copy `data/classifier/runs/taxi/` and `data/classifier/report.json` to a separate ignored backup directory. Training rebuilds crop folders and uses `exist_ok=True` with the same run name, so it can overwrite the baseline run.
- **Reproducibility on GPU:** GPU training can vary even with recorded seeds; exact metric equality is not guaranteed.
- **Fine-tuning from `best.pt`:** The current `train` command starts from `models/yolo26s-cls.pt`, not the received `best.pt`. To initialize a new experiment from the trained checkpoint, edit the training model initialization, use a new run name/directory, and keep experiment settings and outputs together.
- **Resuming interrupted runs:** Resuming requires a checkpoint that contains training state; do not assume the completed run's `last.pt` can resume its optimizer state.

### Score the full dataset

Full scoring uses the current checkpoint and requires `data/silver/detections/camera_*.parquet`, `data/silver/frames.parquet`, and the original source images.

1. **Rebuild frame paths for your machine first:** The supplied `frames.parquet` contains the sender's absolute image paths. Before scoring on another machine, rebuild the bronze image inventory and silver frame table for your `CCTV_DATASET`:
   ```powershell
   .venv\Scripts\python.exe -c "from cctv import steps; steps.bronze_images(force=True); steps.silver_frames(force=True)"
   ```
   Use the same course dataset so the shared detection keys still match. This scans the images without rerunning vehicle detection.
2. **Run scoring:**
   ```powershell
   .venv\Scripts\python.exe -m cctv.taxi_classifier score
   ```
   This overwrites `data/silver/taxi_scores.parquet` with `box_id` and `taxi_prob`. Preserve the existing `box_id` construction and preprocessing.
3. **Choose the threshold and update downstream tables:** Existing downstream results are tied to the old model and threshold. Choose any new threshold using validation data and save it in `data/classifier/threshold.json` (format: `{"threshold": 0.63}`), then evaluate the chosen setting once on the untouched test sites. After intentionally replacing scores and the threshold, rebuild enriched boxes and gold tables in a new Python process:
   ```powershell
   .venv\Scripts\python.exe -c "from cctv import steps; steps.silver_boxes_enriched(force=True); steps.gold(force=True)"
   ```
   This uses the context tables from `parquet_analysis.zip` and overwrites the existing enriched boxes and gold outputs. Revalidate the resulting counts before sharing replacement results.

## 6. Return to the team

When handing back a trained model, include:

- [ ] Checkpoint link and SHA-256 hash
- [ ] Code/config commit
- [ ] Frozen split manifest, its SHA-256 hash, and the commit containing it (use a new manifest filename if the split intentionally changes)
- [ ] Training arguments and environment
- [ ] Precision, recall, F1, confusion counts, and threshold
- [ ] Human-reviewed false positives/negatives
- [ ] Compatible scoring output (`box_id` and `taxi_prob` in `data/silver/taxi_scores.parquet`)

**Evaluation and handback rules:**
- Choose experiments using validation data and keep final test evaluation separate.
- Explain any difference between crop-classification quality, full detection quality, and the accuracy of resulting taxi-share estimates.
- If you plan to train a direct detector instead, agree on bounding-box labels and detection evaluation with the team before changing the integration.
