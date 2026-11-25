"""Rule-based safety-call detector.

Runs on every transcript, fast and offline. It is tuned for recall: speech-to-text
on noisy VHF garbles "MAYDAY" and "PAN-PAN" in predictable ways ("may day",
"m'aidez", "pon pon", "pan pan pan"), and missing a real MAYDAY is far worse than
a false positive that the Claude classifier (classify.py) then downgrades.
"""

from __future__ import annotations

import re
from typing import Optional

from .models import DistressEvent, Transmission, Urgency

# --- Normalisation -----------------------------------------------------------

_NUMBER_WORDS = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "tree": "3",
    "four": "4", "fower": "4", "five": "5", "fife": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "niner": "9",
}
_TENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}


def normalize(text: str) -> str:
    """Lowercase, strip punctuation, turn spoken digits into numerals.

    Radio procedure reads numbers digit by digit ("four seven decimal three"),
    so "four seven" -> "47". "point"/"decimal" become ".".
    """
    t = text.lower()
    t = re.sub(r"[-–—]", " ", t)
    t = re.sub(r"[^\w\s.°']", " ", t)
    out: list[str] = []
    for tok in t.split():
        if tok in _NUMBER_WORDS:
            digit = _NUMBER_WORDS[tok]
            # merge runs of digits: "4 7" -> "47"; "oh" only counts next to digits
            if tok == "oh" and not (out and out[-1].replace(".", "").isdigit()):
                out.append(tok)
                continue
            if out and re.fullmatch(r"\d+(\.\d*)?|\d*\.", out[-1]):
                out[-1] += digit
            else:
                out.append(digit)
        elif tok in _TENS:
            out.append(str(_TENS[tok]))
        elif tok in ("decimal", "point") and out and out[-1].isdigit():
            out[-1] += "."
        elif tok in ("degrees", "degree", "deg"):
            out.append("°")
        else:
            out.append(tok)
    return re.sub(r"\s+", " ", " ".join(out)).strip()


# --- Keyword patterns ---------------------------------------------------------

_MAYDAY = re.compile(r"\b(may\s?day|m\s?aidez|mayde|maydei|made\s?day|mayday)\b")
_PAN = re.compile(r"\b(p[ao]n[\s.]+p[ao]n|pon[\s.]+pon|pan[\s.]+pan|panpan)\b")
_SECURITE = re.compile(r"\b(s[ae]cur[ie]t[ey]|say\s?cure\s?(ee|i)\s?tay|security\s+security)\b")
_RELAY = re.compile(r"\bmay\s?day\s+relay\b|\brelay\b.{0,40}\bmay\s?day\b")
_ACK = re.compile(r"\b(roger|received|receiving) (your )?(may\s?day|pan pan)\b|\bseelonce\b")
_DRILL = re.compile(r"\b(this is a drill|this is not real|not a real (mayday|emergency)|drill drill|exercise exercise|conducting (an )?(exercise|drill)|training (call|exercise)|radio check)\b")

_NATURE = [
    (r"taking on water|sinking|hull breach|flooding|water (coming )?in", "taking on water"),
    (r"\bfire\b|on fire|smoke", "fire"),
    (r"man overboard|person overboard|\bmob\b|fell overboard", "person overboard"),
    (r"capsiz|rolled over|overturned", "capsized"),
    (r"aground|grounded|on the rocks", "aground"),
    (r"collision|collided|struck", "collision"),
    (r"engine (failure|trouble|died|dead)|lost (power|propulsion)|disabled|adrift|drifting", "disabled / adrift"),
    (r"overdue|missing vessel", "overdue vessel"),
    (r"medical|unconscious|not breathing|(?<!no )injur|heart attack|bleeding", "medical"),
]

_POB = re.compile(r"\b(\d{1,3})\s*(persons?|people|souls|pob|on board|aboard|crew)\b")
_POB_ALT = re.compile(r"\b(persons?|people|souls) on board\s*(is|are|of)?\s*(\d{1,3})\b")

# 47°36.2' N 122°25' W, "47 ° 36.2 north 122 ° 25 west", "47 36.2 n 122 25 w"
_POS = re.compile(
    r"(\d{1,2})\s*°?\s*(\d{1,2}(?:\.\d+)?)?\s*'?\s*(?:minutes\s*)?(north|south|n|s)\b"
    r"[\s,]*(?:by\s+|and\s+)?"
    r"(\d{1,3})\s*°?\s*(\d{1,2}(?:\.\d+)?)?\s*'?\s*(?:minutes\s*)?(east|west|e|w)\b"
)

