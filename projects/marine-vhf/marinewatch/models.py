"""Core data types shared across the pipeline."""

from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class Urgency(str, Enum):
    """GMDSS priority levels, highest first. ROUTINE = ordinary traffic."""

    MAYDAY = "mayday"        # grave and imminent danger to a vessel or person
    PAN_PAN = "pan_pan"      # urgent, but no immediate danger to life
    SECURITE = "securite"    # navigational / weather safety broadcast
    ROUTINE = "routine"

    @property
    def rank(self) -> int:
        return {"mayday": 3, "pan_pan": 2, "securite": 1, "routine": 0}[self.value]


@dataclass
class Transmission:
    """One squelch-break worth of audio, transcribed."""

    text: str
    channel: str = "16"
    feed_id: str = "unknown"
    started_at: float = field(default_factory=time.time)
    duration_s: float = 0.0
    audio_path: Optional[str] = None


@dataclass
class Vessel:
    mmsi: int
    name: str = ""
    lat: Optional[float] = None
    lon: Optional[float] = None
    sog: Optional[float] = None    # speed over ground, knots
    cog: Optional[float] = None    # course over ground, degrees
    ship_type: Optional[int] = None
    last_seen: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DistressEvent:
    """A detected safety call, enriched with whatever we could extract."""

    urgency: Urgency
    transmission: Transmission
    is_relay: bool = False           # "MAYDAY RELAY" from a third party / Coast Guard
    is_drill: bool = False           # "this is a drill" / "exercise exercise"
    vessel_name: Optional[str] = None
    mmsi: Optional[int] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    location_text: Optional[str] = None
    persons_on_board: Optional[int] = None
    nature: Optional[str] = None     # "taking on water", "engine failure", ...
    summary: str = ""
    confidence: float = 0.5
    matched_vessel: Optional[Vessel] = None
    source: str = "rules"            # "rules" | "claude"

    @property
    def should_alert(self) -> bool:
        """Push-notify on MAYDAY / PAN-PAN that aren't drills.

        Relays still alert (the Coast Guard relaying a MAYDAY is often the
        first thing a listener hears), SECURITE never pushes by default.
        """
        return (
            self.urgency in (Urgency.MAYDAY, Urgency.PAN_PAN)
            and not self.is_drill
            and self.confidence >= 0.5
        )

    def to_dict(self) -> dict:
        d = asdict(self)
        d["urgency"] = self.urgency.value
        d["should_alert"] = self.should_alert
        return d
