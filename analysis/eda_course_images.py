"""Source-only EDA for the course CCTV image files and camera metadata."""

import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from cctv import bronze_images, config, silver_frames
from cctv.images import read_bgr


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = Path(os.environ.get("CCTV_DATASET", ROOT / "data" / "cctv_images"))
DEFAULT_OUTPUT = ROOT / "docs" / "eda" / "source_images"
CADENCE_MINUTES = 10
GAP_THRESHOLD_MINUTES = 15


def image_files(dataset: Path) -> list[Path]:
    """List direct files in numeric camera folders, in deterministic order."""
    if not dataset.is_dir():
        raise FileNotFoundError(f"CCTV image directory does not exist: {dataset}")
    files = []
    for folder in sorted(dataset.iterdir(), key=lambda p: (not p.name.isdigit(), int(p.name) if p.name.isdigit() else p.name)):
        if folder.is_dir() and folder.name.isdigit():
            files.extend(sorted(path for path in folder.iterdir() if path.is_file()))
    return files


def inspect_images(dataset: Path, workers: int) -> pd.DataFrame:
    files = image_files(dataset)
    if not files:
        raise ValueError(f"No files found in numeric camera folders under {dataset}")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(bronze_images.inspect, files, chunksize=64))
    frames = pd.DataFrame(rows)
    defaults = {
        "decoded": False,
        "format": "unknown",
        "trailer_bytes": 0,
        "width": np.nan,
        "height": np.nan,
        "pixel_hash": pd.NA,
        "brightness": np.nan,
        "contrast": np.nan,
        "sharpness": np.nan,
        "saturation": np.nan,
        "white_frac": np.nan,
        "green_cast_frac": np.nan,
    }
    for column, default in defaults.items():
        if column not in frames:
            frames[column] = default
    return silver_frames.build(frames)


