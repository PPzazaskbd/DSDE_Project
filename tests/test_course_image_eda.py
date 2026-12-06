from datetime import datetime

import pandas as pd

from analysis.eda_course_images import daily_coverage, gap_events


def test_daily_coverage_counts_missing_slots_only_within_observed_span():
    frames = pd.DataFrame(
        {
            "camera_id": [1, 1, 1],
            "ts": [
                datetime(2026, 8, 25, 6, 0),
                datetime(2026, 8, 25, 6, 10),
                datetime(2026, 8, 25, 6, 40),
            ],
            "is_valid": [True, False, True],
        }
    )

    row = daily_coverage(frames).iloc[0]

    assert row.raw_files == 3
    assert row.valid_files == 2
    assert row.observed_10m_slots == 3
    assert row.expected_10m_slots_within_span == 5
    assert row.missing_10m_slots_within_span == 2


def test_gap_events_include_the_adjacent_source_files():
    frames = pd.DataFrame(
        {
            "camera_id": [1, 1, 1, 2],
            "ts": [
                datetime(2026, 8, 25, 6, 0),
                datetime(2026, 8, 25, 6, 10),
                datetime(2026, 8, 25, 6, 40),
                datetime(2026, 8, 25, 6, 0),
            ],
            "file": ["first.jpg", "second.jpg", "third.jpg", "other.jpg"],
        }
    )

    gaps = gap_events(frames)

    assert len(gaps) == 1
    assert gaps.iloc[0].previous_file == "second.jpg"
    assert gaps.iloc[0].gap_end_file == "third.jpg"
    assert gaps.iloc[0].gap_minutes == 30
