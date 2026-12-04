# Bangkok CCTV taxi analysis

Course project investigating whether taxi share differs between Bangkok camera locations near and far from rail stations. See [THESIS.md](THESIS.md) for the study definitions and [DE_DECISIONS.md](DE_DECISIONS.md) for decisions.

## Team handoff

- [Fine-tuning handoff](docs/handoff/finetuning.md): model, dataset, baseline, setup, commands, and expected outputs.
- [Team work briefs](docs/handoff/team_tasks.md): source-only EDA, Parquet checks, visualization, and embeddings.
- [Artifact manifest](docs/handoff/artifacts.json): shared ZIP contents, sizes, and SHA-256 checksums. Download URLs are pending; obtain the archives from the sender.
- [Current EDA](docs/eda/EDA.md) and [initial study results](docs/results/near_far_first_look.md).
- [Course source-image EDA](docs/eda/source_image_eda.md): reproducible coverage, image-quality, and brightness checks using only course images and camera metadata.

## Setup (PowerShell)

The recorded environment is Windows, Python 3.13.5, PyTorch 2.11.0+cu128, and torchvision 0.26.0+cu128. The current model prediction functions use CUDA device 0. A clean installation on a second computer has not been verified.

```powershell
git clone https://github.com/PPzazaskbd/DSDE_Project.git
cd DSDE_Project
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "$PWD/src"
$env:CCTV_DATASET = 'D:/datasets/cctv_images' # contains the camera-ID folders
```

Adjust the dataset location for your machine. Install a matching PyTorch build if your hardware requires another one; record any environment changes. Direct dependency versions are in `requirements.txt`; [environment.json](docs/handoff/environment.json) records the observed environment, including PyTorch.

Extract `finetuning.zip` into the repository root, obtain the original course images, then follow the [fine-tuning handoff](docs/handoff/finetuning.md). Analysts can extract `parquet_analysis.zip` into the repository root instead; reading the existing tables does not require model training or a GPU.

## Code map

| Path | Purpose |
| --- | --- |
| `src/cctv/` | Image quality checks, detections, taxi classifier, enrichment, and aggregation |
| `flows/pipeline.py` | Prefect pipeline |
| `analysis/eda_gold.py` | Existing EDA using processed and externally enriched data |
| `reference/` | Small versioned metadata, labels, portable candidates, and baseline split |
| `tests/` | Automated checks; run `.venv\Scripts\python.exe -m pytest` |

`data/`, `models/`, `.venv/`, and `handoff_artifacts/` stay outside Git. Paths in the shared Parquet tables may refer to the sender's machine; see the team briefs before using them to open images. Times in pipeline tables are naive Asia/Bangkok local times.

The complete pipeline is available through `.venv\Scripts\python.exe flows/pipeline.py`. Read the handoff first: source steps access the network, several tables are rebuilt on each run, and existing detection shards are reused. Model training is a separate manual step. Missing classifier weights or scores can cause the pipeline to use its colour-rule fallback.
