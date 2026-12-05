import json
from datetime import UTC, datetime

from resiroute.hazards.adapters import parse_afad_events, parse_field_reports, parse_firms_csv

FIRMS = """latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,version,bright_ti5,frp,daynight
38.4521,27.2143,340.2,0.39,0.36,2025-07-02,1048,N,VIIRS,h,2.0NRT,295.1,48.3,D
38.4610,27.2290,310.0,0.39,0.36,2025-07-02,1048,N,VIIRS,l,2.0NRT,290.0,3.1,D
38.4700,27.2400,320.0,1.0,1.0,2025-07-02,0930,T,MODIS,85,6.1NRT,300.0,12.0,D
"""


def test_parse_firms_viirs_and_modis():
    hs = parse_firms_csv(FIRMS)
    assert len(hs) == 3
    assert hs[0].frp_mw == 48.3
    assert hs[0].confidence == "high"
    assert hs[1].confidence == "low"
    assert hs[2].confidence == "high"
    assert hs[0].observed_at == datetime(2025, 7, 2, 10, 48, tzinfo=UTC)


def test_parse_afad_events_list_and_wrapped():
    events = [{"eventID": "123", "latitude": "40.8", "longitude": "29.1", "depth": "7.2",
               "magnitude": "5.1", "date": "2026-04-23T10:15:00"}]
    parsed = parse_afad_events(json.dumps(events))
    assert parsed[0].event_id == "123"
    assert parsed[0].magnitude == 5.1
    assert parsed[0].origin_time.tzinfo is not None
    wrapped = parse_afad_events(json.dumps({"events": events}))
    assert wrapped[0].lat == 40.8


def test_parse_field_reports():
    raw = [{"id": "r1", "link_id": "L1", "kind": "tree", "reported_at": "2026-10-14T05:00:00Z",
            "source": "112", "verified_at": "2026-10-14T05:20:00Z"}]
    r = parse_field_reports(json.dumps(raw))[0]
    assert r.source == "112"
    assert r.verified_at.minute == 20