_VESSEL_TYPES = r"(?:the\s+)?(?:sailing vessel|motor vessel|fishing vessel|vessel|yacht|sailboat|tug|s\s?v|m\s?v|f\s?v)\s+"
# "this is sailing vessel blue heron blue heron blue heron"
_NAME_AFTER_THIS_IS = re.compile(r"\bthis is\s+" + f"(?:{_VESSEL_TYPES})?" + r"([a-z][a-z ]{1,40}?)(?=\s+(?:\1|my position|position|we|i|over|call ?sign|mmsi|\d)|\s*$)")
_REPEATED = re.compile(r"\b([a-z]+(?: [a-z]+){0,2})(?: \1){2}\b")  # names are said 3x
# Coast Guard relay: "received mayday from sailing vessel blue heron, taking on water"
_NAME_AFTER_FROM = re.compile(r"\b(?:from|for)\s+" + _VESSEL_TYPES + r"([a-z][a-z ]{1,30}?)(?=\s+(?:taking|is|has|with|reporting|in|at|\d)|\s*$)")
# Addressed reply: "blue heron, this is coast guard sector ..."
_NAME_ADDRESSED = re.compile(r"^([a-z][a-z ]{1,30}?)\s+this is (?:the )?(?:united states )?coast guard")
_FUNCTION_WORDS = {"this", "is", "a", "the", "drill", "all", "stations", "and", "we", "are", "i", "my", "over"}
_MMSI = re.compile(r"\bmmsi\s*(?:number\s*)?(?:is\s*)?(\d{9})\b")

_STOP_NAMES = {"mayday", "may day", "pan pan", "securite", "security", "coast guard",
               "united states coast guard", "all stations", "this is", "over"}


def _parse_position(t: str) -> tuple[Optional[float], Optional[float]]:
    m = _POS.search(t)
    if not m:
        return None, None
    lat_d, lat_m, ns, lon_d, lon_m, ew = m.groups()
    lat = int(lat_d) + (float(lat_m) / 60 if lat_m else 0.0)
    lon = int(lon_d) + (float(lon_m) / 60 if lon_m else 0.0)
    if ns.startswith("s"):
        lat = -lat
    if ew.startswith("w"):
        lon = -lon
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, None
    return round(lat, 5), round(lon, 5)


def _ok_name(cand: str) -> bool:
    words = cand.split()
    return (cand not in _STOP_NAMES and "coast guard" not in cand
            and not any(cand.startswith(s) for s in ("may", "pan", "secur"))
            and not any(w in _FUNCTION_WORDS for w in words))


def _parse_vessel_name(t: str) -> Optional[str]:
    # Procedure: "MAYDAY MAYDAY MAYDAY, this is <name> <name> <name>"
    for m in _REPEATED.finditer(t):
        if _ok_name(cand := m.group(1).strip()):
            return cand.title()
    for pat in (_NAME_AFTER_THIS_IS, _NAME_AFTER_FROM, _NAME_ADDRESSED):
        if (m := pat.search(t)) and _ok_name(cand := m.group(1).strip()):
            return cand.title()
    return None


def detect(tx: Transmission) -> Optional[DistressEvent]:
    """Return a DistressEvent if the transmission looks like a safety call."""
    t = normalize(tx.text)

    if _MAYDAY.search(t):
        urgency = Urgency.MAYDAY
    elif _PAN.search(t):
        urgency = Urgency.PAN_PAN
    elif _SECURITE.search(t):
        urgency = Urgency.SECURITE
    else:
        return None

    nature = next((label for pat, label in _NATURE if re.search(pat, t)), None)

    pob = None
    if m := _POB_ALT.search(t):
        pob = int(m.group(3))
    elif m := _POB.search(t):
        pob = int(m.group(1))

    lat, lon = _parse_position(t)
    mmsi = int(m.group(1)) if (m := _MMSI.search(t)) else None
    # Relays and acknowledgements: someone other than the vessel in distress is
    # talking about it (Coast Guard "roger your mayday", "mayday relay").
    is_relay = bool(_RELAY.search(t) or _ACK.search(t)) or (
        urgency != Urgency.SECURITE and re.search(r"this is (the )?(united states )?coast guard", t) is not None)

    # Confidence: keyword said 2-3 times per procedure + supporting details.
    kw = {Urgency.MAYDAY: _MAYDAY, Urgency.PAN_PAN: _PAN, Urgency.SECURITE: _SECURITE}[urgency]
    repeats = len(kw.findall(t))
    confidence = 0.35 + 0.15 * min(repeats, 3)
    confidence += 0.1 * sum(x is not None for x in (nature, lat, pob))
    confidence = round(min(confidence, 0.95), 2)

    name = None if is_relay and urgency == Urgency.SECURITE else _parse_vessel_name(t)

    ev = DistressEvent(
        urgency=urgency,
        transmission=tx,
        is_relay=is_relay,
        is_drill=bool(_DRILL.search(t)),
        vessel_name=name,
        mmsi=mmsi,
        lat=lat,
        lon=lon,
        persons_on_board=pob,
        nature=nature,
        confidence=confidence,
        source="rules",
    )
    ev.summary = _summarize(ev)
    return ev


def _summarize(ev: DistressEvent) -> str:
    label = {"mayday": "MAYDAY", "pan_pan": "PAN-PAN", "securite": "SECURITE", "routine": "Call"}[ev.urgency.value]
    if ev.is_relay:
        label += " relay"
    parts = [label]
    if ev.vessel_name:
        parts.append(f"from {ev.vessel_name}")
    if ev.nature:
        parts.append(f"— {ev.nature}")
    if ev.persons_on_board:
        parts.append(f", {ev.persons_on_board} POB")
    if ev.is_drill:
        parts.append("(drill)")
    return " ".join(parts).replace(" ,", ",")
