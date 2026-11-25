import json
from types import SimpleNamespace

import numpy as np
import pytest

from marinewatch.ais import VesselStore, apply_aisstream_message
from marinewatch.audio import SAMPLE_RATE, squelch_segments
from marinewatch.classify import ClaudeClassifier, apply_classification
from marinewatch.detect import detect, normalize
from marinewatch.models import Transmission, Urgency
from marinewatch.pipeline import Pipeline


def tx(text, t=0.0):
    return Transmission(text=text, started_at=1_700_000_000 + t)


# --- detect -------------------------------------------------------------------

def test_normalize_spoken_numbers():
    assert normalize("four seven degrees four one decimal five north") == "47 ° 41.5 north"
    assert normalize("channel two two alpha") == "channel 22 alpha"
    assert normalize("niner") == "9"


def test_full_mayday():
    ev = detect(tx("Mayday, mayday, mayday. This is sailing vessel Blue Heron, Blue Heron, Blue Heron. "
                   "My position four seven degrees four one decimal five north, one two two degrees "
                   "two seven decimal one west. Taking on water. Three persons on board. Over."))
    assert ev.urgency is Urgency.MAYDAY
    assert ev.vessel_name == "Blue Heron"
    assert ev.lat == pytest.approx(47.69167, abs=1e-4)
    assert ev.lon == pytest.approx(-122.45167, abs=1e-4)
    assert ev.persons_on_board == 3
    assert ev.nature == "taking on water"
    assert ev.should_alert and not ev.is_relay


def test_southern_eastern_hemisphere_position():
    ev = detect(tx("mayday mayday mayday position three three degrees five one south one five one degrees "
                   "one three east fire on board"))
    assert ev.lat == pytest.approx(-33.85, abs=1e-3)
    assert ev.lon == pytest.approx(151.2167, abs=1e-3)
    assert ev.nature == "fire"


def test_pan_pan_negated_injury_is_not_medical():
    ev = detect(tx("Pan pan pan pan pan pan this is motor vessel Sea Otter Sea Otter Sea Otter engine failure "
                   "drifting, two persons on board, no injuries"))
    assert ev.urgency is Urgency.PAN_PAN
    assert ev.vessel_name == "Sea Otter"
    assert ev.nature == "disabled / adrift"
    assert ev.persons_on_board == 2


@pytest.mark.parametrize("text", [
    "Hey Dave, are we still on for Monday? Over.",
    "Northern Quest, Coast Guard Sector Puget Sound, loud and clear, over.",
    "Lady Grace this is Sea Otter switch one seven",
])
def test_routine_traffic_ignored(text):
    assert detect(tx(text)) is None


def test_securite_does_not_push():
    ev = detect(tx("Securite securite securite, all stations, this is Coast Guard, notice to mariners"))
    assert ev.urgency is Urgency.SECURITE
    assert not ev.should_alert


@pytest.mark.parametrize("text", [
    "Mayday mayday mayday, this is a drill, this is a drill. Training vessel Osprey conducting exercise.",
    "Mayday mayday mayday. This is not real. Conducting exercise. Out.",
])
def test_drills_do_not_push(text):
    ev = detect(tx(text))
    assert ev.is_drill and not ev.should_alert and ev.vessel_name is None


def test_relay_and_ack():
    relay = detect(tx("Mayday relay mayday relay mayday relay. This is United States Coast Guard Sector Puget "
                      "Sound. Received mayday from sailing vessel Blue Heron, taking on water"))
    assert relay.is_relay and relay.vessel_name == "Blue Heron"
    ack = detect(tx("Blue Heron, this is Coast Guard Sector Puget Sound. Roger your mayday."))
    assert ack.is_relay and ack.vessel_name == "Blue Heron"


# --- AIS ------------------------------------------------------------------------

def _store():
    s = VesselStore()
    apply_aisstream_message(s, {"MessageType": "PositionReport", "MetaData": {"MMSI": 367001111, "ShipName": "BLUE HERON  "},
                                "Message": {"PositionReport": {"Latitude": 47.70, "Longitude": -122.45, "Sog": 4.2, "Cog": 190}}})
    apply_aisstream_message(s, {"MessageType": "PositionReport", "MetaData": {"MMSI": 367009999, "ShipName": "BLUE HERON"},
                                "Message": {"PositionReport": {"Latitude": 37.80, "Longitude": -122.40, "Sog": 0, "Cog": 360}}})
    apply_aisstream_message(s, {"MessageType": "PositionReport", "MetaData": {"MMSI": 1, "ShipName": "X"},
                                "Message": {"PositionReport": {"Latitude": 91, "Longitude": 181, "Sog": 102.3, "Cog": 360}}})
    return s


def test_ais_parse_ignores_sentinels():
    s = _store()
    assert s.get(367001111).name == "BLUE HERON"
    assert s.get(367009999).cog is None  # 360 = not available
    v = s.get(1)
    assert v.lat is None and v.sog is None  # 91/181 and 102.3 = not available


def test_ais_match_prefers_nearby_namesake():
    s = _store()
    assert s.match(name="Blue Heron", near=(47.69, -122.45)).mmsi == 367001111   # Seattle, not SF
    assert s.match(name="blue herron", near=(47.69, -122.45)).mmsi == 367001111  # STT spelling
    assert s.match(name="Totally Different") is None
    assert s.match(mmsi=367009999).mmsi == 367009999