def daily_coverage(frames: pd.DataFrame) -> pd.DataFrame:
    """Count observed and missing 10-minute slots within each camera-day span."""
    timed = frames.loc[frames.ts.notna()].copy()
    timed["date"] = timed.ts.dt.date
    rows = []
    for (camera_id, day), group in timed.groupby(["camera_id", "date"], sort=True):
        stamps = group.ts
        first_bin = stamps.min().floor(f"{CADENCE_MINUTES}min")
        last_bin = stamps.max().floor(f"{CADENCE_MINUTES}min")
        expected = int((last_bin - first_bin).total_seconds() // (CADENCE_MINUTES * 60)) + 1
        observed = int(stamps.dt.floor(f"{CADENCE_MINUTES}min").nunique())
        rows.append(
            {
                "camera_id": camera_id,
                "date": day,
                "raw_files": len(group),
                "valid_files": int(group.is_valid.sum()),
                "first_ts": stamps.min(),
                "last_ts": stamps.max(),
                "observed_10m_slots": observed,
                "expected_10m_slots_within_span": expected,
                "missing_10m_slots_within_span": expected - observed,
            }
        )
    return pd.DataFrame(rows)


def gap_events(frames: pd.DataFrame) -> pd.DataFrame:
    """Return consecutive same-camera timestamp gaps longer than 15 minutes."""
    timed = frames.loc[frames.ts.notna()].sort_values(["camera_id", "ts", "file"]).copy()
    timed["previous_ts"] = timed.groupby("camera_id").ts.shift()
    timed["previous_file"] = timed.groupby("camera_id").file.shift()
    timed["gap_minutes"] = (timed.ts - timed.previous_ts).dt.total_seconds() / 60
    gaps = timed.loc[timed.gap_minutes > GAP_THRESHOLD_MINUTES].copy()
    return gaps.rename(columns={"ts": "gap_end", "file": "gap_end_file"})[
        ["camera_id", "previous_ts", "gap_end", "gap_minutes", "previous_file", "gap_end_file"]
    ].reset_index(drop=True)


def build_summaries(frames: pd.DataFrame, camera_info: Path) -> dict[str, pd.DataFrame]:
    catalog = pd.read_csv(camera_info, encoding="utf-8-sig")
    camera = (
        frames.groupby("camera_id", sort=True)
        .agg(
            raw_files=("file", "size"),
            timestamped_files=("ts", "count"),
            valid_files=("is_valid", "sum"),
            first_ts=("ts", "min"),
            last_ts=("ts", "max"),
            dates_covered=("date", "nunique"),
        )
        .reset_index()
    )
    camera = catalog[["camera_id", "location_en", "image_count"]].merge(
        camera, on="camera_id", how="outer", validate="one_to_one"
    )
    camera["raw_files"] = camera.raw_files.fillna(0).astype(int)
    camera["timestamped_files"] = camera.timestamped_files.fillna(0).astype(int)
    camera["valid_files"] = camera.valid_files.fillna(0).astype(int)
    camera["dates_covered"] = camera.dates_covered.fillna(0).astype(int)
    camera["invalid_files"] = camera.raw_files - camera.valid_files

    daily = daily_coverage(frames)
    if not daily.empty:
        daily["date"] = daily.date.astype(str)

    reasons = frames.invalid_reason.fillna("valid").value_counts().rename_axis("status").reset_index(name="files")
    reasons["percent_of_raw_files"] = reasons.files / len(frames) * 100

    file_formats = frames.assign(extension=frames.file.map(lambda name: Path(name).suffix.lower()))
    formats = (
        file_formats.groupby(["extension", "format"], dropna=False)
        .size()
        .rename("files")
        .reset_index()
        .sort_values(["extension", "format"])
    )
    dimensions = (
        frames.loc[frames.decoded]
        .groupby(["width", "height"], dropna=False)
        .size()
        .rename("decoded_files")
        .reset_index()
        .sort_values("decoded_files", ascending=False)
    )

    brightness = frames.loc[frames.is_valid & frames.brightness.notna(), "brightness"]
    brightness_summary = pd.DataFrame(
        [
            {
                "valid_frames_with_measurement": int(brightness.count()),
                "mean": brightness.mean(),
                "std": brightness.std(),
                "min": brightness.min(),
                "p05": brightness.quantile(0.05),
                "median": brightness.median(),
                "p95": brightness.quantile(0.95),
                "max": brightness.max(),
            }
        ]
    )

    examples = []
    for status in ["valid"] + [s for s in reasons.status if s != "valid"]:
        mask = frames.is_valid if status == "valid" else frames.invalid_reason.eq(status)
        candidate = frames.loc[mask].sort_values(["camera_id", "ts", "file"], na_position="last")
        if not candidate.empty:
            row = candidate.iloc[len(candidate) // 2] if status == "valid" else candidate.iloc[0]
            examples.append(
                {
                    "status": status,
                    "camera_id": row.camera_id,
                    "ts": row.ts,
                    "file": row.file,
                    "relative_path": Path(row.path).relative_to(Path(row.path).parents[1]).as_posix(),
                }
            )

    return {
        "camera_coverage": camera.sort_values("camera_id"),
        "daily_coverage": daily,
        "gap_events": gap_events(frames),
        "quality_summary": reasons,
        "image_formats": formats,
        "image_dimensions": dimensions,
        "brightness_summary": brightness_summary,
        "representative_examples": pd.DataFrame(examples),
    }


def save_figures(frames: pd.DataFrame, summaries: dict[str, pd.DataFrame], dataset: Path, output: Path):
    output.mkdir(parents=True, exist_ok=True)

    timestamped = frames.loc[frames.ts.notna()].copy()
    timestamped["date"] = timestamped.ts.dt.strftime("%Y-%m-%d")
    coverage = timestamped.pivot_table(
        index="camera_id", columns="date", values="file", aggfunc="count", fill_value=0
    ).sort_index()
    fig, ax = plt.subplots(figsize=(11, max(7, len(coverage) * 0.075)))
    image = ax.imshow(coverage.to_numpy(), aspect="auto", interpolation="nearest", cmap="viridis")
    ax.set(title="Raw CCTV files by camera and Bangkok-local date", xlabel="Filename date", ylabel="Camera ID")
    ax.set_xticks(range(len(coverage.columns)), coverage.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(coverage.index)), coverage.index, fontsize=6)
    fig.colorbar(image, ax=ax, label="Raw files")
    fig.tight_layout()
    fig.savefig(output / "01_camera_date_coverage.png", dpi=160)
    plt.close(fig)

    quality = summaries["quality_summary"].sort_values("files")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(quality.status, quality.files, color="#4472C4")
    ax.set(
        title=f"Source frame quality status (n={len(frames):,} raw files)",
        xlabel="Files",
        ylabel="First matching status rule",
    )
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output / "02_frame_quality.png", dpi=160)
    plt.close(fig)

    brightness = frames.loc[frames.is_valid & frames.brightness.notna(), "brightness"]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(brightness, bins=40, color="#70AD47", edgecolor="white")
    ax.set(
        title=f"Brightness of valid frames (n={len(brightness):,})",
        xlabel="Mean grayscale intensity (0=black, 255=white)",
        ylabel="Frames",
    )
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output / "03_valid_brightness.png", dpi=160)
    plt.close(fig)

    examples = summaries["representative_examples"]
    columns = 3
    rows = max(1, int(np.ceil(len(examples) / columns)))
    fig, axes = plt.subplots(rows, columns, figsize=(12, rows * 3.2), squeeze=False)
    for ax in axes.flat:
        ax.axis("off")
    for ax, row in zip(axes.flat, examples.itertuples(index=False)):
        path = dataset / Path(row.relative_path)
        image = read_bgr(path)
        if image is None:
            raise ValueError(f"Unable to decode representative source image: {path}")
        ax.imshow(image[:, :, ::-1])
        ax.set_title(f"{row.status} | camera {row.camera_id} | {row.ts}", fontsize=8)
        ax.axis("off")
    fig.suptitle("Representative raw source frames (one example per observed status)", y=1.0)
    fig.tight_layout()
    fig.savefig(output / "04_representative_frames.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def run(dataset: Path, output: Path, camera_info: Path, workers: int):
    frames = inspect_images(dataset, workers)
    summaries = build_summaries(frames, camera_info)
    output.mkdir(parents=True, exist_ok=True)
    for name, table in summaries.items():
        table.to_csv(output / f"{name}.csv", index=False, na_rep="")
    save_figures(frames, summaries, dataset, output)

    print(f"Inspected {len(frames):,} source files from {frames.camera_id.nunique():,} cameras.")
    print(f"Timestamps: {frames.ts.notna().sum():,}; valid: {frames.is_valid.sum():,}.")
    print(f"Output: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="Root containing numeric camera-ID folders")
    parser.add_argument("--camera-info", type=Path, default=config.CAMERA_INFO)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    run(args.dataset, args.output, args.camera_info, args.workers)


if __name__ == "__main__":
    main()
