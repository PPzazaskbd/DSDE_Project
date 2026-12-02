"""The pipeline steps (Q20, plus taxi_scores from D1) as plain functions. Prefect wraps these in flows/pipeline.py.

Each step is skipped when its output already exists, unless force=True.
silver_detections resumes per camera, so it always runs and skips finished cameras itself.
"""
import importlib

from . import config

SOURCES = ["gtfs", "rain", "overture", "osm"]


def _skip(path, force):
    if path.exists() and not force:
        print(f"skip: {path.relative_to(config.DATA)} exists")
        return True
    return False


def bronze_images(force=False):
    from . import bronze_images as m
    if not _skip(m.OUT, force):
        m.run(config.CAMERAS)


def bronze_sources(force=False):
    for name in SOURCES:
        importlib.import_module(f"cctv.sources.{name}").fetch()  # each fetch caches raw responses itself


def silver_frames(force=False):
    from . import silver_frames as m
    m.run()  # a minute of CPU; always rebuilt so rule changes apply


def silver_detections(force=False):
    from . import silver_detections as m
    m.run(config.CAMERAS)


def taxi_scores(force=False):
    """Score boxes with the trained classifier. Training is a manual step: python -m cctv.taxi_classifier train."""
    from . import taxi_classifier as m
    model = m.WORK / "runs" / "taxi" / "weights" / "best.pt"
    if not model.exists():
        print("skip: no trained classifier; boxes fall back to the colour rule")
        return
    if _skip(m.SCORES, force):
        return
    m.score()


def silver_boxes_enriched(force=False):
    from . import silver_boxes_enriched as m
    m.run()  # cheap, and its inputs (shards, frames, classifier scores) change; always rebuild


def silver_context(force=False):
    for name in SOURCES:
        importlib.import_module(f"cctv.sources.{name}").build()
    from . import silver_context as m
    m.build_camera_context()
    m.build_frame_context()


def gold(force=False):
    from . import gold as m
    m.run()


ORDER = [bronze_images, bronze_sources, silver_frames, silver_detections, taxi_scores,
         silver_boxes_enriched, silver_context, gold]


def run_all(force=False):
    for step in ORDER:
        print(f"== {step.__name__}")
        step(force)


if __name__ == "__main__":
    import sys
    run_all(force="--force" in sys.argv)