# --- pipeline ---------------------------------------------------------------------

def test_pipeline_groups_incident_and_alerts_once_per_incident():
    alerts = []
    p = Pipeline(_store(), sinks=[lambda ev, new: alerts.append((ev.summary, new))], receiver_pos=(47.68, -122.41))
    p.process(tx("Mayday mayday mayday this is Blue Heron Blue Heron Blue Heron taking on water", 0))
    p.process(tx("Blue Heron, this is Coast Guard Sector Puget Sound, roger your mayday", 10))
    # STT garbled "sailing vessel" so no name is parsed; the mention still groups it
    p.process(tx("Mayday relay mayday relay. This is Coast Guard. Flamethailing metal blue heron taking on water", 50))
    p.process(tx("Hey Dave are we still on for Monday", 60))
    assert len(p.incidents) == 1 and len(p.incidents[0].events) == 3
    assert [new for _, new in alerts] == [True, False, False]
    ev = p.incidents[0].events[0]
    assert ev.matched_vessel.mmsi == 367001111
    assert ev.lat == 47.70 and ev.location_text == "last AIS position"  # fell back to AIS fix


def test_pipeline_new_incident_after_window():
    p = Pipeline(VesselStore(), incident_window_s=600)
    p.process(tx("mayday mayday mayday this is Osprey Osprey Osprey fire", 0))
    p.process(tx("mayday mayday mayday this is Osprey Osprey Osprey fire", 3600))
    assert len(p.incidents) == 2


# --- classifier (no network) ----------------------------------------------------------

CLAUDE_JSON = {"urgency": "mayday", "is_relay": False, "is_drill": False, "vessel_name": "Blue Heron",
               "mmsi": None, "lat": 47.69, "lon": -122.45, "location_text": None, "persons_on_board": 3,
               "nature": "taking on water", "summary": "MAYDAY: Blue Heron sinking off Shilshole, 3 aboard",
               "confidence": 0.9}


class FakeMessages:
    def __init__(self, payload=None, exc=None, stop="end_turn"):
        self.payload, self.exc, self.stop, self.calls = payload, exc, stop, []

    def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return SimpleNamespace(stop_reason=self.stop,
                               content=[SimpleNamespace(type="text", text=json.dumps(self.payload))])


def _classifier(messages):
    c = ClaudeClassifier.__new__(ClaudeClassifier)
    import anthropic
    c._anthropic, c.model = anthropic, "claude-opus-5-5"
    c.client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return c


def test_claude_corrects_misheard_name_with_ais_context():
    msgs = FakeMessages(CLAUDE_JSON)
    p = Pipeline(_store(), classifier=_classifier(msgs))
    ev = p.process(tx("mayday mayday mayday this is blue parents blue parents blue parents sinking"))
    assert ev.vessel_name == "Blue Heron" and ev.source == "claude"
    assert ev.matched_vessel.mmsi == 367001111
    sent = msgs.calls[0]
    assert "BLUE HERON" in sent["messages"][0]["content"]          # AIS names in prompt
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert sent["fallbacks"] == "default"


def test_claude_can_downgrade_to_routine():
    p = Pipeline(VesselStore(), classifier=_classifier(FakeMessages({**CLAUDE_JSON, "urgency": "routine"})))
    assert p.process(tx("mayday mayday mayday radio check sorry wrong channel")) is None
    assert p.incidents == []


def test_claude_failure_keeps_rule_result():
    import anthropic
    import httpx2 as httpx  # anthropic SDK 1.x+ ships on httpx2
    err = anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
    p = Pipeline(VesselStore(), classifier=_classifier(FakeMessages(exc=err)))
    ev = p.process(tx("mayday mayday mayday this is Osprey Osprey Osprey fire on board"))
    assert ev.source == "rules" and ev.urgency is Urgency.MAYDAY


def test_apply_classification_keeps_rule_values_for_nulls():
    ev = detect(tx("mayday mayday mayday this is Osprey Osprey Osprey four persons on board"))
    out = apply_classification(ev, {**CLAUDE_JSON, "vessel_name": None, "persons_on_board": None, "confidence": 3})
    assert out.vessel_name == "Osprey" and out.persons_on_board == 4 and out.confidence == 1.0


# --- audio segmentation ------------------------------------------------------------------

def test_squelch_segments_split_transmissions():
    rng = np.random.default_rng(1)
    frame = SAMPLE_RATE // 10
    loud = lambda s: [rng.normal(0, 0.2, frame).astype(np.float32) for _ in range(int(s * 10))]
    quiet = lambda s: [np.zeros(frame, np.float32) for _ in range(int(s * 10))]
    blip = loud(0.3)  # squelch tail, should be dropped
    frames = quiet(1) + loud(3) + quiet(0.5) + loud(2) + quiet(3) + blip + quiet(3) + loud(4) + quiet(2)
    segs = list(squelch_segments(iter(frames), clock=lambda: 0.0))
    assert [round(s.duration_s) for s in segs] == [6, 4]  # 0.5 s pause stays inside one transmission
