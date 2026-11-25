"""AIS vessel positions: in-memory store + live (aisstream.io) and replay sources.

aisstream.io is a free WebSocket feed of global terrestrial AIS. It is beta with
no SLA, and its key must stay server-side, which suits this design: one backend
subscribes for the bounding boxes we cover and fans positions out to clients.
For production, add a paid feed or our own receivers (AIS-catcher on an RTL-SDR
next to each VHF receiver gives both in one box).
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import AsyncIterator, Iterable, Optional

from .models import Vessel

log = logging.getLogger(__name__)

AISSTREAM_URL = "wss://stream.aisstream.io/v0/stream"


class VesselStore:
    def __init__(self, stale_after_s: float = 3600):
        self._v: dict[int, Vessel] = {}
        self.stale_after_s = stale_after_s

    def upsert(self, mmsi: int, **fields) -> Vessel:
        v = self._v.get(mmsi) or Vessel(mmsi=mmsi)
        for k, val in fields.items():
            if val is not None and val != "":
                setattr(v, k, val)
        v.last_seen = fields.get("last_seen") or time.time()
        self._v[mmsi] = v
        return v

    def get(self, mmsi: int) -> Optional[Vessel]:
        return self._v.get(mmsi)

    def all(self, now: Optional[float] = None) -> list[Vessel]:
        now = now or time.time()
        return [v for v in self._v.values() if now - v.last_seen < self.stale_after_s]

    def __len__(self) -> int:
        return len(self._v)

    # --- matching a spoken name / position to a vessel ----------------------

    def match(self, name: Optional[str] = None, mmsi: Optional[int] = None,
              near: Optional[tuple[float, float]] = None, max_km: float = 60.0) -> Optional[Vessel]:
        """Best AIS match for a vessel named on the radio.

        MMSI is exact. Names are fuzzy (STT mangles them) and scored against AIS
        names; ties go to the vessel nearest the stated position or the receiver.
        Small recreational boats often have no AIS at all, so None is normal.
        """
        if mmsi and (v := self.get(mmsi)):
            return v
        if not name:
            return None
        target = _clean(name)
        best, best_score = None, 0.0
        for v in self.all():
            if not v.name:
                continue
            score = SequenceMatcher(None, target, _clean(v.name)).ratio()
            if near and v.lat is not None and v.lon is not None:
                d = haversine_km(near[0], near[1], v.lat, v.lon)
                if d > max_km:
                    continue
                score += 0.1 * (1 - d / max_km)
            if score > best_score:
                best, best_score = v, score
        return best if best_score >= 0.75 else None


def _clean(s: str) -> str:
    s = s.lower().replace("@", " ")
    for pre in ("sv ", "s/v ", "mv ", "m/v ", "fv ", "f/v "):
        if s.startswith(pre):
            s = s[len(pre):]
    return " ".join(s.split())


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def apply_aisstream_message(store: VesselStore, msg: dict) -> Optional[Vessel]:
    """Apply one aisstream.io JSON message (PositionReport / ShipStaticData)."""
    meta = msg.get("MetaData") or {}
    mmsi = meta.get("MMSI")
    if not mmsi:
        return None
    mtype = msg.get("MessageType")
    body = (msg.get("Message") or {}).get(mtype) or {}
    name = (meta.get("ShipName") or body.get("Name") or "").strip()
    fields = {"name": name}
    if mtype in ("PositionReport", "StandardClassBPositionReport", "ExtendedClassBPositionReport"):
        lat, lon = body.get("Latitude", meta.get("latitude")), body.get("Longitude", meta.get("longitude"))
        if lat is not None and abs(lat) <= 90 and lon is not None and abs(lon) <= 180:
            fields.update(lat=lat, lon=lon)
        sog, cog = body.get("Sog"), body.get("Cog")
        fields.update(sog=sog if sog is not None and sog < 102.3 else None,
                      cog=cog if cog is not None and cog < 360 else None)
    elif mtype == "ShipStaticData":
        fields["ship_type"] = body.get("Type")
    return store.upsert(int(mmsi), **fields)


async def aisstream_messages(api_key: str, bboxes: list[list[list[float]]]) -> AsyncIterator[dict]:
    """Yield live aisstream.io messages forever, reconnecting with backoff.

    bboxes: [[[lat_min, lon_min], [lat_max, lon_max]], ...]
    """
    import websockets

    backoff = 1
    while True:
        try:
            async with websockets.connect(AISSTREAM_URL) as ws:
                await ws.send(json.dumps({
                    "APIKey": api_key,
                    "BoundingBoxes": bboxes,
                    "FilterMessageTypes": ["PositionReport", "StandardClassBPositionReport", "ShipStaticData"],
                }))
                backoff = 1
                async for raw in ws:
                    yield json.loads(raw)
        except Exception as e:  # network drops are routine on a 24/7 socket
            log.warning("aisstream disconnected (%s); retrying in %ss", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


def load_replay(path: str | Path) -> Iterable[dict]:
    """Recorded aisstream-format messages, one JSON object per line."""
    with open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)
