"""Combine AI (Gemini 4 Neon) batch labels and draw the blind review sample (D1b).

    .venv\\Scripts\\python.exe tools\\merge_ai_labels.py merge     # batch CSVs -> reference/taxi_labels_luna.csv
    .venv\\Scripts\\python.exe tools\\merge_ai_labels.py sample    # 144 crops for the user's blind check
    .venv\\Scripts\\python.exe tools\\merge_ai_labels.py agree     # agreement between Luna and the user

The user labels the sample on the normal labelling page (tools/label_server.py --ids ...) without seeing Luna's
labels, so agreement is not anchored on them.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cctv import config  # noqa: E402

SHEETS = config.DATA / "labels" / "sheets"
LUNA_DIR = config.DATA / "labels" / "ai"  # Gemini 4 Neon batches (Luna failed, see DE_DECISIONS D1b)
LUNA = config.REFERENCE / "taxi_labels_ai.csv"
HUMAN = config.REFERENCE / "taxi_labels.csv"
SAMPLE = config.REFERENCE / "review_sample.csv"
VALID = {"taxi", "car", "other", "bad", "unsure"}


def merge():
    idx = pd.read_csv(SHEETS / "index.csv")
    parts = [pd.read_csv(p) for p in sorted(LUNA_DIR.glob("batch_*.csv"))]
    lab = pd.concat(parts, ignore_index=True)
    lab["label"] = lab.label.str.strip().str.lower()
    bad = lab[~lab.label.isin(VALID)]
    if len(bad):
        print("invalid labels dropped:", bad.label.value_counts().to_dict())
    lab = lab[lab.label.isin(VALID)].merge(idx, on=["sheet", "tile"], how="inner")
    lab = lab.drop_duplicates("crop_id", keep="last")
    missing = set(idx.crop_id) - set(lab.crop_id)
    lab[["crop_id", "label", "confidence", "note"]].to_csv(LUNA, index=False)
    print(f"ai labels: {len(lab)} crops, {len(missing)} still missing; {lab.label.value_counts().to_dict()}")


def sample(n_taxi=72, n_other=72, seed=5):
    lab = pd.read_csv(LUNA)
    human = set(pd.read_csv(HUMAN).crop_id) if HUMAN.exists() else set()
    lab = lab[~lab.crop_id.isin(human)]
    strata = pd.read_csv(config.DATA / "labels" / "candidates.csv")[["crop_id", "stratum"]]
    lab = lab.merge(strata, on="crop_id")
    t = lab[lab.label == "taxi"].sample(min(n_taxi, (lab.label == "taxi").sum()), random_state=seed)
    non = lab[lab.label != "taxi"]
    # half the non-taxi sample from colourful crops: red/pink/yellow private cars are the hard negatives
    col = non[non.stratum != "plain"].sample(n_other // 2, random_state=seed)
    o = pd.concat([col, non[non.stratum == "plain"].sample(n_other - len(col), random_state=seed)])
    s = pd.concat([t, o]).sample(frac=1, random_state=seed)[["crop_id"]]
    s.to_csv(SAMPLE, index=False)
    print(f"review sample: {len(s)} crops ({len(t)} AI-taxi, {len(o)} other) -> {SAMPLE}")


def agree():
    luna, human = pd.read_csv(LUNA), pd.read_csv(HUMAN)
    m = luna.merge(human, on="crop_id", suffixes=("_ai", "_human"))
    m = m[(m.label_ai != "unsure") & (m.label_human != "unsure")]
    print(f"{len(m)} crops labelled by both (unsure excluded)")
    print("exact label agreement:", round((m.label_ai == m.label_human).mean(), 3))
    lt, ht = m.label_ai.eq("taxi"), m.label_human.eq("taxi")
    print(f"taxi vs not: agreement {round((lt == ht).mean(), 3)}; AI taxi precision "
          f"{round((lt & ht).sum() / max(lt.sum(), 1), 3)}, recall {round((lt & ht).sum() / max(ht.sum(), 1), 3)}")
    print(pd.crosstab(m.label_human, m.label_ai, rownames=["human"], colnames=["ai"]))


if __name__ == "__main__":
    {"merge": merge, "sample": sample, "agree": agree}[sys.argv[1]]()
