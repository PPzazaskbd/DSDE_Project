"""Prefect flow for the whole pipeline (Q4, Q20).

Run from the repo root:
    .venv\\Scripts\\python.exe flows\\pipeline.py            # full run, skipping finished steps
    .venv\\Scripts\\python.exe flows\\pipeline.py --force    # rebuild every step
Test on a few cameras into a separate data folder:
    set CCTV_CAMERAS=176,177 & set CCTV_DATA=data_slice & .venv\\Scripts\\python.exe flows\\pipeline.py
"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from prefect import flow, task  # noqa: E402

from cctv import steps  # noqa: E402


def as_task(fn, retries=0):
    return task(name=fn.__name__, retries=retries, retry_delay_seconds=30)(fn)


bronze_images = as_task(steps.bronze_images)
bronze_sources = as_task(steps.bronze_sources, retries=2)  # network
silver_frames = as_task(steps.silver_frames)
silver_detections = as_task(steps.silver_detections)
taxi_scores = as_task(steps.taxi_scores)
silver_boxes_enriched = as_task(steps.silver_boxes_enriched)
silver_context = as_task(steps.silver_context)
gold = as_task(steps.gold)


@flow(name="cctv-taxi-pipeline", log_prints=True)
def pipeline(force: bool = False):
    images = bronze_images.submit(force)
    sources = bronze_sources.submit(force)          # network fetches run alongside image inspection
    frames = silver_frames.submit(force, wait_for=[images])
    dets = silver_detections.submit(force, wait_for=[frames])
    scores = taxi_scores.submit(force, wait_for=[dets])
    boxes = silver_boxes_enriched.submit(force, wait_for=[scores])
    context = silver_context.submit(force, wait_for=[sources, frames])
    gold.submit(force, wait_for=[boxes, context]).result()


def _keep_asyncio_log(record: logging.LogRecord) -> bool:
    if record.exc_info is None:
        return True
    error = record.exc_info[1]
    return not (
        isinstance(error, ConnectionResetError)
        and getattr(error, "winerror", None) == 10054
        and record.getMessage().startswith(
            "Exception in callback _ProactorBasePipeTransport._call_connection_lost("
        )
    )


if __name__ == "__main__":
    if sys.platform == "win32":
        # Keep the filter active through Prefect's exit hooks. See CPython #160429.
        logging.getLogger("asyncio").addFilter(_keep_asyncio_log)
    pipeline(force="--force" in sys.argv)
