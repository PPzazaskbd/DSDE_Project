"""Restore portable training inputs, or check a restored handoff without training.

Run from the repository root after extracting the model bundle:
    python tools/prepare_finetuning.py
    python tools/prepare_finetuning.py --check
Set CCTV_DATASET to the root containing the camera-ID image folders first.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    import pandas as pd
    from cctv import config, taxi_classifier as classifier

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate only; do not write files")
    args = parser.parse_args()

    candidates = pd.read_csv(config.REFERENCE / "taxi_candidates.csv")
    relative_paths = candidates.pop("image_relpath")
    for value in relative_paths:
        p = PurePosixPath(value)
        if p.is_absolute() or ".." in p.parts or ":" in value or "\\" in value:
            raise ValueError(f"Unsafe image path in candidates: {value}")
    candidates["path"] = [str(config.DATASET.joinpath(*PurePosixPath(p).parts)) for p in relative_paths]
    missing = [p for p in candidates.path.unique() if not Path(p).is_file()]
    if missing:
        raise FileNotFoundError(f"{len(missing)} source images missing. Set CCTV_DATASET. First: {missing[0]}")

    threshold_source = ROOT / "docs/results/classifier_threshold.json"
    threshold_target = classifier.WORK / "threshold.json"
    if args.check:
        if not classifier.CANDIDATES.is_file() or not threshold_target.is_file():
            raise FileNotFoundError("Run this script without --check to restore candidates and threshold first")
        restored = pd.read_csv(classifier.CANDIDATES)
        pd.testing.assert_frame_equal(restored[candidates.columns], candidates)
        if json.loads(threshold_target.read_text()) != json.loads(threshold_source.read_text()):
            raise ValueError("Runtime threshold differs from the saved baseline")
    else:
        classifier.CANDIDATES.parent.mkdir(parents=True, exist_ok=True)
        candidates.to_csv(classifier.CANDIDATES, index=False)
        classifier.WORK.mkdir(parents=True, exist_ok=True)
        threshold_target.write_bytes(threshold_source.read_bytes())

    # The current trainer regenerates splits. Fail if it would change the frozen baseline.
    columns = ["crop_id", "camera_id", "site_id", "label", "label_source", "target", "split"]
    expected = pd.read_csv(config.REFERENCE / "taxi_split.csv")
    actual = classifier.assign_splits(classifier.labelled())[columns]
    pd.testing.assert_frame_equal(
        actual.sort_values("crop_id").reset_index(drop=True),
        expected[columns].sort_values("crop_id").reset_index(drop=True),
    )
    if actual.groupby("site_id").split.nunique().max() != 1:
        raise ValueError("Site leakage across splits")

    manifest = json.loads((ROOT / "docs/handoff/artifacts.json").read_text())
    checkpoint = classifier.WORK / "runs/taxi/weights/best.pt"
    record = next(f for f in manifest["bundles"]["finetuning"]["files"]
                  if f["path"] == "data/classifier/runs/taxi/weights/best.pt")
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Extract finetuning.zip into the repo root. Missing: {checkpoint}")
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError("Checkpoint differs from the baseline bundle")
    print(actual.groupby(["split", "target"]).size().to_string())
    print("OK: source image paths, frozen site split, threshold, and checkpoint verified.")
    print("No training or scoring was run.")


if __name__ == "__main__":
    main()
