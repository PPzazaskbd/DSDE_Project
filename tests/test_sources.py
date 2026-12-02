from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from cctv import config
from cctv.sources import gtfs, rain
from cctv.silver_context import attach_rain, band


def test_buddhist_timestamp():
    assert rain.timestamp("29/08/2569 15:15") == datetime(2026,8,29,15,15)


def test_bma_history():
    raw = (Path(__file__).parent/"fixtures/sources/gauge95.html").read_bytes()
    row = rain.parse_html(raw,95).iloc[0]
    assert row.gauge_id == 95 and row.ts == datetime(2026,8,29,15,15)
    assert list(row[rain.MM]) == [1.5,1.5,2,2,2]
    missing = rain.parse_html(raw.replace(b">1.5<", b">-<"),95)
    assert missing.mm_5m.isna().all()


@pytest.mark.parametrize(("metres","expected"), [(500,"near"),(500.1,"middle"),(1000,"middle"),(1000.1,"far")])
def test_band(metres,expected):
    assert band(metres) == expected


def test_interchanges():
    if not (config.BRONZE/gtfs.ZIP).exists():
        pytest.skip("No local GTFS feed")
    rail,_ = gtfs.tables()
    ids = pd.read_csv(config.REFERENCE/"interchanges.csv").stop_ids.str.split("|",regex=False).explode()
    assert len(ids) == ids.nunique() == 30
    assert ids.isin(rail.stop_id).all()


def test_band_counts():
    path = config.SILVER/"camera_context.parquet"
    if not path.exists():
        pytest.skip("No camera context table")
    c = pd.read_parquet(path).set_index("camera_id")
    assert c.band.value_counts().to_dict() == {"near":36, "middle":24, "far":40}
    assert c.band_btsmrt.eq("near").sum() == 35
    assert c.loc[[82,938],"band_btsmrt"].tolist() == ["middle","far"]
    assert c.band_no_arl_gold.eq("near").sum() == 33
    assert c.loc[[1078,1132],"band_no_arl_gold"].tolist() == ["middle","middle"]


def test_asof_rain(tmp_path,monkeypatch):
    monkeypatch.setattr(config, "SILVER", tmp_path)
    pd.DataFrame({"camera_id":[1,1], "rank":[1,2], "gauge_id":[11,12], "dist_m":[100.,500.]
                  }).to_parquet(tmp_path/"camera_gauge.parquet")
    base = datetime(2026,8,29,14)
    def times(minutes):
        return [base+timedelta(minutes=m) for m in minutes]
    pd.DataFrame({"gauge_id":[11,11,12,11], "ts":times([0,5,12,13]), "mm_1h":[0.,1.,2.,None]
                  }).to_parquet(tmp_path/"rain_5min.parquet")
    frames = pd.DataFrame({"camera_id":1,"ts":times([27,13,1,12,22])},index=[9,8,8,7,6])
    result = attach_rain(frames)
    assert result.index.equals(frames.index)
    assert result.rain_source.tolist() == ["missing","gauge2","gauge1","gauge1","gauge2"]
    assert pd.isna(result.is_dry.iloc[0])
    assert result.is_dry.iloc[1:].tolist() == [False,True,False,False]
    assert result.mm_1h.iloc[1:].tolist() == [2,0,1,2]
