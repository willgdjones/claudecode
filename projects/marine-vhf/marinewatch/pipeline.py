"""Glue: transcript -> detect -> (Claude refine) -> AIS match -> incident -> alert."""

from __future__ import annotations

import json
import logging
import time
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional

from difflib import SequenceMatcher

from .ais import VesselStore, haversine_km
from .detect import detect, normalize
from .models import DistressEvent, Transmission

log = logging.getLogger(__name__)

AlertSink = Callable[[DistressEvent, bool], None]  # (event, is_new_incident)


@dataclass
class Incident:
    """Calls about the same emergency, grouped.

    A MAYDAY is repeated, relayed by the Coast Guard, and followed by updates on
    a working channel. Users want one notification and a timeline, not five pushes.
    """

    id: int
    events: list[DistressEvent] = field(default_factory=list)
    opened_at: float = field(default_factory=time.time)

    @property
    def latest(self) -> DistressEvent:
        return self.events[-1]

    @property
    def headline(self) -> DistressEvent:
        return max(self.events, key=lambda e: (e.urgency.rank, e.confidence))

    def to_dict(self) -> dict:
        h = self.headline
        return {"id": self.id, "opened_at": self.opened_at, "urgency": h.urgency.value,
                "summary": h.summary, "vessel_name": h.vessel_name,
                "events": [e.to_dict() for e in self.events]}


class Pipeline:
    def __init__(self, store: VesselStore, classifier=None, sinks: Optional[list[AlertSink]] = None,
                 receiver_pos: Optional[tuple[float, float]] = None, incident_window_s: float = 1800):
        self.store = store
        self.classifier = classifier
        self.sinks = sinks or []
        self.receiver_pos = receiver_pos
        self.incident_window_s = incident_window_s
        self.transcripts: deque[Transmission] = deque(maxlen=500)
        self.incidents: list[Incident] = []
        self.listeners: list[Callable[[str, dict], None]] = []  # for SSE

    def _emit(self, kind: str, payload: dict) -> None:
        for fn in list(self.listeners):
            try:
                fn(kind, payload)
            except Exception:
                log.exception("listener failed")

    def process(self, tx: Transmission) -> Optional[DistressEvent]:
        self.transcripts.append(tx)
        self._emit("transcript", {"text": tx.text, "channel": tx.channel, "feed_id": tx.feed_id,
                                  "started_at": tx.started_at, "audio_path": tx.audio_path})
        ev = detect(tx)
        if ev is None:
            return None
        if self.classifier is not None:
            names = sorted({v.name for v in self.store.all() if v.name})
            recent = [t.text for t in list(self.transcripts)[-6:-1]]
            ev = self.classifier.refine(ev, nearby_vessels=names, recent=recent)
            if ev.urgency.value == "routine":
                return None

        near = (ev.lat, ev.lon) if ev.lat is not None else self.receiver_pos
        ev.matched_vessel = self.store.match(name=ev.vessel_name, mmsi=ev.mmsi, near=near)
        if ev.matched_vessel and ev.lat is None and ev.matched_vessel.lat is not None:
            # No spoken position: fall back to the vessel's last AIS fix.
            ev.lat, ev.lon = ev.matched_vessel.lat, ev.matched_vessel.lon
            ev.location_text = ev.location_text or "last AIS position"

        incident, is_new = self._attach(ev)
        self._emit("event", {"incident_id": incident.id, "new_incident": is_new, **ev.to_dict()})
        if ev.should_alert:
            for sink in self.sinks:
                try:
                    sink(ev, is_new)
                except Exception:
                    log.exception("alert sink failed")
        return ev

    def _attach(self, ev: DistressEvent) -> tuple[Incident, bool]:
        now = ev.transmission.started_at
        for inc in reversed(self.incidents):
            if now - inc.latest.transmission.started_at > self.incident_window_s:
                continue
            if _same_incident(inc, ev):
                inc.events.append(ev)
                return inc, False
        inc = Incident(id=len(self.incidents) + 1, events=[ev], opened_at=now)
        self.incidents.append(inc)
        return inc, True


def _same_incident(inc: Incident, ev: DistressEvent) -> bool:
    text = normalize(ev.transmission.text)
    for other in inc.events:
        # The call names a vessel already in distress (relays, acks, updates).
        if other.vessel_name and f" {other.vessel_name.lower()} " in f" {text} ":
            return True
        if ev.mmsi and other.mmsi == ev.mmsi:
            return True
        if ev.vessel_name and other.vessel_name and _similar(ev.vessel_name, other.vessel_name):
            return True
        if ev.matched_vessel and other.matched_vessel and ev.matched_vessel.mmsi == other.matched_vessel.mmsi:
            return True
        if (ev.lat is not None and other.lat is not None
                and haversine_km(ev.lat, ev.lon, other.lat, other.lon) < 5
                and ev.nature == other.nature):
            return True
    return False


def _similar(a: str, b: str) -> bool:
    """Names heard twice through STT rarely match exactly ("Blue Heron" / "Blue Parents")."""
    a, b = a.lower(), b.lower()
    return a == b or a.startswith(b) or b.startswith(a) or SequenceMatcher(None, a, b).ratio() >= 0.6


# --- Alert sinks --------------------------------------------------------------

def console_sink(ev: DistressEvent, is_new: bool) -> None:
    tag = "NEW" if is_new else "UPDATE"
    where = f"{ev.lat:.4f},{ev.lon:.4f}" if ev.lat is not None else (ev.location_text or "position unknown")
    ais = f" [AIS: {ev.matched_vessel.name} / {ev.matched_vessel.mmsi}]" if ev.matched_vessel else ""
    print(f"🚨 {tag} {ev.summary} @ {where}{ais} (conf {ev.confidence:.2f}, {ev.source})")


def webhook_sink(url: str) -> AlertSink:
    """POST alerts as JSON, e.g. to a push service (Expo/OneSignal) or Slack/Discord."""
    def send(ev: DistressEvent, is_new: bool) -> None:
        body = json.dumps({"new_incident": is_new, **ev.to_dict()}, default=str).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).close()
    return send
