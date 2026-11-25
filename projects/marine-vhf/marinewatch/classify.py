"""Claude second-pass classifier.

The rule detector (detect.py) flags candidates cheaply. Only those candidates go
to Claude, which reads the transcript the way a watchstander would: is this a
real distress call, a relay, a drill, a Coast Guard broadcast? Where is it? What
is the vessel's name and situation? Typical volume is a handful of calls per feed
per day, so cost is negligible.

Needs ANTHROPIC_API_KEY (or another credential the SDK can resolve). Without
one, the pipeline keeps the rule-based result.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Optional

from .models import DistressEvent, Urgency

log = logging.getLogger(__name__)

MODEL = os.environ.get("MARINEWATCH_MODEL", "claude-opus-5-5")

SYSTEM = """You review machine transcripts of marine VHF radio (usually channel 16) \
for a public safety-awareness app. Transcripts come from speech-to-text on noisy \
audio, so expect misheard words, missing punctuation and names spelled oddly.

Decide what the transmission actually is:
- mayday: a vessel or person in grave and imminent danger (or a MAYDAY RELAY of one).
- pan_pan: urgent but not immediately life-threatening (disabled, medical, overdue).
- securite: navigational/weather safety broadcast (notices to mariners, hazards).
- routine: anything else, including radio checks and ordinary hails that merely \
contain a similar-sounding word.

Speech-to-text often mishears numbers and names ("decimal" as "festival", a \
vessel name as a similar-sounding phrase). Correct them where the intended word \
is clear from context, and lower confidence when it is not.

Set is_relay when the speaker is relaying someone else's emergency (often the \
Coast Guard). Set is_drill for exercises, tests and training. Extract only what \
the transcript supports; use null for anything not stated. Convert a spoken \
position to decimal degrees (south and west negative). If the location is \
described rather than given as coordinates ("two miles south of Point Wilson"), \
put it in location_text. The summary is one short line a listener would read in \
a push notification, with no speculation beyond the transcript."""

SCHEMA = {
    "type": "object",
    "properties": {
        "urgency": {"type": "string", "enum": ["mayday", "pan_pan", "securite", "routine"]},
        "is_relay": {"type": "boolean"},
        "is_drill": {"type": "boolean"},
        "vessel_name": {"type": ["string", "null"]},
        "mmsi": {"type": ["integer", "null"]},
        "lat": {"type": ["number", "null"]},
        "lon": {"type": ["number", "null"]},
        "location_text": {"type": ["string", "null"]},
        "persons_on_board": {"type": ["integer", "null"]},
        "nature": {"type": ["string", "null"]},
        "summary": {"type": "string"},
        "confidence": {"type": "number"},
    },
    "required": ["urgency", "is_relay", "is_drill", "vessel_name", "mmsi", "lat", "lon",
                 "location_text", "persons_on_board", "nature", "summary", "confidence"],
    "additionalProperties": False,
}


class ClaudeClassifier:
    def __init__(self, client=None, model: str = MODEL):
        import anthropic  # imported lazily so the offline demo has no hard dependency

        self._anthropic = anthropic
        self.client = client or anthropic.Anthropic()
        self.model = model

    @staticmethod
    def available() -> bool:
        return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))

    def refine(self, ev: DistressEvent, nearby_vessels: Optional[list[str]] = None,
               recent: Optional[list[str]] = None) -> DistressEvent:
        """Return a refined copy of ev; on any API failure keep the rule result.

        nearby_vessels: AIS names near the receiver. Speech-to-text mangles names
        ("Blue Heron" -> "Blue Parents"); the list lets Claude correct them.
        recent: the last few transmissions on the channel, for context.
        """
        tx = ev.transmission
        prompt = f"Channel {tx.channel}, feed {tx.feed_id}.\nRule-based pre-check guessed: {ev.urgency.value}.\n"
        if nearby_vessels:
            prompt += ("\nVessels currently broadcasting AIS near this receiver (a name in the transcript "
                       "that sounds like one of these probably is it; small craft often have no AIS):\n"
                       + ", ".join(nearby_vessels[:200]) + "\n")
        if recent:
            prompt += "\nPreceding transmissions, oldest first:\n" + "\n".join(f"- {r}" for r in recent) + "\n"
        prompt += f"\n<transcript>\n{tx.text}\n</transcript>"
        a = self._anthropic
        try:
            resp = self.client.beta.messages.create(
                model=self.model,
                max_tokens=2048,
                system=SYSTEM,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
                # On a policy decline, re-run on a fallback model inside the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except a.RateLimitError as e:
            log.warning("Claude rate-limited, keeping rule result: %s", e)
            return ev
        except a.APIStatusError as e:
            log.warning("Claude API error %s, keeping rule result", e.status_code)
            return ev
        except a.APIConnectionError:
            log.warning("Claude unreachable, keeping rule result")
            return ev

        if resp.stop_reason != "end_turn":
            log.warning("Claude stopped with %s, keeping rule result", resp.stop_reason)
            return ev
        text = next((b.text for b in resp.content if b.type == "text"), None)
        if not text:
            return ev
        return apply_classification(ev, json.loads(text))


def apply_classification(ev: DistressEvent, data: dict) -> DistressEvent:
    """Merge a classifier JSON result into the event (kept separate for testing)."""
    def pick(key: str, current: Optional[object]):
        v = data.get(key)
        return v if v is not None else current

    ev.urgency = Urgency(data["urgency"])
    ev.is_relay = bool(data["is_relay"])
    ev.is_drill = bool(data["is_drill"])
    ev.vessel_name = pick("vessel_name", ev.vessel_name)
    ev.mmsi = pick("mmsi", ev.mmsi)
    ev.lat = pick("lat", ev.lat)
    ev.lon = pick("lon", ev.lon)
    ev.location_text = pick("location_text", ev.location_text)
    ev.persons_on_board = pick("persons_on_board", ev.persons_on_board)
    ev.nature = pick("nature", ev.nature)
    ev.summary = data.get("summary") or ev.summary
    ev.confidence = float(max(0.0, min(1.0, data.get("confidence", ev.confidence))))
    ev.source = "claude"
    return ev
